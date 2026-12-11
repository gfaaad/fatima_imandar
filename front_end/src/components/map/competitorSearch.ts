import { ApiError, type CompetitorItem } from '../../services/apiService';
import { COUNTRIES_DATA } from '../../data/countriesData';
import { escapeHtml, safeHttpUrl } from '../../utils/safe';

export interface MapCentre {
  lat: number;
  lng: number;
  label: string;
}

export interface CityPreset {
  name: string;
  lat: number;
  lng: number;
}

/** First entry is the default city. Any other city typed by the user is looked up by the backend. */
export const CITY_PRESETS: Record<string, CityPreset[]> = {
  SG: [{ name: 'Singapore', lat: 1.2838, lng: 103.8591 }],
  AE: [
    { name: 'Dubai', lat: 25.2048, lng: 55.2708 },
    { name: 'Abu Dhabi', lat: 24.4539, lng: 54.3773 },
  ],
  DE: [
    { name: 'Munich', lat: 48.1351, lng: 11.582 },
    { name: 'Berlin', lat: 52.52, lng: 13.405 },
    { name: 'Frankfurt', lat: 50.1109, lng: 8.6821 },
    { name: 'Hamburg', lat: 53.5511, lng: 9.9937 },
  ],
};

export const presetsFor = (countryCode: string): CityPreset[] => CITY_PRESETS[countryCode] ?? CITY_PRESETS.SG;

export function countryCentre(countryCode: string): MapCentre {
  const city = presetsFor(countryCode)[0];
  return { lat: city.lat, lng: city.lng, label: `${city.name}, ${COUNTRIES_DATA[countryCode]?.name ?? countryCode}` };
}

export const itemKey = (c: CompetitorItem): string => c.place_id || `${c.name}@${c.latitude},${c.longitude}`;

export const hasValidPosition = (c: { latitude: number; longitude: number }): boolean =>
  Number.isFinite(c.latitude) && Number.isFinite(c.longitude) && Math.abs(c.latitude) <= 90 && Math.abs(c.longitude) <= 180;

/** Popup HTML. Every provider string is escaped: anyone can edit names and URLs in OpenStreetMap. */
export function popupHtml(c: CompetitorItem): string {
  const website = safeHttpUrl(c.website_url);
  const listing = safeHttpUrl(c.map_url);
  const link = (url: string, text: string) =>
    `<a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${text}</a>`;
  return [
    '<div class="cl-popup">',
    `<strong>${escapeHtml(c.name)}</strong>`,
    `<span>${escapeHtml(c.category)}${c.industry_match === false ? ' · other sector' : ''}</span>`,
    `<span>${escapeHtml(c.address)}</span>`,
    c.distance_km != null ? `<span>${escapeHtml(c.distance_km)} km from the search centre</span>` : '',
    website ? link(website, 'Website') : '',
    listing ? link(listing, 'Open map listing') : '',
    `<small>Source: ${escapeHtml(c.provider)}</small>`,
    '</div>',
  ].join('');
}

/** Decides by status and code; the backend's own message is already written for users. */
export function searchErrorMessage(error: unknown): string {
  if (!(error instanceof ApiError)) return 'The search failed unexpectedly. Retry, or reload the page.';
  if (error.code === 'provider_not_configured') {
    return 'Google Places needs an API key (GOOGLE_PLACES_API_KEY in backend/.env). Choose OpenStreetMap instead.';
  }
  if (error.status === 401) return 'Your session has ended. Sign in again to search.';
  return error.detail;
}

export function formatTimestamp(iso: string): string {
  const date = new Date(iso);
  return Number.isNaN(date.getTime())
    ? iso
    : date.toLocaleString(undefined, { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}
