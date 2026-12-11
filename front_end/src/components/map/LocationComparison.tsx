import React, { useEffect, useRef, useState } from 'react';
import { ApiService, type CompetitorSearchResponse } from '../../services/apiService';
import { COUNTRIES_DATA } from '../../data/countriesData';
import { presetsFor, searchErrorMessage } from './competitorSearch';

interface Props {
  industry: string;
  provider: 'osm' | 'google';
  radius: number;
}

type Outcome = { data: CompetitorSearchResponse } | { error: string };
const CODES = ['SG', 'AE', 'DE'];

/** Same industry and radius in the main city of each target country. Give it a `key` per search. */
export const LocationComparison: React.FC<Props> = ({ industry, provider, radius }) => {
  const [rows, setRows] = useState<Record<string, Outcome>>({});
  const [busy, setBusy] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => () => abortRef.current?.abort(), []);

  const run = async () => {
    const controller = new AbortController();
    abortRef.current = controller;
    setBusy(true);
    setRows({});
    // One at a time: the OpenStreetMap services are free and shared.
    for (const code of CODES) {
      let outcome: Outcome;
      try {
        outcome = {
          data: await ApiService.searchCompetitors(
            { country: code, city: presetsFor(code)[0].name, industry, provider, radius, limit: 30 },
            controller.signal,
          ),
        };
      } catch (e) {
        outcome = { error: searchErrorMessage(e) };
      }
      if (controller.signal.aborted) return;
      setRows((prev) => ({ ...prev, [code]: outcome }));
    }
    setBusy(false);
  };

  return (
    <section className="cl-compare" aria-label="Compare locations">
      <div className="ds-section-head">
        <h2 className="ds-section-title">Compare locations</h2>
        <button type="button" className="btn-secondary" onClick={run} disabled={busy}>
          {busy ? 'Comparing…' : 'Compare Singapore, Dubai and Munich'}
        </button>
      </div>
      {Object.keys(rows).length === 0 ? (
        <p className="ds-faint">
          Runs the same “{industry}” search with a {radius / 1000} km radius in each city.
        </p>
      ) : (
        <>
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>City</th>
                  <th>Businesses mapped</th>
                  <th>Density per km²</th>
                  <th>Clusters</th>
                  <th>Average distance to nearest peer</th>
                </tr>
              </thead>
              <tbody>
                {CODES.filter((code) => rows[code]).map((code) => {
                  const outcome = rows[code];
                  const city = `${COUNTRIES_DATA[code].flag} ${presetsFor(code)[0].name}`;
                  if ('error' in outcome) {
                    return (
                      <tr key={code}>
                        <td>{city}</td>
                        <td colSpan={4} className="ds-warn">
                          {outcome.error}
                        </td>
                      </tr>
                    );
                  }
                  const a = outcome.data.analytics;
                  return (
                    <tr key={code}>
                      <td>{city}</td>
                      <td className="ds-num">{a ? `${a.industry_matched}${a.sample_truncated ? '+' : ''}` : '—'}</td>
                      <td className="ds-num">
                        {a ? `${a.density_is_lower_bound ? '≥ ' : ''}${a.density_per_km2.toFixed(1)}` : '—'}
                        {a?.density_radius_km != null && (
                          <span className="ds-row-meta">within {a.density_radius_km.toFixed(1)} km</span>
                        )}
                      </td>
                      <td className="ds-num">{a?.clusters.length ?? '—'}</td>
                      <td className="ds-num">
                        {a?.mean_nearest_neighbour_km != null ? `${a.mean_nearest_neighbour_km.toFixed(2)} km` : '—'}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p className="ds-faint">
            “+” means the provider returned its maximum. Some cities are mapped more completely than others, so part of a
            gap can come from the map data rather than the market.
          </p>
        </>
      )}
    </section>
  );
};
