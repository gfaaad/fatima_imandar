"""Settings come from backend/.env through app.core.config, never from ad-hoc os.getenv calls."""

from pathlib import Path

from app.core.config import Settings, settings
from app.services import scheduler


def test_operational_flags_are_read_from_the_env_file(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("SCHEDULER_ENABLED", raising=False)
    monkeypatch.delenv("LOG_LEVEL", raising=False)
    env = tmp_path / ".env"
    env.write_text("SCHEDULER_ENABLED=false\nLOG_LEVEL=DEBUG\n", encoding="utf-8")
    loaded = Settings(_env_file=str(env))
    assert loaded.SCHEDULER_ENABLED is False
    assert loaded.LOG_LEVEL == "DEBUG"


def test_scheduler_follows_settings(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    monkeypatch.setattr(settings, "SCHEDULER_ENABLED", False)
    assert scheduler._enabled() is False
    monkeypatch.setattr(settings, "SCHEDULER_ENABLED", True)
    assert scheduler._enabled() is True
    monkeypatch.setattr(settings, "ENVIRONMENT", "test")
    assert scheduler._enabled() is False


def test_cors_never_allows_every_origin():
    assert "*" not in settings.ALLOWED_ORIGINS
