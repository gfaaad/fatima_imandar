import React, { useEffect, useState } from 'react';
import { usePlan } from '../../context/PlanContext';
import { ApiService, type RegulatoryChangeItem, type RegulatorySourceItem } from '../../services/apiService';
import { safeHttpUrl } from '../../utils/safe';
import { Section } from '../ui/primitives';

/** Official sources ARGUS watches for the selected country, and changes detected between fetches. */
export const RegulatoryMonitorPanel: React.FC = () => {
  const { selectedCountryCode } = usePlan();
  const [sources, setSources] = useState<RegulatorySourceItem[]>([]);
  const [changes, setChanges] = useState<RegulatoryChangeItem[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([ApiService.getRegulatorySources(), ApiService.getRegulatoryChanges()])
      .then(([s, c]) => { setSources(s); setChanges(c); })
      .catch((e) => setError(e instanceof Error ? e.message : String(e)));
  }, []);

  const mine = sources.filter((s) => s.country_code === selectedCountryCode);
  const myChanges = changes.filter((c) => c.country_code === selectedCountryCode);

  return (
    <Section
      id="rg-monitor"
      title="Monitored sources"
      info="Checked hourly when due. The first fetch is stored as a baseline; later content changes are recorded with a diff and notified to workspaces planning for this country."
    >
      {error && <p className="ds-note">{error}</p>}
      {mine.length > 0 && (
        <div className="ds-table-wrap">
          <table className="ds-table">
            <tbody>
              {mine.map((s) => {
                const url = safeHttpUrl(s.url);
                return (
                  <tr key={s.id}>
                    <td>
                      {url ? (
                        <a href={url} target="_blank" rel="noopener noreferrer" className="ds-row-label">
                          {s.title}
                        </a>
                      ) : (
                        <span className="ds-row-label">{s.title}</span>
                      )}
                    </td>
                    <td className="ds-muted">{s.authority}</td>
                    <td className="ds-faint" style={{ textAlign: 'right' }}>
                      {s.last_checked_at ? `Checked ${new Date(s.last_checked_at).toLocaleDateString()} · ${s.last_status}` : 'Not yet checked'}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <h3 className="ds-subhead">Detected changes</h3>
      {myChanges.length === 0 ? (
        <p className="ds-muted" style={{ fontSize: 13, margin: 0 }}>No changes since the baselines were taken.</p>
      ) : (
        <dl className="ds-defs">
          {myChanges.map((c) => (
            <div key={c.id}>
              <dt>
                {c.source_title}{' '}
                <span className="ds-faint">
                  {new Date(c.detected_at).toLocaleString()} · +{c.added_lines} / −{c.removed_lines} lines
                </span>
              </dt>
              {c.ai_summary && (
                <dd>
                  {c.ai_summary} <em>(AI summary, {c.ai_model}; verify against the source)</em>
                </dd>
              )}
            </div>
          ))}
        </dl>
      )}
    </Section>
  );
};
