import React, { useState } from 'react';
import { usePlan } from '../../context/PlanContext';
import { COUNTRIES_DATA } from '../../data/countriesData';
import { ApiService, type RiskAssessmentResponse } from '../../services/apiService';
import { safeHttpUrl } from '../../utils/safe';
import { ErrorNote, PlanRequired } from '../common/PlanRequired';
import { CountrySwitch, PageHeader, Section, Metric, InfoTip } from '../ui/primitives';

const BASIS_LABEL: Record<string, string> = {
  measured: 'Measured',
  rule_based: 'Rule-based',
  unavailable: 'Data unavailable',
};

const BASIS_SRC: Record<string, string> = {
  measured: 'ds-src--dataset',
  rule_based: 'ds-src--model',
  unavailable: '',
};

const bandTone = (band: string | null) =>
  band === 'high' || band === 'severe' ? 'ds-neg' : band === 'moderate' ? 'ds-warn' : band ? 'ds-pos' : 'ds-faint';

/** Remounts per country, so one country's result never shows under another's name. */
export const RiskView: React.FC = () => {
  const { selectedCountryCode } = usePlan();
  return <RiskPanel key={selectedCountryCode} />;
};

const RiskPanel: React.FC = () => {
  const { selectedCountryCode, setSelectedCountryCode } = usePlan();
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
      <PageHeader
        title={`Risk assessment — ${COUNTRIES_DATA[selectedCountryCode]?.name ?? selectedCountryCode}`}
        subtitle={
          <>
            Eight risk categories scored 0 (lowest) to 100.
            <InfoTip label="Method">
              <p>
                Governance, macro and currency risks are measured from World Bank and ECB data. Labour and execution
                risks are rule-based from your plan inputs. Each row shows which basis applies.
              </p>
            </InfoTip>
          </>
        }
        actions={
          <CountrySwitch
            value={selectedCountryCode}
            onChange={setSelectedCountryCode}
            options={['SG', 'AE', 'DE'].map((code) => ({ code, label: COUNTRIES_DATA[code].name, flag: COUNTRIES_DATA[code].flag }))}
          />
        }
      />
      <PlanRequired>
        {(planId) => (
          <>
            <div className="ds-actions" style={{ marginBottom: 20 }}>
              <button className="btn-primary" onClick={() => run(planId)} disabled={busy}>
                {busy ? 'Assessing…' : result ? 'Re-run assessment' : 'Run risk assessment'}
              </button>
            </div>
            <ErrorNote error={error} />
            {result && (
              <>
                <div className="ds-metrics">
                  <Metric label="Overall risk" value={result.overall_score ?? '—'} sub="0 = lowest" tone="gold" />
                  <Metric label="Measured categories" value={result.measured_categories} />
                  <Metric label="Rule-based categories" value={result.rule_based_categories} />
                  <Metric
                    label="Method"
                    value={result.method_version}
                    size="sm"
                    sub={result.persisted ? 'Saved to plan history' : 'Not stored (no workspace)'}
                  />
                </div>
                <Section title="Categories">
                  <div className="ds-table-wrap">
                    <table className="ds-table">
                      <thead>
                        <tr>
                          <th>Category</th>
                          <th>Basis</th>
                          <th className="ds-num">Score</th>
                          <th>Band</th>
                          <th>Explanation and evidence</th>
                        </tr>
                      </thead>
                      <tbody>
                        {result.categories.map((c) => (
                          <tr key={c.id}>
                            <td className="ds-row-label">{c.label}</td>
                            <td>
                              <span className={`ds-src ${BASIS_SRC[c.basis] ?? ''}`}>{BASIS_LABEL[c.basis] ?? c.basis}</span>
                            </td>
                            <td className="ds-num ds-strong">{c.score ?? '—'}</td>
                            <td className={bandTone(c.band)}>{c.band ?? '—'}</td>
                            <td>
                              {c.explanation}
                              {c.evidence
                                .filter((e) => e.value != null)
                                .map((e, i) => {
                                  const url = e.source_url ? safeHttpUrl(e.source_url) : null;
                                  return (
                                    <span key={i} className="ds-row-meta">
                                      {e.indicator}: {typeof e.value === 'number' ? e.value.toFixed(2) : e.value}
                                      {e.period ? ` (${e.period})` : ''}
                                      {e.status ? ` · ${e.status}` : ''}
                                      {url && (
                                        <>
                                          {' · '}
                                          <a href={url} target="_blank" rel="noopener noreferrer">
                                            {e.source ?? 'source'}
                                          </a>
                                        </>
                                      )}
                                    </span>
                                  );
                                })}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </Section>
              </>
            )}
          </>
        )}
      </PlanRequired>
    </div>
  );
};
