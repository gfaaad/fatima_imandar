import React, { useState } from 'react';
import { usePlan } from '../../context/PlanContext';
import { ApiService, type RiskAssessmentResponse } from '../../services/apiService';
import { safeHttpUrl } from '../../utils/safe';
import { ErrorNote, PlanRequired } from '../common/PlanRequired';

const BASIS_LABEL: Record<string, string> = {
  measured: 'Measured',
  rule_based: 'Rule-based',
  unavailable: 'Data unavailable',
};

const bandClass = (band: string | null) =>
  band === 'high' || band === 'severe' ? 'score-low' : band === 'moderate' ? 'score-medium' : 'score-high';

export const RiskView: React.FC = () => {
  const { selectedCountryCode } = usePlan();
  const [result, setResult] = useState<RiskAssessmentResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async (planId: string) => {
    setBusy(true);
    setError(null);
    try {
      setResult(await ApiService.assessRisk(planId, selectedCountryCode));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <div style={{ marginBottom: 20 }}>
        <h1 style={{ fontSize: 24, fontWeight: 800 }}>Risk assessment</h1>
        <p style={{ fontSize: 14, color: 'var(--text-muted)' }}>
          Eight categories for <strong>{selectedCountryCode}</strong>. Governance, macro and currency risks are measured from
          World Bank and ECB data; labour and execution risks are rule-based from your plan inputs. Each card says which.
        </p>
      </div>
      <PlanRequired>
        {(planId) => (
          <>
            <button className="btn-primary" onClick={() => run(planId)} disabled={busy} style={{ marginBottom: 16 }}>
              {busy ? 'Assessing…' : result ? 'Re-run assessment' : 'Run risk assessment'}
            </button>
            <ErrorNote error={error} />
            {result && (
              <>
                <div className="argus-card" style={{ marginBottom: 16 }}>
                  <div className="flex-between">
                    <div>
                      <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>Overall risk (0 = lowest)</div>
                      <div style={{ fontSize: 28, fontWeight: 800 }}>{result.overall_score ?? '—'}</div>
                    </div>
                    <div style={{ fontSize: 12, color: 'var(--text-secondary)', textAlign: 'right' }}>
                      {result.measured_categories} measured · {result.rule_based_categories} rule-based<br />
                      Method {result.method_version} · {result.persisted ? 'saved to plan history' : 'not stored (no workspace)'}
                    </div>
                  </div>
                </div>
                <div className="grid-3">
                  {result.categories.map((c) => (
                    <div key={c.id} className="argus-card">
                      <div className="flex-between" style={{ marginBottom: 8 }}>
                        <span className="tag-chip">{BASIS_LABEL[c.basis] ?? c.basis}</span>
                        {c.score != null && <span className={`score-badge ${bandClass(c.band)}`}>{c.score} · {c.band}</span>}
                      </div>
                      <h3 style={{ fontSize: 15, fontWeight: 700, marginBottom: 6 }}>{c.label}</h3>
                      <p style={{ fontSize: 12, color: 'var(--text-secondary)', lineHeight: 1.5 }}>{c.explanation}</p>
                      {c.evidence.filter((e) => e.value != null).map((e, i) => {
                        const url = e.source_url ? safeHttpUrl(e.source_url) : null;
                        return (
                          <div key={i} style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 6 }}>
                            {e.indicator}: {typeof e.value === 'number' ? e.value.toFixed(2) : e.value}
                            {e.period ? ` (${e.period})` : ''}{e.status ? ` · ${e.status}` : ''}
                            {url && <> · <a href={url} target="_blank" rel="noopener noreferrer">{e.source ?? 'source'}</a></>}
                          </div>
                        );
                      })}
                    </div>
                  ))}
                </div>
              </>
            )}
          </>
        )}
      </PlanRequired>
    </div>
  );
};
