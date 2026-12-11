import React, { useEffect, useRef, useState } from 'react';
import L from 'leaflet';
import type { CompetitorCluster, CompetitorItem } from '../../services/apiService';
import { escapeHtml } from '../../utils/safe';
import { itemKey, popupHtml, type MapCentre } from './competitorSearch';

interface Props {
  centre: MapCentre;
  items: CompetitorItem[];
  clusters: CompetitorCluster[];
  selected: CompetitorItem | null;
  onSelect: (item: CompetitorItem) => void;
}

const pin = (kind: 'hub' | 'biz' | 'other', size: number) =>
  L.divIcon({
    className: 'cl-pin',
    html: `<i class="cl-dot cl-dot--${kind}"></i>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
  });

export const CompetitorMap: React.FC<Props> = ({ centre, items, clusters, selected, onSelect }) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const tilesRef = useRef<L.TileLayer | null>(null);
  const layerRef = useRef<L.LayerGroup | null>(null);
  const markersRef = useRef<Map<string, L.Marker>>(new Map());
  const onSelectRef = useRef(onSelect);
  const [tilesFailed, setTilesFailed] = useState(false);

  useEffect(() => {
    onSelectRef.current = onSelect;
  }, [onSelect]);

  // Create the map once; later effects only move it and redraw markers.
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    const map = L.map(container).setView([centre.lat, centre.lng], 13);
    const tiles = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution:
        '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a> contributors',
    });
    tiles.on('tileerror', () => setTilesFailed(true));
    tiles.on('tileload', () => setTilesFailed(false));
    tiles.addTo(map);
    mapRef.current = map;
    tilesRef.current = tiles;
    layerRef.current = L.layerGroup().addTo(map);

    // Leaflet measures its container only once; re-measure when the layout changes.
    const observer =
      typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(() => map.invalidateSize({ animate: false }));
    observer?.observe(container);

    const markers = markersRef.current;
    return () => {
      observer?.disconnect();
      map.remove();
      mapRef.current = null;
      tilesRef.current = null;
      layerRef.current = null;
      markers.clear();
    };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const map = mapRef.current;
    const layer = layerRef.current;
    if (!map || !layer) return;
    map.closePopup();
    layer.clearLayers();
    markersRef.current.clear();

    clusters.forEach((c) => {
      L.circle([c.center.lat, c.center.lng], { radius: 350 + c.size * 12, color: '#8f5e01', weight: 1, fillOpacity: 0.1 })
        .bindTooltip(`Cluster of ${c.size} businesses`)
        .addTo(layer);
    });

    L.marker([centre.lat, centre.lng], {
      icon: pin('hub', 22),
      zIndexOffset: 1000,
      title: `Search centre: ${centre.label}`,
    })
      .bindPopup(`<div class="cl-popup"><strong>Search centre</strong><span>${escapeHtml(centre.label)}</span></div>`)
      .addTo(layer);

    const bounds = L.latLngBounds([[centre.lat, centre.lng]]);
    items.forEach((item) => {
      const marker = L.marker([item.latitude, item.longitude], {
        icon: pin(item.industry_match === false ? 'other' : 'biz', 18),
        title: item.name,
      });
      marker.bindPopup(popupHtml(item), { maxWidth: 260 });
      marker.on('click', () => onSelectRef.current(item));
      marker.addTo(layer);
      markersRef.current.set(itemKey(item), marker);
      bounds.extend([item.latitude, item.longitude]);
    });

    if (items.length) map.fitBounds(bounds, { padding: [40, 40], maxZoom: 16 });
    else map.setView([centre.lat, centre.lng], 13);
  }, [centre, items, clusters]);

  useEffect(() => {
    const map = mapRef.current;
    const marker = selected ? markersRef.current.get(itemKey(selected)) : undefined;
    if (!map || !marker || !selected) return;
    map.setView([selected.latitude, selected.longitude], Math.max(map.getZoom(), 16), { animate: false });
    marker.openPopup();
  }, [selected]);

  return (
    <div className="cl-map">
      <div className="cl-legend" aria-hidden>
        <span>
          <i className="cl-dot cl-dot--hub" /> Search centre
        </span>
        <span>
          <i className="cl-dot cl-dot--biz" /> Industry match
        </span>
        <span>
          <i className="cl-dot cl-dot--other" /> Other sector
        </span>
      </div>
      {tilesFailed && (
        <div className="cl-tile-error" role="alert">
          The map background could not be loaded. Markers are still accurate.{' '}
          <button
            type="button"
            className="ds-link"
            onClick={() => {
              setTilesFailed(false);
              tilesRef.current?.redraw();
            }}
          >
            Retry
          </button>
        </div>
      )}
      <div ref={containerRef} className="cl-map__canvas" role="region" aria-label={`Map of businesses around ${centre.label}`} />
    </div>
  );
};
