import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError, ApiService, type CompetitorItem, type CompetitorSearchResponse } from '../../services/apiService';
import { SAMPLE_PLAN } from '../../test/fixtures';
import { CompetitorLandscapeView } from './CompetitorLandscapeView';
import { hasValidPosition, popupHtml, searchErrorMessage } from './competitorSearch';

const plan = vi.hoisted(() => ({ country: 'SG' }));
vi.mock('../../context/PlanContext', () => ({
  usePlan: () => ({ selectedCountryCode: plan.country, setSelectedCountryCode: () => {}, activePlan: SAMPLE_PLAN }),
}));
// Leaflet needs a real layout engine; the map itself is checked in a browser.
vi.mock('./CompetitorMap', () => ({
  CompetitorMap: ({ centre, items }: { centre: { label: string }; items: CompetitorItem[] }) => (
    <div data-testid="map">{`${centre.label}|${items.length}`}</div>
  ),
}));

const item = (over: Partial<CompetitorItem> = {}): CompetitorItem => ({
  name: 'Acme IT', address: 'Raffles Place', latitude: 1.28, longitude: 103.85, category: 'IT & Software',
  provider: 'OpenStreetMap Overpass', retrieved_at: '2026-12-12T00:00:00Z', place_id: 'osm_node_1', industry_match: true, ...over,
});
const answer = (results: CompetitorItem[], area: string): CompetitorSearchResponse => ({
  results, total_found: results.length, search_area: area, industry: 'Software', provider: 'OpenStreetMap Overpass',
  retrieved_at: '2026-12-12T00:00:00Z', cached: false, notice: 'n', search_center: { lat: 1, lng: 1 },
});

beforeEach(() => {
  plan.country = 'SG';
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe('CompetitorLandscapeView', () => {
  it('ignores the slow answer of the previous country', async () => {
    const pending: ((r: CompetitorSearchResponse) => void)[] = [];
    vi.spyOn(ApiService, 'searchCompetitors').mockImplementation(() => new Promise((resolve) => pending.push(resolve)));
    const view = render(<CompetitorLandscapeView />);
    plan.country = 'DE';
    view.rerender(<CompetitorLandscapeView />);
    expect(screen.getByTestId('map').textContent).toBe('Munich, Germany|0'); // moves before the answer arrives
    await act(async () => pending[1](answer([item({ name: 'Munich IT' })], 'Munich, Germany')));
    await act(async () => pending[0](answer([item(), item({ place_id: 'x' })], 'Singapore, Singapore')));
    expect(screen.getByTestId('map').textContent).toBe('Munich, Germany|1');
  });

  it('shows the backend message and retries', async () => {
    const spy = vi
      .spyOn(ApiService, 'searchCompetitors')
      .mockRejectedValueOnce(new ApiError(502, 'The public OpenStreetMap servers are unavailable right now.', 'upstream_error'))
      .mockResolvedValueOnce(answer([item()], 'Singapore, Singapore'));
    render(<CompetitorLandscapeView />);
    expect((await screen.findByRole('alert')).textContent).toContain('servers are unavailable');
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }));
    expect(await screen.findByText('Acme IT')).toBeTruthy();
    expect(spy).toHaveBeenCalledTimes(2);
  });

  it('never offers invented businesses', async () => {
    vi.spyOn(ApiService, 'searchCompetitors').mockResolvedValue(answer([], 'Singapore, Singapore'));
    render(<CompetitorLandscapeView />);
    expect(await screen.findByText('No mapped businesses found')).toBeTruthy();
    expect(screen.queryByText(/demo/i)).toBeNull();
  });
});

describe('map helpers', () => {
  it('escapes provider text in popups', () => {
    const html = popupHtml(item({ name: '<img src=x onerror=alert(1)>', website_url: 'javascript:alert(1)' }));
    expect(html).not.toContain('<img');
    expect(html).not.toContain('javascript:');
  });
  it('rejects impossible coordinates', () => {
    expect(hasValidPosition({ latitude: 91, longitude: 0 })).toBe(false);
    expect(hasValidPosition({ latitude: NaN, longitude: 0 })).toBe(false);
    expect(hasValidPosition({ latitude: 25.2, longitude: 55.3 })).toBe(true);
  });
  it('explains a missing Google key', () => {
    expect(searchErrorMessage(new ApiError(400, 'x', 'provider_not_configured'))).toContain('GOOGLE_PLACES_API_KEY');
  });
});
