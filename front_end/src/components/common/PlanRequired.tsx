import React from 'react';
import { usePlan } from '../../context/PlanContext';
import { isPersistedId } from '../../services/apiService';

/** Renders children only once the active plan exists on the server (analytics run against stored plans). */
export const PlanRequired: React.FC<{ children: (planId: string) => React.ReactNode }> = ({ children }) => {
  const { activePlan, syncStatus } = usePlan();
  if (!isPersistedId(activePlan.id)) {
    return (
      <div className="argus-card" role="status">
        <strong>Plan not saved yet.</strong>
        <p style={{ fontSize: 13, color: 'var(--text-secondary)', marginTop: 6 }}>
          This analysis runs on the server against your saved plan. Use <strong>Save progress</strong> below, or
          finish the company profile (step 1); after that, changes save automatically
          {syncStatus && syncStatus !== 'idle' ? ` (sync status: ${syncStatus})` : ''}.
        </p>
      </div>
    );
  }
  return <>{children(activePlan.id)}</>;
};

export const ErrorNote: React.FC<{ error: string | null }> = ({ error }) =>
  error ? (
    <p className="ds-note ds-note--error" role="alert">
      {error}
    </p>
  ) : null;
