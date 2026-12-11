import React, { useEffect, useState } from 'react';
import { usePlan } from '../../context/PlanContext';
import { ApiService, type CountryEconomicProfile, type EconomicIndicatorItem } from '../../services/apiService';
import { safeHttpUrl } from '../../utils/safe';
import { ErrorNote } from '../common/PlanRequired';
import { ExternalLink } from 'lucide-react';
import { InfoTip, PageHeader, Section } from '../ui/primitives';

const GROUPS: [string, string][] = [
  ['macro', 'Macroeconomy'],
  ['industry', 'Industry & digital'],
  ['trade', 'Trade'],
  ['investment', 'Investment'],
  ['labour', 'Labour'],
  ['governance', 'Governance (WGI)'],
];

/** Tiny trend line; the exact values are in its tooltip and accessible label. */
const Sparkline: React.FC<{ points: { year: number | string; value: number }[] }> = ({ points }) => {
  if (points.length < 2) return <span className="ds-faint">—</span>;
  const vals = points.map((p) => p.value);
  const min = Math.min(...vals);
  const max = Math.max(...vals);
  const span = max - min || 1;
  const w = 88;
  const h = 22;
  const d = points
    .map((p, i) => `${(i / (points.length - 1)) * w},${h - 2 - ((p.value - min) / span) * (h - 4)}`)
    .join(' ');
  const text = points.map((p) => `${p.year}: ${p.value.toLocaleString(undefined, { maximumFractionDigits: 1 })}`).join(', ');
  return (
    <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} role="img" aria-label={`Trend ${text}`}>
      <title>{text}</title>
      <polyline points={d} fill="none" stroke="var(--ds-accent)" strokeWidth="1.5" strokeLinejoin="round" />
    </svg>
  );
};

const IndicatorRow: React.FC<{ item: EconomicIndicatorItem }> = ({ item }) => {
  const url = item.source_url ? safeHttpUrl(item.source_url) : null;
  const history = (item.history ?? [])
    .filter((h) => h.value != null)
    .slice(0, 5)
    .reverse()
    .map((h) => ({ year: h.year, value: Number(h.value) }));
  const estimate = (item.data_status ?? 'actual') !== 'actual';
  return (
    <tr>
      <td>
        <span className="ds-row-label">{item.indicator_name}</span>
      </td>
      <td className="ds-num ds-strong" style={{ whiteSpace: 'nowrap' }}>{item.formatted_value}</td>
      <td className="ds-num ds-muted">{item.year ?? 'n/a'}</td>
      <td className={estimate ? 'ds-warn' : 'ds-muted'}>{item.data_status ?? 'actual'}</td>
      <td>
        <Sparkline points={history} />
      </td>
      <td style={{ textAlign: 'right' }}>
        {url ? (
          <a className="ds-icon-btn" href={url} target="_blank" rel="noopener noreferrer" aria-label={`Source: ${item.source}`} data-tip={item.source}>
            <ExternalLink size={14} aria-hidden />
          </a>
        ) : (
          <span className="ds-faint">{item.source}</span>
        )}
      </td>
    </tr>
  );
};

export const MarketView: React.FC = () => {
  const { selectedCountryCode } = usePlan();
  const [profile, setProfile] = useState<CountryEconomicProfile | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setProfile(null);
    setError(null);
    ApiService.getCountryEconomicIndicators(selectedCountryCode)
      .then((p) => { if (!cancelled) setProfile(p); })
      .catch((e) => { if (!cancelled) setError(e instanceof Error ? e.message : String(e)); });
    return () => { cancelled = true; };
  }, [selectedCountryCode]);

  const items = Object.values(profile?.indicators ?? {});

  return (
    <div>
      <PageHeader
        title={`Market — ${profile?.country_name ?? selectedCountryCode}`}
        actions={
          <InfoTip label="About these indicators" align="end">
            Official indicators from the World Bank (WDI and Worldwide Governance Indicators), with the reporting year
            and whether each value is an actual or an estimate. Competitor density is in the Competitors step.
          </InfoTip>
        }
      />
      <ErrorNote error={error} />
      {!profile && !error && <p className="ds-muted">Loading indicators…</p>}
      {profile &&
        GROUPS.map(([cat, label]) => {
          const group = items.filter((i) => (i.category ?? 'macro') === cat);
          if (!group.length) return null;
          return (
            <Section key={cat} id={`mk-${cat}`} title={label}>
              <div className="ds-table-wrap">
                <table className="ds-table">
                  <thead>
                    <tr>
                      <th style={{ width: '42%' }}>Indicator</th>
                      <th className="ds-num">Value</th>
                      <th className="ds-num">Year</th>
                      <th>Basis</th>
                      <th>Trend</th>
                      <th style={{ width: 48 }}>
                        <span className="ds-sr-only">Source</span>
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {group.map((i) => (
                      <IndicatorRow key={i.indicator_id} item={i} />
                    ))}
                  </tbody>
                </table>
              </div>
            </Section>
          );
        })}
      {profile && (
        <p className="ds-faint" style={{ marginTop: 8 }}>
          Retrieved {new Date(profile.retrieved_at).toLocaleString()}
          {profile.cached ? ' (cached)' : ''}.
          {profile.unavailable_indicators?.length
            ? ` Not published by the provider: ${profile.unavailable_indicators.join(', ')}.`
            : ''}
        </p>
      )}
    </div>
  );
};
