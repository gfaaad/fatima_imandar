import React, { useEffect, useState } from 'react';
import { API_ERROR_EVENT, ApiError } from '../../services/apiService';
import { useAuth } from '../../auth/AuthContext';

/**
 * App-wide status: pending database migration, expired session, or development
 * mode (auth disabled). Shown once at the top instead of per-component errors.
 */
export const SystemBanner: React.FC = () => {
  const { enabled, signOut } = useAuth();
  const [migration, setMigration] = useState<string | null>(null);
  const [expired, setExpired] = useState(false);

  useEffect(() => {
    const onError = (e: Event) => {
      const err = (e as CustomEvent<ApiError>).detail;
      if (err.code === 'migration_pending') setMigration(err.detail);
      else if (err.status === 401 && enabled) setExpired(true);
    };
    window.addEventListener(API_ERROR_EVENT, onError);
    return () => window.removeEventListener(API_ERROR_EVENT, onError);
  }, [enabled]);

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
