import React, { useEffect, useState } from 'react';
import { usePlan } from '../../context/PlanContext';
import { ApiService, type RegulatoryChangeItem, type RegulatorySourceItem } from '../../services/apiService';
import { safeHttpUrl } from '../../utils/safe';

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
    <div className="argus-card" style={{ marginTop: 20 }}>
      <h3 style={{ fontSize: 15, fontWeight: 700 }}>Monitored official sources ({selectedCountryCode})</h3>
      <p style={{ fontSize: 12, color: 'var(--text-muted)', marginBottom: 8 }}>
        Checked hourly when due. The first fetch is stored as a baseline; later content changes are recorded with a diff and
        notified to workspaces planning for this country.
      </p>
      {error && <p style={{ fontSize: 12 }}>{error}</p>}
      <ul style={{ fontSize: 12, listStyle: 'none', padding: 0 }}>
        {mine.map((s) => {
          const url = safeHttpUrl(s.url);
          return (
            <li key={s.id} style={{ padding: '4px 0', borderTop: '1px solid var(--border-color)' }}>
              {url ? <a href={url} target="_blank" rel="noopener noreferrer">{s.title}</a> : s.title} · {s.authority} ·{' '}
              <span style={{ color: 'var(--text-muted)' }}>
                {s.last_checked_at ? `checked ${new Date(s.last_checked_at).toLocaleDateString()} (${s.last_status})` : 'not yet checked'}
              </span>
            </li>
          );
        })}
      </ul>
      <h4 style={{ fontSize: 13, fontWeight: 700, marginTop: 12 }}>Detected changes</h4>
      {myChanges.length === 0 ? (
        <p style={{ fontSize: 12, color: 'var(--text-muted)' }}>No changes detected since the baselines were taken.</p>
      ) : (
        myChanges.map((c) => (
          <div key={c.id} style={{ fontSize: 12, padding: '6px 0', borderTop: '1px solid var(--border-color)' }}>
            <strong>{c.source_title}</strong> · {new Date(c.detected_at).toLocaleString()} · +{c.added_lines}/−{c.removed_lines} lines
            {c.ai_summary && <p style={{ margin: '4px 0' }}>{c.ai_summary} <em>(AI summary, {c.ai_model}; verify against the source)</em></p>}
          </div>
        ))
      )}
    </div>
  );
};
