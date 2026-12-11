import React, { useEffect, useRef, useState, useCallback, useMemo } from 'react';
import L from 'leaflet';
import { usePlan } from '../../context/PlanContext';
import { apiService, type CompetitorItem, type CompetitorSearchResponse } from '../../services/apiService';
import { API_BASE_URL } from '../../config/api';
import { COUNTRIES_DATA } from '../../data/countriesData';
import { COMPETITOR_DATA } from '../../data/competitorData';
import { escapeHtml, safeHttpUrl } from '../../utils/safe';
import { Search, RefreshCw, Globe, ExternalLink, AlertTriangle, X } from 'lucide-react';
import { PageHeader, CountrySwitch, IconAction, InfoTip } from '../ui/primitives';
import './competitors.css';

export const CompetitorLandscapeView: React.FC = () => {
  const { selectedCountryCode, setSelectedCountryCode, activePlan } = usePlan();

  // Map DOM and Marker refs
  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapInstanceRef = useRef<L.Map | null>(null);
  const markersLayerRef = useRef<L.LayerGroup | null>(null);
  const markerMapRef = useRef<Map<string, L.Marker>>(new Map());

  // Search parameters state (prepopulated from active plan)
  const [cityInput, setCityInput] = useState<string>('Singapore');
  const [industryInput, setIndustryInput] = useState<string>(activePlan?.profile?.industry || 'Software');
  const [provider, setProvider] = useState<'osm' | 'google'>('osm');
  const [isDemoMode, setIsDemoMode] = useState<boolean>(false);

  // Results & UI state
  const [competitors, setCompetitors] = useState<CompetitorItem[]>([]);
  const [searchMeta, setSearchMeta] = useState<{
    totalFound: number;
    searchArea: string;
    provider: string;
    retrievedAt: string;
    notice: string;
    cached: boolean;
  } | null>(null);

  const [isLoading, setIsLoading] = useState<boolean>(false);
  // Centre of the last live search (the geocoded city), used for the hub marker and map view.
  const [searchCenter, setSearchCenter] = useState<{ lat: number; lng: number; label: string } | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [selectedCategory, setSelectedCategory] = useState<string>('All');
  const [selectedCompetitor, setSelectedCompetitor] = useState<CompetitorItem | null>(null);

  const country = COUNTRIES_DATA[selectedCountryCode] || COUNTRIES_DATA['SG'];
  const fallbackLandscape = COMPETITOR_DATA[selectedCountryCode] || COMPETITOR_DATA['SG'];

  // Align default city when country changes
  useEffect(() => {
    if (selectedCountryCode === 'SG') setCityInput('Singapore');
    else if (selectedCountryCode === 'AE') setCityInput('Dubai');
    else if (selectedCountryCode === 'DE') setCityInput('Munich');
    else setCityInput('');
  }, [selectedCountryCode]);

  // Prepopulate industry if active plan changes
  useEffect(() => {
    if (activePlan?.profile?.industry) {
      setIndustryInput(activePlan.profile.industry);
    }
  }, [activePlan?.profile?.industry]);

  // Execute live search via FastAPI
  const executeSearch = useCallback(
    async (targetCountry = selectedCountryCode, targetCity = cityInput, targetIndustry = industryInput) => {
      if (isDemoMode) return;

      setIsLoading(true);
      setErrorMessage(null);
      setSelectedCompetitor(null);
      setCompetitors([]);
      setSearchMeta(null);

      try {
        const response: CompetitorSearchResponse = await apiService.searchCompetitors({
          country: targetCountry,
          city: targetCity.trim() || undefined,
          industry: targetIndustry.trim() || undefined,
          provider,
          radius: 4000,
          limit: 30,
        });

        setCompetitors(response.results);
        if (response.search_center) {
          setSearchCenter({ ...response.search_center, label: response.search_area });
        }
        setSearchMeta({
          totalFound: response.total_found,
          searchArea: response.search_area,
          provider: response.provider,
          retrievedAt: response.retrieved_at,
          notice: response.notice,
          cached: response.cached,
        });
        setSelectedCategory('All');
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        console.error('Failed to search competitors:', err);
        let friendlyMsg = `Search request error: ${msg}.`;
        if (msg.includes('Backend server unreachable') || msg.includes('Failed to fetch')) {
          friendlyMsg = `Backend server unreachable (${API_BASE_URL}). Start it with dev.cmd and retry.`;
        } else if (msg.includes('400') && provider === 'google') {
          friendlyMsg = 'Google Places API key is not configured in backend/.env. Using OpenStreetMap Overpass (Free Public API).';
        } else if (msg.includes('429')) {
          friendlyMsg = 'Public Overpass server rate limit reached. Please wait a few seconds before retrying.';
        } else if (msg.includes('502') || msg.includes('504') || msg.includes('timeout')) {
          friendlyMsg = 'Public OpenStreetMap Overpass servers are experiencing high community traffic or gateway timeouts. Please wait a few moments and retry.';
        }
        setErrorMessage(friendlyMsg);
      } finally {
        setIsLoading(false);
      }
    },
    [selectedCountryCode, cityInput, industryInput, provider, isDemoMode]
  );

  // Trigger search on mount and when country changes (NOT on keystrokes)
  useEffect(() => {
    if (!isDemoMode) {
      let defaultCity = 'Singapore';
      if (selectedCountryCode === 'AE') defaultCity = 'Dubai';
      if (selectedCountryCode === 'DE') defaultCity = 'Munich';
      executeSearch(selectedCountryCode, defaultCity, industryInput);
    }
  }, [selectedCountryCode, provider, isDemoMode]); // eslint-disable-line react-hooks/exhaustive-deps

  // Manual search submit handler
  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    executeSearch();
  };

  // Initialize Leaflet Map (OpenStreetMap Tiles)
  useEffect(() => {
    if (!mapContainerRef.current) return;
    const currentMarkerMap = markerMapRef.current;

    if (!mapInstanceRef.current) {
      const map = L.map(mapContainerRef.current, {
        zoomControl: true,
        attributionControl: true,
      }).setView([fallbackLandscape.centerLat, fallbackLandscape.centerLng], fallbackLandscape.defaultZoom);

      L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxZoom: 19,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a> contributors (ODbL)',
      }).addTo(map);

      const layers = L.layerGroup().addTo(map);
      markersLayerRef.current = layers;
      mapInstanceRef.current = map;
    }

    return () => {
      if (mapInstanceRef.current) {
        mapInstanceRef.current.remove();
        mapInstanceRef.current = null;
        markersLayerRef.current = null;
        currentMarkerMap.clear();
      }
    };
  }, [fallbackLandscape.centerLat, fallbackLandscape.centerLng, fallbackLandscape.defaultZoom]);

  // Filtered list based on category filter
  const filteredCompetitors = useMemo(() => {
    if (isDemoMode) {
      return fallbackLandscape.competitors.map((c) => ({
        name: c.name,
        address: c.area,
        latitude: c.lat,
        longitude: c.lng,
        category: c.industry,
        website_url: null,
        map_url: null,
        provider: 'DEMO DATA (Prototype Benchmark)',
        retrieved_at: 'Static Demo Data',
        place_id: c.id,
        distance_km: c.distanceKm,
      }));
    }

    if (selectedCategory === 'All') return competitors;
    return competitors.filter(
      (c) => c.category.toLowerCase().includes(selectedCategory.toLowerCase())
    );
  }, [isDemoMode, fallbackLandscape.competitors, competitors, selectedCategory]);

  // Unique categories for filter chips
  const availableCategories = useMemo(() => {
    const list = isDemoMode
      ? fallbackLandscape.competitors.map((c) => c.industry)
      : competitors.map((c) => c.category);
    const set = new Set(list.filter(Boolean));
    return ['All', ...Array.from(set).slice(0, 5)];
  }, [isDemoMode, fallbackLandscape.competitors, competitors]);

  // Update Map Markers and Bounds
  useEffect(() => {
    const map = mapInstanceRef.current;
    const layers = markersLayerRef.current;
    if (!map || !layers) return;

    layers.clearLayers();
    markerMapRef.current.clear();

    const boundsLatLngs: L.LatLngExpression[] = [];

    // 1. Draw User Hub Marker
    // Live mode: the hub is the searched city's centre. Demo mode: the static demo hub.
    const liveHub = !isDemoMode && searchCenter ? searchCenter : null;
    const userHubLat = liveHub ? liveHub.lat : fallbackLandscape.intendedHub.lat;
    const userHubLng = liveHub ? liveHub.lng : fallbackLandscape.intendedHub.lng;
    const hubLabel = liveHub ? `Search centre: ${liveHub.label}` : fallbackLandscape.intendedHub.area;
    boundsLatLngs.push([userHubLat, userHubLng]);

    const userIcon = L.divIcon({
      className: 'user-hub-pin',
      html: `
        <div style="position: relative; width: 32px; height: 32px; display: flex; align-items: center; justify-content: center;">
          <div style="position: absolute; width: 30px; height: 30px; border-radius: 50%; background: rgba(0, 62, 143, 0.35); animation: ping 2s cubic-bezier(0, 0, 0.2, 1) infinite;"></div>
          <div style="width: 16px; height: 16px; border-radius: 50%; background: #003E8F; border: 2.5px solid #FFFFFF; box-shadow: 0 0 10px rgba(0, 62, 143, 0.9);"></div>
        </div>
      `,
      iconSize: [32, 32],
      iconAnchor: [16, 16],
    });

    const userMarker = L.marker([userHubLat, userHubLng], {
      icon: userIcon,
      zIndexOffset: 1000,
    });

    userMarker.bindPopup(`
      <div style="font-size: 12px; font-family: sans-serif; padding: 4px; min-width: 180px;">
        <div style="color: #003E8F; font-weight: 800; font-size: 10px; text-transform: uppercase;">YOUR INTENDED EXPANSION HUB</div>
        <div style="font-weight: 800; font-size: 14px; color: #1e293b; margin-top: 3px;">${escapeHtml(activePlan.profile.name)}</div>
        <div style="color: #64748b; font-size: 11px; margin-top: 2px;">${escapeHtml(hubLabel)}</div>
        <div style="font-size: 10px; color: #003E8F; margin-top: 4px; font-weight: 600;">Industry: ${escapeHtml(activePlan.profile.industry)}</div>
      </div>
    `);

    userMarker.addTo(layers);

    // 2. Plot Real Competitor / Business Markers
    filteredCompetitors.forEach((comp) => {
      boundsLatLngs.push([comp.latitude, comp.longitude]);

      const compIcon = L.divIcon({
        className: 'competitor-pin',
        html: `
          <div style="width: 20px; height: 20px; display: flex; align-items: center; justify-content: center; cursor: pointer;">
            <div style="width: 13px; height: 13px; border-radius: 50%; background: #8F5E01; border: 2px solid #FFFFFF; box-shadow: 0 0 8px rgba(143, 94, 1, 0.85);"></div>
          </div>
        `,
        iconSize: [20, 20],
        iconAnchor: [10, 10],
      });

      const compMarker = L.marker([comp.latitude, comp.longitude], { icon: compIcon });

      const websiteUrl = safeHttpUrl(comp.website_url);
      const mapUrl = safeHttpUrl(comp.map_url);
      const websiteHtml = websiteUrl
        ? `<div style="margin-top: 6px;"><a href="${escapeHtml(websiteUrl)}" target="_blank" rel="noopener noreferrer" style="color: #003E8F; font-size: 11px; font-weight: 700; text-decoration: underline; display: inline-flex; align-items: center; gap: 4px;">Visit Website &rarr;</a></div>`
        : '';

      const mapLinkHtml = mapUrl
        ? `<div style="margin-top: 3px;"><a href="${escapeHtml(mapUrl)}" target="_blank" rel="noopener noreferrer" style="color: #8F5E01; font-size: 10px; text-decoration: underline;">View on OpenStreetMap &rarr;</a></div>`
        : '';

      compMarker.bindPopup(`
        <div style="font-size: 12px; font-family: sans-serif; padding: 4px; min-width: 210px; max-width: 270px;">
          <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 2px;">
            <span style="color: #8F5E01; font-weight: 800; font-size: 9.5px; text-transform: uppercase;">${isDemoMode ? 'DEMO COMPETITOR' : 'MAPPED REAL BUSINESS'}</span>
            <span style="font-size: 9.5px; color: #64748b; background: #f1f5f9; padding: 2px 6px; border-radius: 4px;">${escapeHtml(comp.category)}</span>
          </div>
          <div style="font-weight: 800; font-size: 13.5px; color: #0f172a; line-height: 1.3;">${escapeHtml(comp.name)}</div>
          <div style="color: #475569; font-size: 11px; margin-top: 3px;">${escapeHtml(comp.address)}</div>
          ${comp.distance_km !== null && comp.distance_km !== undefined ? `<div style="color: #003E8F; font-size: 10.5px; font-weight: 700; margin-top: 4px;">Distance: ${escapeHtml(comp.distance_km)} km from hub</div>` : ''}
          ${websiteHtml}
          ${mapLinkHtml}
          <div style="color: #94a3b8; font-size: 9px; margin-top: 6px; border-top: 1px solid #e2e8f0; padding-top: 4px;">
            Source: ${escapeHtml(comp.provider)}
          </div>
        </div>
      `);

      compMarker.on('click', () => {
        setSelectedCompetitor(comp);
      });

      compMarker.addTo(layers);

      const key = comp.place_id || comp.name;
      markerMapRef.current.set(key, compMarker);
    });

    // Zoom map to fit all points
    if (boundsLatLngs.length > 1) {
      try {
        const bounds = L.latLngBounds(boundsLatLngs);
        map.fitBounds(bounds, { padding: [40, 40], maxZoom: 14 });
      } catch {
        map.setView([userHubLat, userHubLng], fallbackLandscape.defaultZoom);
      }
    } else {
      map.setView([userHubLat, userHubLng], liveHub ? 13 : fallbackLandscape.defaultZoom);
    }
  }, [filteredCompetitors, fallbackLandscape, activePlan.profile.name, activePlan.profile.industry, isDemoMode, searchCenter]);

  // Center on a specific competitor when clicked from the right panel and open popup
  const handleSelectFromList = (comp: CompetitorItem) => {
    setSelectedCompetitor(comp);
    const map = mapInstanceRef.current;
    if (map) {
      map.flyTo([comp.latitude, comp.longitude], 15, { duration: 0.8 });
      const key = comp.place_id || comp.name;
      const marker = markerMapRef.current.get(key);
      if (marker) {
        marker.openPopup();
      }
    }
  };

  return (
    <div>
      <PageHeader
        title={`Competitors — ${country.name}`}
        subtitle={
          isDemoMode
            ? 'Demo data — simulated business density, not live records.'
            : `Registered businesses and offices mapped from ${provider === 'google' ? 'Google Places' : 'OpenStreetMap'}.`
        }
        actions={
          <CountrySwitch
            value={selectedCountryCode}
            onChange={setSelectedCountryCode}
            options={['SG', 'AE', 'DE'].map((code) => ({
              code,
              label: COUNTRIES_DATA[code].name,
              flag: COUNTRIES_DATA[code].flag,
            }))}
          />
        }
      />

      <form onSubmit={handleSearchSubmit} className="cl-toolbar" aria-label="Competitor search">
        <label className="cl-field">
          <span>City / area</span>
          <input
            type="text"
            className="form-input"
            value={cityInput}
            onChange={(e) => setCityInput(e.target.value)}
            disabled={isDemoMode}
          />
        </label>
        <label className="cl-field">
          <span>Industry</span>
          <input
            type="text"
            className="form-input"
            placeholder="e.g. Fintech"
            value={industryInput}
            onChange={(e) => setIndustryInput(e.target.value)}
            disabled={isDemoMode}
          />
        </label>
        <label className="cl-field">
          <span>Data provider</span>
          <select
            className="form-input"
            value={provider}
            onChange={(e) => setProvider(e.target.value as 'osm' | 'google')}
            disabled={isDemoMode}
          >
            <option value="osm">OpenStreetMap (free)</option>
            <option value="google">Google Places (API key)</option>
          </select>
        </label>
        <button type="submit" className="btn-primary cl-search" disabled={isLoading || isDemoMode}>
          {isLoading ? <RefreshCw size={13} className="animate-spin" aria-hidden /> : <Search size={13} aria-hidden />}
          {isLoading ? 'Searching…' : 'Search'}
        </button>
        <button
          type="button"
          className="ds-link cl-demo"
          aria-pressed={isDemoMode}
          onClick={() => setIsDemoMode(!isDemoMode)}
        >
          {isDemoMode ? 'Exit demo data' : 'Use demo data'}
        </button>
      </form>

      {errorMessage && (
        <p className="ds-note ds-note--error" role="alert">
          <AlertTriangle size={15} aria-hidden style={{ flexShrink: 0, marginTop: 2 }} />
          <span>
            {errorMessage}{' '}
            <button type="button" className="ds-link" onClick={() => executeSearch()}>
              Retry
            </button>
          </span>
        </p>
      )}

      <div className="cl-layout">
        <div className="cl-map">
          <div className="cl-legend" aria-hidden>
            <span><i className="cl-dot cl-dot--hub" /> Your hub</span>
            <span><i className="cl-dot cl-dot--biz" /> {isDemoMode ? 'Demo competitor' : 'Mapped business'}</span>
          </div>

          <div ref={mapContainerRef} className="cl-map__canvas" />

          {selectedCompetitor && (
            <div className="cl-pick" role="region" aria-label="Selected business">
              <div>
                <strong className="ds-strong">{selectedCompetitor.name}</strong>
                <span className="ds-faint"> · {selectedCompetitor.category}</span>
                <div className="ds-faint">
                  {selectedCompetitor.address}
                  {selectedCompetitor.distance_km !== null && selectedCompetitor.distance_km !== undefined && (
                    <> · {selectedCompetitor.distance_km} km from hub</>
                  )}
                </div>
              </div>
              <div className="ds-actions">
                {safeHttpUrl(selectedCompetitor.website_url) && (
                  <a
                    href={safeHttpUrl(selectedCompetitor.website_url) ?? undefined}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="ds-icon-btn"
                    aria-label="Open website"
                    data-tip="Open website"
                  >
                    <Globe size={15} aria-hidden />
                  </a>
                )}
                {safeHttpUrl(selectedCompetitor.map_url) && (
                  <a
                    href={safeHttpUrl(selectedCompetitor.map_url) ?? undefined}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="ds-icon-btn"
                    aria-label="View on map provider"
                    data-tip="View on map provider"
                  >
                    <ExternalLink size={15} aria-hidden />
                  </a>
                )}
                <IconAction label="Clear selection" icon={<X size={15} aria-hidden />} onClick={() => setSelectedCompetitor(null)} />
              </div>
            </div>
          )}
        </div>

        <aside className="cl-panel" aria-label="Search results">
          <div className="ds-section-head">
            <h2 className="ds-section-title">
              {country.flag} {cityInput || country.name}
              <InfoTip label="About this data" align="end">
                {isDemoMode ? (
                  <p>Demo data: simulated business density for modelling, not real records.</p>
                ) : (
                  <p>
                    Results are community-mapped businesses from OpenStreetMap (ODbL licence), or Google Places when
                    selected. Public Overpass servers are rate-limited; repeat searches are cached locally. Results do
                    not represent a full market census or market share.
                  </p>
                )}
              </InfoTip>
            </h2>
          </div>

          <p className="ds-faint cl-meta">
            <span className="ds-strong ds-num">{filteredCompetitors.length}</span> matching · 4 km radius
            {searchMeta && !isDemoMode && <> · {searchMeta.provider} · {industryInput}</>}
          </p>

          {availableCategories.length > 2 && (
            <div className="cl-chips" role="radiogroup" aria-label="Category">
              {availableCategories.map((cat) => (
                <button
                  key={cat}
                  type="button"
                  role="radio"
                  aria-checked={selectedCategory === cat}
                  className={`ds-seg__btn${selectedCategory === cat ? ' is-on' : ''}`}
                  onClick={() => setSelectedCategory(cat)}
                >
                  {cat}
                </button>
              ))}
            </div>
          )}

          {isLoading ? (
            <p className="ds-faint cl-empty">
              <RefreshCw size={16} className="animate-spin" aria-hidden /> Retrieving business records…
            </p>
          ) : filteredCompetitors.length === 0 ? (
            <div className="cl-empty">
              <p className="ds-strong">No matching businesses</p>
              <p className="ds-faint">
                Nothing matched “{industryInput}” in {cityInput || country.name}. A low count reflects search terms
                and mapping coverage, not an absence of competition.
              </p>
            </div>
          ) : (
            <ul className="cl-list">
              {filteredCompetitors.map((comp, idx) => {
                const isSelected = selectedCompetitor?.name === comp.name;
                return (
                  <li key={comp.place_id || idx}>
                    <button
                      type="button"
                      className={`cl-item${isSelected ? ' is-selected' : ''}`}
                      aria-pressed={isSelected}
                      onClick={() => handleSelectFromList(comp)}
                    >
                      <span className="cl-item__top">
                        <span className="ds-row-label">{comp.name}</span>
                        {comp.distance_km !== null && comp.distance_km !== undefined && (
                          <span className="ds-num ds-faint">{comp.distance_km} km</span>
                        )}
                      </span>
                      <span className="ds-row-meta">
                        {comp.category}
                        {comp.address ? ` · ${comp.address}` : ''}
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </aside>
      </div>
    </div>
  );
};
