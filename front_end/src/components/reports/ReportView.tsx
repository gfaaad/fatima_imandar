import React, { useState } from 'react';
import { usePlan } from '../../context/PlanContext';
import { ApiService } from '../../services/apiService';
import { ErrorNote, PlanRequired } from '../common/PlanRequired';

export const ReportView: React.FC = () => {
  const { activePlan } = usePlan();
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const download = async (planId: string, format: 'pdf' | 'csv') => {
    setBusy(format);
    setError(null);
    try {
      const blob = await ApiService.downloadReport(planId, format);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `argus-plan-${planId.slice(0, 8)}.${format}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(null);
    }
  };

  return (
    <div>
      <h1 style={{ fontSize: 24, fontWeight: 800 }}>Reports</h1>
      <p style={{ fontSize: 14, color: 'var(--text-muted)', marginBottom: 16 }}>
        Generated on the server from the saved plan for <strong>{activePlan.profile.name || 'your company'}</strong>: plan inputs,
        workforce, factor weights, and the latest stored risk assessment and simulation (if you have run them). Every figure
        in the report keeps its source and basis label.
      </p>
      <PlanRequired>
        {(planId) => (
          <div className="argus-card">
            <div className="flex-gap-2">
              <button className="btn-primary" disabled={busy !== null} onClick={() => download(planId, 'pdf')}>
                {busy === 'pdf' ? 'Generating…' : 'Download PDF'}
              </button>
              <button className="btn-secondary" disabled={busy !== null} onClick={() => download(planId, 'csv')}>
                {busy === 'csv' ? 'Generating…' : 'Download CSV'}
              </button>
            </div>
            <ErrorNote error={error} />
          </div>
        )}
      </PlanRequired>
    </div>
  );
};
