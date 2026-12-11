import React, { useEffect, useState } from 'react';
import { usePlan } from '../../context/PlanContext';
import { ApiService, type CountryEconomicProfile, type EconomicIndicatorItem } from '../../services/apiService';
import { safeHttpUrl } from '../../utils/safe';
import { ErrorNote } from '../common/PlanRequired';

const GROUPS: [string, string][] = [
  ['macro', 'Macroeconomy'],
  ['industry', 'Industry & digital'],
  ['trade', 'Trade'],
  ['investment', 'Investment'],
  ['labour', 'Labour'],
  ['governance', 'Governance (WGI)'],
];

const Indicator: React.FC<{ item: EconomicIndicatorItem }> = ({ item }) => {
  const url = item.source_url ? safeHttpUrl(item.source_url) : null;
  const history = (item.history ?? []).filter((h) => h.value != null).slice(0, 5).reverse();
  return (
    <div className="argus-card">
      <div style={{ fontSize: 11, color: 'var(--text-muted)', fontWeight: 700, textTransform: 'uppercase' }}>{item.indicator_name}</div>
      <div style={{ fontSize: 20, fontWeight: 800 }}>{item.formatted_value}</div>
      <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
        {item.year ?? 'n/a'} · <span className="tag-chip">{item.data_status ?? 'actual'}</span>
      </div>
      {history.length > 1 && (
        <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 4 }}>
          Trend: {history.map((h) => `${h.year}: ${Number(h.value).toLocaleString(undefined, { maximumFractionDigits: 1 })}`).join(' → ')}
        </div>
      )}
      <div style={{ fontSize: 11, marginTop: 4 }}>
        {url ? <a href={url} target="_blank" rel="noopener noreferrer">{item.source}</a> : item.source}
      </div>
    </div>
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
      <h1 style={{ fontSize: 24, fontWeight: 800 }}>Market intelligence</h1>
      <p style={{ fontSize: 14, color: 'var(--text-muted)', marginBottom: 16 }}>
        Official indicators for <strong>{profile?.country_name ?? selectedCountryCode}</strong> from the World Bank, with
        reporting period and whether each value is an actual or an estimate. For competitor density, see the Competitors view.
      </p>
      <ErrorNote error={error} />
      {!profile && !error && <p style={{ fontSize: 13 }}>Loading indicators…</p>}
      {profile && GROUPS.map(([cat, label]) => {
        const group = items.filter((i) => (i.category ?? 'macro') === cat);
        if (!group.length) return null;
        return (
          <section key={cat} style={{ marginBottom: 20 }}>
            <h2 style={{ fontSize: 15, fontWeight: 700, marginBottom: 8 }}>{label}</h2>
            <div className="grid-4">{group.map((i) => <Indicator key={i.indicator_id} item={i} />)}</div>
          </section>
        );
      })}
      {profile && (
        <p style={{ fontSize: 11, color: 'var(--text-muted)' }}>
          Retrieved {new Date(profile.retrieved_at).toLocaleString()}{profile.cached ? ' (cached)' : ''}.
          {profile.unavailable_indicators?.length ? ` Not published by the provider: ${profile.unavailable_indicators.join(', ')}.` : ''}
        </p>
      )}
    </div>
  );
};
