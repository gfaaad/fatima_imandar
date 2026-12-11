"""Authentication (Supabase JWT) and workspace authorisation.

* Tokens are verified locally: asymmetric keys (ES256/RS256) via the project's JWKS
  endpoint, or the legacy HS256 secret when SUPABASE_JWT_SECRET is set. Audience,
  issuer, expiry and subject are all checked. The user id always comes from the
  verified token, never from a request body.
* Roles are per workspace: owner > admin > analyst > viewer.
* When SUPABASE_URL is not configured the API runs in single-user *development
  mode*: every request acts as a local developer with full access and no
  workspace scoping. This is refused when ENVIRONMENT=production.
"""

from __future__ import annotations

import logging
import threading
import uuid
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError
from app.db.session import get_db
from app.models.platform import ROLES, Workspace, WorkspaceMember

logger = logging.getLogger("argus.auth")

ROLE_RANK = {role: i for i, role in enumerate(ROLES)}  # viewer=0 … owner=3
DEV_USER_ID = uuid.UUID("00000000-0000-4000-8000-000000000001")

_bearer = HTTPBearer(auto_error=False)
_jwks_lock = threading.Lock()
_jwks_client: Optional[jwt.PyJWKClient] = None


class AuthError(AppError):
    def __init__(self, message: str = "Authentication required.") -> None:
        super().__init__(message, 401, "unauthorized")


class ForbiddenError(AppError):
    def __init__(self, message: str = "You do not have permission to perform this action.") -> None:
        super().__init__(message, 403, "forbidden")


@dataclass
class Principal:
    user_id: uuid.UUID
    email: Optional[str] = None
    is_dev: bool = False
    roles: Dict[uuid.UUID, str] = field(default_factory=dict)  # workspace_id -> role
    active_workspace_id: Optional[uuid.UUID] = None

    @property
    def workspace_ids(self) -> List[uuid.UUID]:
        return list(self.roles)

    def role_in(self, workspace_id: Optional[uuid.UUID]) -> Optional[str]:
        if self.is_dev:
            return "owner"
        if workspace_id is None:
            return None
        return self.roles.get(workspace_id)

    def can(self, workspace_id: Optional[uuid.UUID], min_role: str) -> bool:
        role = self.role_in(workspace_id)
        return role is not None and ROLE_RANK[role] >= ROLE_RANK[min_role]

    def require(self, workspace_id: Optional[uuid.UUID], min_role: str) -> None:
        """Raise 404 when the caller has no access at all (don't reveal existence), 403 when the role is too low."""
        if self.role_in(workspace_id) is None:
            raise AppError("Resource not found.", 404, "not_found")
        if not self.can(workspace_id, min_role):
            raise ForbiddenError(f"This action requires the {min_role} role or higher.")

    def require_active_workspace(self, min_role: str) -> Optional[uuid.UUID]:
        """Workspace for new records. Dev mode returns None (records are unscoped)."""
        if self.is_dev:
            return None
        if self.active_workspace_id is None:
            raise ForbiddenError("No workspace selected.")
        self.require(self.active_workspace_id, min_role)
        return self.active_workspace_id


# ----------------------------------------------------------------------------- token verification
def _jwks() -> jwt.PyJWKClient:
    global _jwks_client
    with _jwks_lock:
        if _jwks_client is None:
            url = f"{settings.SUPABASE_URL.rstrip('/')}/auth/v1/.well-known/jwks.json"
            _jwks_client = jwt.PyJWKClient(url, cache_keys=True, lifespan=600, timeout=5)
        return _jwks_client


def verify_token(token: str) -> dict:
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError:
        raise AuthError("Malformed access token.")
    alg = header.get("alg")
    issuer = f"{settings.SUPABASE_URL.rstrip('/')}/auth/v1"
    options = {"require": ["exp", "sub", "aud"]}
    try:
        if alg == "HS256":
            if not settings.SUPABASE_JWT_SECRET:
                raise AuthError("HS256 tokens are not accepted by this server.")
            key = settings.SUPABASE_JWT_SECRET
        elif alg in ("ES256", "RS256"):
            key = _jwks().get_signing_key_from_jwt(token).key
        else:
            raise AuthError("Unsupported token algorithm.")
        return jwt.decode(
            token, key, algorithms=[alg], audience=settings.SUPABASE_JWT_AUDIENCE,
            issuer=issuer, options=options, leeway=30,
        )
    except AuthError:
        raise
    except jwt.ExpiredSignatureError:
        raise AuthError("Session expired. Please sign in again.")
    except jwt.PyJWKClientError as exc:
        logger.error("JWKS retrieval failed: %s", exc)
        raise AppError("Authentication service unavailable.", 503, "auth_unavailable")
    except jwt.PyJWTError as exc:
        logger.info("Rejected token: %s", type(exc).__name__)
        raise AuthError("Invalid access token.")


# ----------------------------------------------------------------------------- workspace provisioning
def _load_roles(db: Session, user_id: uuid.UUID) -> Dict[uuid.UUID, str]:
    rows = db.execute(
        select(WorkspaceMember.workspace_id, WorkspaceMember.role)
        .join(Workspace, Workspace.id == WorkspaceMember.workspace_id)
        .where(WorkspaceMember.user_id == user_id)
        .order_by(Workspace.created_at)
    ).all()
    return {ws: role for ws, role in rows}


def _provision_personal_workspace(db: Session, user_id: uuid.UUID, email: Optional[str]) -> None:
    """First sign-in: create a workspace with the user as Owner.

    If this is the very first workspace in the project, the account is the project's first
    user, so data created earlier in single-user mode (workspace_id IS NULL) is attached to
    it. Later sign-ups never receive that data.
    """
    first_workspace_in_project = db.scalars(select(Workspace.id).limit(1)).first() is None
    label = (email or "My").split("@")[0][:60] or "My"
    ws = Workspace(name=f"{label}'s workspace", created_by=user_id)
    db.add(ws)
    db.flush()
    db.add(WorkspaceMember(workspace_id=ws.id, user_id=user_id, role="owner"))
    claimed = _claim_legacy_data(db, ws.id, user_id) if first_workspace_in_project else 0
    db.commit()
    logger.info("Provisioned personal workspace %s (legacy companies attached: %d)", ws.id, claimed)


def _claim_legacy_data(db: Session, workspace_id: uuid.UUID, user_id: uuid.UUID) -> int:
    from sqlalchemy import update

    from app.models.company import Company
    from app.models.expansion_plan import ExpansionPlan
    from app.models.platform import AuditEvent

    company_ids = list(db.scalars(select(Company.id).where(Company.workspace_id.is_(None))))
    if not company_ids:
        return 0
    db.execute(update(Company).where(Company.id.in_(company_ids))
               .values(workspace_id=workspace_id, created_by=user_id).execution_options(synchronize_session=False))
    # Postgres also cascades this via trigger; doing it explicitly keeps other databases consistent.
    db.execute(update(ExpansionPlan).where(ExpansionPlan.company_id.in_(company_ids), ExpansionPlan.workspace_id.is_(None))
               .values(workspace_id=workspace_id).execution_options(synchronize_session=False))
    db.add(AuditEvent(workspace_id=workspace_id, actor_id=user_id, action="workspace.legacy_data_claimed",
                      entity_type="workspace", entity_id=str(workspace_id),
                      changes={"companies": {"from": None, "to": len(company_ids)}}))
    return len(company_ids)


# ----------------------------------------------------------------------------- dependency
def get_principal(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
    db: Session = Depends(get_db),
) -> Principal:
    if not settings.auth_enabled:
        principal = Principal(user_id=DEV_USER_ID, email="developer@localhost", is_dev=True)
        request.state.principal = principal
        return principal

    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise AuthError()
    claims = verify_token(credentials.credentials)
    if claims.get("role") not in (None, "authenticated"):
        raise AuthError("Token is not a user session.")
    try:
        user_id = uuid.UUID(str(claims["sub"]))
    except ValueError:
        raise AuthError("Invalid token subject.")

    roles = _load_roles(db, user_id)
    if not roles:
        try:
            _provision_personal_workspace(db, user_id, claims.get("email"))
        except Exception:
            db.rollback()
            logger.exception("Workspace provisioning failed")
            raise AppError("Could not initialise your workspace.", 500, "provisioning_failed")
        roles = _load_roles(db, user_id)

    active = next(iter(roles), None)
    header = request.headers.get("X-Workspace-ID")
    if header:
        try:
            requested = uuid.UUID(header)
        except ValueError:
            raise AppError("X-Workspace-ID must be a UUID.", 400, "invalid_workspace_header")
        if requested not in roles:
            raise ForbiddenError("You are not a member of that workspace.")
        active = requested

    principal = Principal(user_id=user_id, email=claims.get("email"), roles=roles, active_workspace_id=active)
    request.state.principal = principal
    return principal


def require_session(credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer)) -> None:
    """Signed-in callers only, for routes that spend third-party quota or write server files.

    Checks the token without touching the database, so these routes keep working through a
    database outage. No effect in development mode.
    """
    if not settings.auth_enabled:
        return
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise AuthError()
    if verify_token(credentials.credentials).get("role") not in (None, "authenticated"):
        raise AuthError("Token is not a user session.")


def require_role(min_role: str):
    """Dependency factory: caller must hold min_role in the active workspace."""

    def _dep(principal: Principal = Depends(get_principal)) -> Principal:
        principal.require_active_workspace(min_role)
        return principal

    return _dep


def validate_auth_configuration() -> None:
    """Called at startup."""
    if settings.ENVIRONMENT.lower() == "production" and not settings.auth_enabled:
        raise RuntimeError("SUPABASE_URL must be configured when ENVIRONMENT=production (auth cannot be disabled).")
    if not settings.auth_enabled:
        logger.warning("AUTH DISABLED: running in single-user development mode (no access control).")
