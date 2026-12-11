import React, { useEffect, useRef, useState, useCallback, useMemo } from 'react';
import L from 'leaflet';
import { usePlan } from '../../context/PlanContext';
import { apiService, type CompetitorItem, type CompetitorSearchResponse } from '../../services/apiService';
import { COUNTRIES_DATA } from '../../data/countriesData';
import { COMPETITOR_DATA } from '../../data/competitorData';
import { escapeHtml, safeHttpUrl } from '../../utils/safe';
import {
  Search,
  RefreshCw,
  Globe,
  ExternalLink,
  Info,
  AlertTriangle,
  Compass,
} from 'lucide-react';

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
          friendlyMsg = 'Backend server unreachable. Please verify that the FastAPI backend is running on http://127.0.0.1:8001.';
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
      {/* Top Header Bar */}
      <div className="flex-between" style={{ marginBottom: '16px', flexWrap: 'wrap', gap: '12px' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <h1 style={{ fontSize: '24px', fontWeight: 800, color: 'var(--color-dark-navy)' }}>
              Competitor & Ecosystem Intelligence
            </h1>
            {isDemoMode ? (
              <span
                style={{
                  backgroundColor: '#fef3c7',
                  color: '#92400e',
                  border: '1px solid #fde68a',
                  fontSize: '11px',
                  fontWeight: 800,
                  padding: '2px 8px',
                  borderRadius: '4px',
                  textTransform: 'uppercase',
                  letterSpacing: '0.5px',
                }}
              >
                DEMO DATA ACTIVE
              </span>
            ) : (
              <span
                style={{
                  backgroundColor: '#ecfdf5',
                  color: '#065f46',
                  border: '1px solid #a7f3d0',
                  fontSize: '11px',
                  fontWeight: 800,
                  padding: '2px 8px',
                  borderRadius: '4px',
                  textTransform: 'uppercase',
                  letterSpacing: '0.5px',
                }}
              >
                OPENSTREETMAP LIVE
              </span>
            )}
          </div>
          <p style={{ fontSize: '13px', color: 'var(--text-muted)' }}>
            Spatial mapping of real registered businesses, corporate offices, and tech hubs in{' '}
            <strong>{country.name}</strong> via OpenStreetMap public API.
          </p>
        </div>

        {/* Search & Provider Controls Form */}
        <form onSubmit={handleSearchSubmit} style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
          {/* Country Switcher */}
          <div style={{ display: 'flex', gap: '4px' }}>
            {['SG', 'AE', 'DE'].map((code) => {
              const c = COUNTRIES_DATA[code];
              const isSelected = selectedCountryCode === code;
              return (
                <button
                  key={code}
                  type="button"
                  style={{
                    padding: '6px 12px',
                    borderRadius: 'var(--radius-sm)',
                    border: isSelected ? '1px solid var(--color-primary-blue)' : '1px solid var(--border-color)',
                    backgroundColor: isSelected ? 'var(--color-primary-blue)' : '#FFFFFF',
                    color: isSelected ? '#FFFFFF' : 'var(--text-primary)',
                    fontWeight: isSelected ? 800 : 500,
                    fontSize: '12px',
                    cursor: 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '4px',
                  }}
                  onClick={() => setSelectedCountryCode(code)}
                >
                  <span>{c.flag}</span>
                  <span>{c.name}</span>
                </button>
              );
            })}
          </div>

          {/* City Input */}
          <input
            type="text"
            className="form-input"
            style={{ width: '110px', padding: '6px 10px', fontSize: '12px' }}
            placeholder="City / Area"
            value={cityInput}
            onChange={(e) => setCityInput(e.target.value)}
            disabled={isDemoMode}
          />

          {/* Industry Input */}
          <input
            type="text"
            className="form-input"
            style={{ width: '130px', padding: '6px 10px', fontSize: '12px' }}
            placeholder="Industry (e.g. Fintech)"
            value={industryInput}
            onChange={(e) => setIndustryInput(e.target.value)}
            disabled={isDemoMode}
          />

          {/* Configurable Data Provider Selector */}
          <select
            className="form-input"
            style={{ width: '135px', padding: '6px 8px', fontSize: '11px', fontWeight: 600 }}
            value={provider}
            onChange={(e) => setProvider(e.target.value as 'osm' | 'google')}
            disabled={isDemoMode}
            title="Configurable Data Provider"
          >
            <option value="osm">OSM Overpass (Free)</option>
            <option value="google">Google Places (API Key)</option>
          </select>

          {/* Search Button */}
          <button
            type="submit"
            className="btn-primary"
            style={{
              padding: '6px 14px',
              fontSize: '12px',
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
            }}
            disabled={isLoading || isDemoMode}
          >
            {isLoading ? (
              <>
                <RefreshCw size={13} className="animate-spin" /> Querying OSM...
              </>
            ) : (
              <>
                <Search size={13} /> Search
              </>
            )}
          </button>

          {/* Demo Mode Toggle */}
          <button
            type="button"
            style={{
              padding: '6px 10px',
              fontSize: '11px',
              borderRadius: 'var(--radius-sm)',
              border: isDemoMode ? '1px solid #f59e0b' : '1px solid var(--border-color)',
              backgroundColor: isDemoMode ? '#fffbeb' : '#ffffff',
              color: isDemoMode ? '#92400e' : 'var(--text-muted)',
              cursor: 'pointer',
              fontWeight: 600,
            }}
            onClick={() => setIsDemoMode(!isDemoMode)}
            title="Toggle between Live OpenStreetMap API and offline simulation benchmark"
          >
            {isDemoMode ? 'Exit Demo' : 'Demo Data'}
          </button>
        </form>
      </div>

      {/* Error Alert with Actionable Help */}
      {errorMessage && (
        <div
          style={{
            padding: '12px 16px',
            borderRadius: '6px',
            backgroundColor: '#fef2f2',
            border: '1px solid #fecaca',
            color: '#991b1b',
            marginBottom: '16px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            fontSize: '12.5px',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <AlertTriangle size={16} style={{ flexShrink: 0 }} />
            <span>{errorMessage}</span>
          </div>
          <button
            type="button"
            className="btn-primary btn-sm"
            style={{ fontSize: '11px', padding: '4px 10px' }}
            onClick={() => executeSearch()}
          >
            Retry
          </button>
        </div>
      )}

      {/* Main Grid: 68% Interactive Map + 32% Intelligence Panel */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'minmax(0, 68%) minmax(0, 32%)',
          gap: '20px',
          height: '660px',
        }}
      >
        {/* Left: 68% Dark Navy Map Viewport */}
        <div
          className="argus-card"
          style={{
            padding: 0,
            overflow: 'hidden',
            position: 'relative',
            display: 'flex',
            flexDirection: 'column',
            backgroundColor: '#14243A',
            border: '1px solid var(--border-color)',
          }}
        >
          {/* Map Legend Overlay */}
          <div
            style={{
              position: 'absolute',
              top: '14px',
              left: '14px',
              zIndex: 1000,
              backgroundColor: 'rgba(20, 36, 58, 0.92)',
              backdropFilter: 'blur(8px)',
              border: '1px solid rgba(173, 208, 255, 0.25)',
              borderRadius: 'var(--radius-sm)',
              padding: '10px 14px',
              display: 'flex',
              alignItems: 'center',
              flexWrap: 'wrap',
              gap: '14px',
              fontSize: '11px',
              fontWeight: 600,
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
              <div
                style={{
                  width: '10px',
                  height: '10px',
                  borderRadius: '50%',
                  backgroundColor: '#003E8F',
                  border: '1.5px solid #FFFFFF',
                }}
              />
              <span style={{ color: '#FFFFFF' }}>Your Hub</span>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
              <div
                style={{
                  width: '9px',
                  height: '9px',
                  borderRadius: '50%',
                  backgroundColor: '#8F5E01',
                  border: '1px solid #FFFFFF',
                }}
              />
              <span style={{ color: '#FFFFFF' }}>
                {isDemoMode ? 'Demo Competitor' : 'Mapped Real Business'}
              </span>
            </div>

            <div style={{ height: '14px', width: '1px', backgroundColor: 'rgba(173, 208, 255, 0.3)' }} />

            <span style={{ color: '#FFD482', fontSize: '10.5px', fontWeight: 600 }}>
              {isDemoMode
                ? 'DEMO DATA (Offline Simulation)'
                : 'Provider: OpenStreetMap Overpass (Free Public ODbL)'}
            </span>
          </div>

          {/* Interactive Leaflet Map Div */}
          <div ref={mapContainerRef} style={{ width: '100%', height: '100%', minHeight: '500px' }} />

          {/* Selected Marker Floating Card */}
          {selectedCompetitor && (
            <div
              style={{
                position: 'absolute',
                bottom: '16px',
                left: '16px',
                right: '16px',
                zIndex: 1000,
                backgroundColor: '#FFFFFF',
                border: '2px solid var(--color-primary-blue)',
                borderRadius: 'var(--radius-sm)',
                padding: '12px 16px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                boxShadow: 'var(--shadow-lg)',
                gap: '12px',
              }}
            >
              <div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <strong style={{ fontSize: '14px', color: 'var(--color-dark-navy)' }}>
                    {selectedCompetitor.name}
                  </strong>
                  <span
                    className="tag-chip"
                    style={{ fontSize: '10px', backgroundColor: 'var(--color-light-blue)', color: 'var(--color-dark-navy)' }}
                  >
                    {selectedCompetitor.category}
                  </span>
                </div>
                <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginTop: '2px' }}>
                  {selectedCompetitor.address}
                  {selectedCompetitor.distance_km !== null && selectedCompetitor.distance_km !== undefined && (
                    <span> • <strong>{selectedCompetitor.distance_km} km</strong> from hub</span>
                  )}
                </div>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexShrink: 0 }}>
                {safeHttpUrl(selectedCompetitor.website_url) && (
                  <a
                    href={safeHttpUrl(selectedCompetitor.website_url) ?? undefined}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="btn-primary btn-sm"
                    style={{ fontSize: '11px', display: 'flex', alignItems: 'center', gap: '4px' }}
                  >
                    <Globe size={12} /> Website
                  </a>
                )}
                {safeHttpUrl(selectedCompetitor.map_url) && (
                  <a
                    href={safeHttpUrl(selectedCompetitor.map_url) ?? undefined}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="btn-secondary btn-sm"
                    style={{ fontSize: '11px', display: 'flex', alignItems: 'center', gap: '4px' }}
                  >
                    <ExternalLink size={12} /> View on OSM
                  </a>
                )}
                <button
                  type="button"
                  style={{
                    fontSize: '12px',
                    color: 'var(--text-muted)',
                    background: 'none',
                    border: 'none',
                    cursor: 'pointer',
                    padding: '4px 6px',
                  }}
                  onClick={() => setSelectedCompetitor(null)}
                >
                  ✕
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Right: 32% Intelligence Panel */}
        <div
          className="argus-card"
          style={{
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
            overflowY: 'auto',
            backgroundColor: '#FFFFFF',
          }}
        >
          <div>
            {/* Header with Search Meta */}
            <div style={{ borderBottom: '1px solid var(--border-color)', paddingBottom: '12px', marginBottom: '14px' }}>
              <div style={{ fontSize: '10px', fontWeight: 800, color: 'var(--color-primary-blue)', textTransform: 'uppercase', letterSpacing: '0.6px' }}>
                SPATIAL MARKET DATA
              </div>
              <h2 style={{ fontSize: '17px', fontWeight: 800, color: 'var(--color-dark-navy)', marginTop: '2px' }}>
                {country.flag} {cityInput || country.name} Ecosystem
              </h2>
              {searchMeta && !isDemoMode && (
                <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginTop: '2px' }}>
                  Provider: <strong>{searchMeta.provider}</strong> • Industry: {industryInput}
                </div>
              )}
            </div>

            {/* Metrics Grid */}
            <div className="grid-2" style={{ gap: '10px', marginBottom: '14px' }}>
              <div style={{ backgroundColor: 'var(--bg-card-subtle)', padding: '10px 12px', borderRadius: '6px', border: '1px solid var(--border-color)' }}>
                <div style={{ fontSize: '10px', color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                  Matching Entities
                </div>
                <div style={{ fontSize: '20px', fontWeight: 800, color: 'var(--color-dark-navy)', marginTop: '2px' }}>
                  {filteredCompetitors.length} Found
                </div>
              </div>

              <div style={{ backgroundColor: 'var(--bg-card-subtle)', padding: '10px 12px', borderRadius: '6px', border: '1px solid var(--border-color)' }}>
                <div style={{ fontSize: '10px', color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                  Search Scope
                </div>
                <div style={{ fontSize: '14px', fontWeight: 800, color: 'var(--color-primary-blue)', marginTop: '4px' }}>
                  4 km Radius
                </div>
              </div>
            </div>

            {/* Category Filter Chips */}
            {availableCategories.length > 2 && (
              <div style={{ marginBottom: '12px' }}>
                <div style={{ fontSize: '11px', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: '6px' }}>
                  Category Filters
                </div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '4px' }}>
                  {availableCategories.map((cat) => (
                    <button
                      key={cat}
                      type="button"
                      style={{
                        padding: '3px 8px',
                        fontSize: '11px',
                        borderRadius: '4px',
                        border: selectedCategory === cat ? '1px solid var(--color-primary-blue)' : '1px solid var(--border-color)',
                        backgroundColor: selectedCategory === cat ? 'var(--color-primary-blue)' : '#f8fafc',
                        color: selectedCategory === cat ? '#ffffff' : 'var(--text-primary)',
                        cursor: 'pointer',
                        fontWeight: selectedCategory === cat ? 700 : 500,
                      }}
                      onClick={() => setSelectedCategory(cat)}
                    >
                      {cat}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Synchronized Business Results List */}
            <div>
              <div style={{ fontSize: '11px', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: '8px' }}>
                Mapped Real Businesses ({filteredCompetitors.length})
              </div>

              {isLoading ? (
                <div style={{ padding: '30px 10px', textAlign: 'center', color: 'var(--text-muted)', fontSize: '12px' }}>
                  <RefreshCw size={20} className="animate-spin" style={{ margin: '0 auto 8px auto', display: 'block' }} />
                  Retrieving real business records from OpenStreetMap Overpass...
                </div>
              ) : filteredCompetitors.length === 0 ? (
                <div
                  style={{
                    padding: '24px 16px',
                    textAlign: 'center',
                    backgroundColor: 'var(--bg-card-subtle)',
                    borderRadius: '8px',
                    border: '1px dashed var(--border-color)',
                    fontSize: '12px',
                    color: 'var(--text-muted)',
                  }}
                >
                  <Compass size={24} style={{ margin: '0 auto 8px auto', display: 'block', color: 'var(--text-muted)' }} />
                  <strong>No matching businesses returned</strong>
                  <p style={{ marginTop: '4px', fontSize: '11px', lineHeight: '1.4' }}>
                    The query returned no matching entities for <em>"{industryInput}"</em> in {cityInput || country.name}.
                    <br />
                    <em>Note: A low or zero result count reflects search criteria and community mapping coverage, not an absence of market competition.</em>
                  </p>
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', maxHeight: '280px', overflowY: 'auto' }}>
                  {filteredCompetitors.map((comp, idx) => {
                    const isSelected = selectedCompetitor?.name === comp.name;
                    return (
                      <div
                        key={comp.place_id || idx}
                        style={{
                          padding: '8px 10px',
                          borderRadius: '6px',
                          backgroundColor: isSelected ? 'rgba(0, 62, 143, 0.08)' : '#FFFFFF',
                          border: isSelected ? '1px solid var(--color-primary-blue)' : '1px solid var(--border-color)',
                          fontSize: '12px',
                          cursor: 'pointer',
                          transition: 'all 0.15s ease',
                        }}
                        onClick={() => handleSelectFromList(comp)}
                      >
                        <div className="flex-between">
                          <strong style={{ color: isSelected ? 'var(--color-primary-blue)' : 'var(--text-primary)' }}>
                            {comp.name}
                          </strong>
                          {comp.distance_km !== null && comp.distance_km !== undefined && (
                            <span className="text-mono" style={{ fontSize: '11px', color: 'var(--color-golden-brown)', fontWeight: 700 }}>
                              {comp.distance_km} km
                            </span>
                          )}
                        </div>
                        <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginTop: '2px' }}>
                          {comp.category} • {comp.address}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>

          {/* Transparency & Disclaimer Banner */}
          <div
            className="card-financial"
            style={{
              padding: '10px 12px',
              borderRadius: '6px',
              fontSize: '11px',
              marginTop: '16px',
              display: 'flex',
              alignItems: 'flex-start',
              gap: '6px',
            }}
          >
            <Info size={14} color="var(--color-golden-brown)" style={{ flexShrink: 0, marginTop: '2px' }} />
            <div>
              <strong>Transparency Note:</strong>{' '}
              {isDemoMode ? (
                <span>
                  Displaying <em>DEMO DATA</em> for simulated business density modeling.
                </span>
              ) : (
                <span>
                  Results reflect community-mapped businesses from <strong>OpenStreetMap Overpass</strong> under ODbL license.
                  Public Overpass servers have community rate limits; repeat searches are locally cached.
                  Results do not imply total market census or market share.
                </span>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
