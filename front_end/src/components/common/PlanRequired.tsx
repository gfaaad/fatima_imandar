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
          This analysis runs on the server against your saved plan. Complete the company profile in the guided setup;
          the plan saves automatically{syncStatus ? ` (sync status: ${syncStatus})` : ''}.
        </p>
      </div>
    );
  }
  return <>{children(activePlan.id)}</>;
};

export const ErrorNote: React.FC<{ error: string | null }> = ({ error }) =>
  error ? (
    <div className="argus-card" role="alert" style={{ borderColor: 'var(--accent-red, #dc2626)', marginBottom: 16, fontSize: 13 }}>
      {error}
    </div>
  ) : null;
