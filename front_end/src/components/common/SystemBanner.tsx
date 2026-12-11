import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  API_ERROR_EVENT,
  ApiError,
  BACKEND_UNREACHABLE,
  DATABASE_UNAVAILABLE,
} from '../../services/apiService';
import { probeOutage, type Outage } from '../../services/backendStatus';
import { API_BASE_URL } from '../../config/api';
import { useAuth } from '../../auth/AuthContext';

/** How often to re-probe while an outage banner is shown. */
const PROBE_INTERVAL_MS = 10_000;


/**
 * App-wide status: backend unreachable, database unavailable, pending database
 * migration, expired session, or development mode (auth disabled). Shown once
 * at the top instead of per-component errors.
 */
export const SystemBanner: React.FC = () => {
  const { enabled, signOut } = useAuth();
  const [migration, setMigration] = useState<string | null>(null);
  const [expired, setExpired] = useState(false);
  const [outage, setOutage] = useState<Outage>(null);
  const [checking, setChecking] = useState(false);
  const probing = useRef(false);

  const recheck = useCallback(async () => {
    if (probing.current) return;
    probing.current = true;
    setChecking(true);
    try {
      const result = await probeOutage();
      setOutage(result.outage);
    } finally {
      probing.current = false;
      setChecking(false);
    }
  }, []);

  useEffect(() => {
    const onError = (e: Event) => {
      const err = (e as CustomEvent<ApiError>).detail;
      if (err.code === BACKEND_UNREACHABLE) setOutage('backend');
      else if (err.code === DATABASE_UNAVAILABLE) setOutage('database');
      else if (err.code === 'migration_pending') setMigration(err.detail);
      else if (err.status === 401 && enabled) setExpired(true);
    };
    window.addEventListener(API_ERROR_EVENT, onError);
    return () => window.removeEventListener(API_ERROR_EVENT, onError);
  }, [enabled]);

  // While an outage is shown, keep probing so the banner clears by itself
  // once the backend / database comes back.
  useEffect(() => {
    if (!outage) return;
    const id = window.setInterval(() => void recheck(), PROBE_INTERVAL_MS);
    return () => window.clearInterval(id);
  }, [outage, recheck]);

  if (outage === 'backend') {
    return (
      <div className="system-banner system-banner--error" role="alert">
        <strong>Cannot reach the ARGUS backend</strong> at {API_BASE_URL}. Start it with{' '}
        <code>dev.cmd</code> in the project folder.{' '}
        <button type="button" className="system-banner__action" onClick={() => void recheck()} disabled={checking}>
          {checking ? 'Checking…' : 'Retry'}
        </button>
      </div>
    );
  }
  if (outage === 'database') {
    return (
      <div className="system-banner system-banner--error" role="alert">
        <strong>Database unavailable.</strong> The backend is running but cannot reach Supabase PostgreSQL;
        saved plans cannot be loaded or saved right now.{' '}
        <button type="button" className="system-banner__action" onClick={() => void recheck()} disabled={checking}>
          {checking ? 'Checking…' : 'Retry'}
        </button>
      </div>
    );
  }
  if (expired) {
    return (
      <div className="system-banner system-banner--error" role="alert">
        Your session has expired.{' '}
        <button type="button" className="system-banner__action" onClick={() => void signOut()}>
          Sign in again
        </button>
      </div>
    );
  }
  if (migration) {
    return (
      <div className="system-banner system-banner--warning" role="alert">
        <strong>Database update required.</strong> {migration} Saved plans cannot be loaded or saved until then.
      </div>
    );
  }
  if (!enabled) {
    return (
      <div className="system-banner system-banner--info" role="status">
        Development mode: sign-in is disabled and all data is shared. Configure Supabase Auth before deploying.
      </div>
    );
  }
  return null;
};
