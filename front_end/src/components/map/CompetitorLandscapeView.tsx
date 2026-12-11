import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AlertTriangle, ExternalLink, Globe, RefreshCw, Search, X } from 'lucide-react';
import { usePlan } from '../../context/PlanContext';
import {
  ApiService,
  type CompetitorAnalytics,
  type CompetitorCluster,
  type CompetitorItem,
  type CompetitorSearchResponse,
} from '../../services/apiService';
import { COUNTRIES_DATA } from '../../data/countriesData';
import { safeHttpUrl } from '../../utils/safe';
import { CountrySwitch, IconAction, InfoTip, PageHeader } from '../ui/primitives';
import { CompetitorMap } from './CompetitorMap';
import { LocationComparison } from './LocationComparison';
import {
  countryCentre,
  formatTimestamp,
  hasValidPosition,
  itemKey,
  presetsFor,
  searchErrorMessage,
  type MapCentre,
} from './competitorSearch';
import './competitors.css';

type Provider = 'osm' | 'google';

interface Query {
  country: string;
  city: string;
  industry: string;
  provider: Provider;
  radius: number;
}

const CODES = ['SG', 'AE', 'DE'];
const RADII = [2000, 4000, 8000];
const NO_ITEMS: CompetitorItem[] = [];
const NO_CLUSTERS: CompetitorCluster[] = [];

const Concentration: React.FC<{ analytics: CompetitorAnalytics }> = ({ analytics: a }) => (
  <section className="cl-stats" aria-label="Geographic concentration">
    <div className="ds-section-head">
      <h2 className="ds-section-title">
        Geographic concentration
        <InfoTip label="How this is calculated">
          <p>{a.method_note}</p>
        </InfoTip>
      </h2>
    </div>
    <dl className="cl-stats__grid">
      <div>
        <dt>Density</dt>
        <dd className="ds-num">
          {a.density_is_lower_bound ? '≥ ' : ''}
          {a.density_per_km2.toFixed(1)} per km²
        </dd>
        {a.density_radius_km != null && <dd className="ds-faint">within {a.density_radius_km.toFixed(1)} km of the centre</dd>}
      </div>
      <div>
        <dt>Clusters</dt>
        <dd className="ds-num">{a.clusters.length}</dd>
        {a.clusters[0] && (
          <dd className="ds-faint">
            largest has {a.clusters[0].size} businesses, {a.clusters[0].distance_from_center_km} km from the centre
          </dd>
        )}
      </div>
      <div>
        <dt>Median distance from the centre</dt>
        <dd className="ds-num">{a.median_distance_km != null ? `${a.median_distance_km} km` : '—'}</dd>
      </div>
      <div>
        <dt>Businesses by distance</dt>
        {Object.entries(a.distance_bands)
          .filter(([, n]) => n > 0)
          .map(([band, n]) => (
            <dd key={band}>
              <span className="ds-num">{n}</span> <span className="ds-faint">at {band}</span>
            </dd>
          ))}
      </div>
    </dl>
  </section>
);

export const CompetitorLandscapeView: React.FC = () => {
  const { selectedCountryCode, setSelectedCountryCode, activePlan } = usePlan();
  const country = COUNTRIES_DATA[selectedCountryCode] || COUNTRIES_DATA['SG'];

  const [city, setCity] = useState(presetsFor(country.code)[0].name);
  const [industry, setIndustry] = useState<string>(activePlan.profile.industry || 'Software / SaaS');
  const [provider, setProvider] = useState<Provider>('osm');
  const [radius, setRadius] = useState(4000);

  const [searched, setSearched] = useState<Query | null>(null);
  const [response, setResponse] = useState<CompetitorSearchResponse | null>(null);
  const [centre, setCentre] = useState<MapCentre>(() => countryCentre(country.code));
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [category, setCategory] = useState('All');
  const [selected, setSelected] = useState<CompetitorItem | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const search = useCallback(async (query: Query) => {
    // Cancel the previous search so a slow answer can never overwrite a newer one.
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setSearched(query);
    setIsLoading(true);
    setError(null);
    setSelected(null);
    setResponse(null);
    setCategory('All');
    try {
      const result = await ApiService.searchCompetitors({ ...query, limit: 30 }, controller.signal);
      if (controller.signal.aborted) return;
      setResponse(result);
      if (result.search_center) setCentre({ ...result.search_center, label: result.search_area });
    } catch (e) {
      if (!controller.signal.aborted) setError(searchErrorMessage(e));
    } finally {
      if (!controller.signal.aborted) setIsLoading(false);
    }
  }, []);

  useEffect(() => () => abortRef.current?.abort(), []);

  // A new country starts from its own main city, in the form and on the map.
  useEffect(() => {
    const first = presetsFor(country.code)[0].name;
    setCity(first);
    setCentre(countryCentre(country.code));
    void search({ country: country.code, city: first, industry: industry.trim(), provider, radius });
  }, [country.code]); // eslint-disable-line react-hooks/exhaustive-deps

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    void search({ country: country.code, city: city.trim(), industry: industry.trim(), provider, radius });
  };

  const results = useMemo(() => response?.results.filter(hasValidPosition) ?? NO_ITEMS, [response]);
  const categories = useMemo(() => {
    const counts = new Map<string, number>();
    results.forEach((r) => counts.set(r.category, (counts.get(r.category) ?? 0) + 1));
    return [...counts].sort((a, b) => b[1] - a[1]);
  }, [results]);
  const visible = useMemo(
    () => (category === 'All' ? results : results.filter((r) => r.category === category)),
    [results, category],
  );

  const analytics = response?.analytics ?? null;
  // Clusters describe the whole sample, so they are hidden while a category filter is on.
  const clusters = category === 'All' ? analytics?.clusters ?? NO_CLUSTERS : NO_CLUSTERS;
  const matchedShown = visible.filter((r) => r.industry_match !== false).length;
  const others = visible.length - matchedShown;
  const website = safeHttpUrl(selected?.website_url);
  const listing = safeHttpUrl(selected?.map_url);
  const compareWith = searched ?? { industry, provider, radius };

  return (
    <div>
      <PageHeader
        title={`Competitors — ${country.name}`}
        subtitle="Real mapped businesses in your industry, from OpenStreetMap or Google Places."
        actions={
          <CountrySwitch
            value={country.code}
            onChange={setSelectedCountryCode}
            options={CODES.map((code) => ({ code, label: COUNTRIES_DATA[code].name, flag: COUNTRIES_DATA[code].flag }))}
          />
        }
      />

      <form onSubmit={submit} className="cl-toolbar" aria-label="Competitor search">
        <label className="cl-field">
          <span>City / area</span>
          <input
            className="form-input"
            list="cl-cities"
            value={city}
            maxLength={100}
            required
            onChange={(e) => setCity(e.target.value)}
          />
          <datalist id="cl-cities">
            {presetsFor(country.code).map((c) => (
              <option key={c.name} value={c.name} />
            ))}
          </datalist>
        </label>
        <label className="cl-field">
          <span>Industry</span>
          <input
            className="form-input"
            placeholder="e.g. FinTech"
            value={industry}
            maxLength={100}
            required
            onChange={(e) => setIndustry(e.target.value)}
          />
        </label>
        <label className="cl-field">
          <span>Radius</span>
          <select className="form-input cl-radius" value={radius} onChange={(e) => setRadius(Number(e.target.value))}>
            {RADII.map((r) => (
              <option key={r} value={r}>
                {r / 1000} km
              </option>
            ))}
          </select>
        </label>
        <label className="cl-field">
          <span>Data provider</span>
          <select className="form-input" value={provider} onChange={(e) => setProvider(e.target.value as Provider)}>
            <option value="osm">OpenStreetMap (free)</option>
            <option value="google">Google Places (API key)</option>
          </select>
        </label>
        <button type="submit" className="btn-primary cl-search" disabled={isLoading}>
          {isLoading ? <RefreshCw size={13} className="animate-spin" aria-hidden /> : <Search size={13} aria-hidden />}
          {isLoading ? 'Searching…' : 'Search'}
        </button>
      </form>

      {error && (
        <p className="ds-note ds-note--error" role="alert">
          <AlertTriangle size={15} aria-hidden style={{ flexShrink: 0, marginTop: 2 }} />
          <span>
            {error}{' '}
            {searched && (
              <button type="button" className="ds-link" onClick={() => void search(searched)}>
                Retry
              </button>
            )}
          </span>
        </p>
      )}
      {response?.stale && (
        <p className="ds-note" role="status">
          <AlertTriangle size={15} aria-hidden style={{ flexShrink: 0, marginTop: 2 }} />
          <span>Map services are unavailable. This is a saved result from {formatTimestamp(response.retrieved_at)}.</span>
        </p>
      )}

      <div className="cl-layout">
        <div className="cl-map-wrap">
          <CompetitorMap centre={centre} items={visible} clusters={clusters} selected={selected} onSelect={setSelected} />
          {selected && (
            <div className="cl-pick" role="region" aria-label="Selected business">
              <div>
                <strong className="ds-strong">{selected.name}</strong>
                <span className="ds-faint"> · {selected.category}</span>
                <div className="ds-faint">
                  {selected.address}
                  {selected.distance_km != null && <> · {selected.distance_km} km from the centre</>}
                </div>
              </div>
              <div className="ds-actions">
                {website && (
                  <a
                    href={website}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="ds-icon-btn"
                    aria-label="Open website"
                    data-tip="Open website"
                  >
                    <Globe size={15} aria-hidden />
                  </a>
                )}
                {listing && (
                  <a
                    href={listing}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="ds-icon-btn"
                    aria-label="Open map listing"
                    data-tip="Open map listing"
                  >
                    <ExternalLink size={15} aria-hidden />
                  </a>
                )}
                <IconAction label="Clear selection" icon={<X size={15} aria-hidden />} onClick={() => setSelected(null)} />
              </div>
            </div>
          )}
        </div>

        <aside className="cl-panel" aria-label="Search results">
          <div className="ds-section-head">
            <h2 className="ds-section-title">
              {country.flag} {centre.label}
              {response && (
                <InfoTip label="About this data" align="end">
                  <p>{response.notice}</p>
                </InfoTip>
              )}
            </h2>
          </div>

          {response && (
            <div className="ds-faint cl-meta">
              <div>
                <span className="ds-strong ds-num">{matchedShown}</span> industry {matchedShown === 1 ? 'match' : 'matches'}
                {category === 'All' && analytics && analytics.industry_matched > matchedShown && (
                  <> (nearest of {analytics.industry_matched} found)</>
                )}
                {others > 0 && (
                  <>
                    {' '}
                    · {others} from other sectors
                  </>
                )}
              </div>
              <div>
                {response.provider} · {response.cached ? 'cached, retrieved' : 'retrieved'} {formatTimestamp(response.retrieved_at)}
              </div>
            </div>
          )}

          {categories.length > 1 && (
            <label className="cl-field cl-category">
              <span>Category</span>
              <select
                className="form-input"
                value={category}
                onChange={(e) => {
                  setCategory(e.target.value);
                  setSelected(null);
                }}
              >
                <option value="All">All categories ({results.length})</option>
                {categories.map(([name, count]) => (
                  <option key={name} value={name}>
                    {name} ({count})
                  </option>
                ))}
              </select>
            </label>
          )}

          {isLoading ? (
            <p className="ds-faint cl-empty" role="status">
              Searching {searched?.city}. This can take up to 15 seconds.
            </p>
          ) : error ? (
            <p className="ds-faint cl-empty">No results to show.</p>
          ) : visible.length === 0 ? (
            <div className="cl-empty">
              <p className="ds-strong">No mapped businesses found</p>
              <p className="ds-faint">
                Try a wider radius. A low count can mean the area is poorly mapped, not that there is no competition.
              </p>
            </div>
          ) : (
            <ul className="cl-list">
              {visible.map((item) => {
                const isSelected = selected !== null && itemKey(selected) === itemKey(item);
                return (
                  <li key={itemKey(item)}>
                    <button
                      type="button"
                      className={`cl-item${isSelected ? ' is-selected' : ''}`}
                      aria-pressed={isSelected}
                      onClick={() => setSelected(item)}
                    >
                      <span className="cl-item__top">
                        <span className="ds-row-label">{item.name}</span>
                        {item.distance_km != null && <span className="ds-num ds-faint">{item.distance_km} km</span>}
                      </span>
                      <span className="ds-row-meta">
                        {item.category}
                        {item.industry_match === false && ' · other sector'}
                        {item.address && ` · ${item.address}`}
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </aside>
      </div>

      {analytics && analytics.industry_matched > 0 && <Concentration analytics={analytics} />}

      <LocationComparison
        key={`${compareWith.industry}|${compareWith.provider}|${compareWith.radius}`}
        industry={compareWith.industry}
        provider={compareWith.provider}
        radius={compareWith.radius}
      />
    </div>
  );
};
