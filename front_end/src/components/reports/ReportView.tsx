import React, { useState } from 'react';
import { usePlan } from '../../context/PlanContext';
import { ApiService } from '../../services/apiService';
import { ErrorNote, PlanRequired } from '../common/PlanRequired';
import { PageHeader, Section, InfoTip } from '../ui/primitives';

export const ReportView: React.FC = () => {
  const { activePlan } = usePlan();
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);

  const download = async (planId: string, format: 'pdf' | 'csv') => {
    setBusy(format);
    setError(null);
    setDone(null);
    try {
      const blob = await ApiService.downloadReport(planId, format);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `argus-plan-${planId.slice(0, 8)}.${format}`;
      a.click();
      URL.revokeObjectURL(url);
      setDone(`${format.toUpperCase()} report generated and downloaded.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(null);
    }
  };

  return (
    <div>
      <PageHeader
        title="Report"
        subtitle={
          <>
            Server-generated report for {activePlan.profile.name || 'your company'}.
            <InfoTip label="What the report contains">
              <p>
                Plan inputs, workforce, factor weights, and the latest stored risk assessment and simulation, if you
                have run them. Every figure keeps its source and basis label.
              </p>
            </InfoTip>
          </>
        }
      />
      <PlanRequired>
        {(planId) => (
          <Section title="Generate">
            <div className="ds-actions" style={{ justifyContent: 'flex-start' }}>
              <button className="btn-primary" disabled={busy !== null} onClick={() => download(planId, 'pdf')}>
                {busy === 'pdf' ? 'Generating…' : 'Generate PDF report'}
              </button>
              <button className="btn-secondary" disabled={busy !== null} onClick={() => download(planId, 'csv')}>
                {busy === 'csv' ? 'Generating…' : 'Export CSV'}
              </button>
            </div>
            {done && (
              <p className="ds-note ds-pos" role="status" style={{ marginTop: 16 }}>
                {done}
              </p>
            )}
            <ErrorNote error={error} />
          </Section>
        )}
      </PlanRequired>
    </div>
  );
};
