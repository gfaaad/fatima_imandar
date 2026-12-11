import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError, ApiService, API_ERROR_EVENT, isPersistedId, mapBackendPlanToExpansionPlan } from './apiService';
import { SAMPLE_PLAN } from '../test/fixtures';

function mockFetch(status: number, body: unknown, headers: Record<string, string> = {}) {
  return vi.spyOn(globalThis, 'fetch').mockResolvedValue(
    new Response(status === 204 ? null : JSON.stringify(body), {
      status,
      headers: { 'Content-Type': 'application/json', ...headers },
    }),
  );
}

afterEach(() => vi.restoreAllMocks());

describe('isPersistedId', () => {
  it('distinguishes server UUIDs from demo ids', () => {
    expect(isPersistedId('3f2b8c1e-4d5a-4b6c-9d7e-8f9a0b1c2d3e')).toBe(true);
    expect(isPersistedId(SAMPLE_PLAN.id)).toBe(false);
    expect(isPersistedId('wf-1712345')).toBe(false);
    expect(isPersistedId(undefined)).toBe(false);
  });
});

describe('mapBackendPlanToExpansionPlan', () => {
  const base = {
    id: '3f2b8c1e-4d5a-4b6c-9d7e-8f9a0b1c2d3e',
    company_id: '11111111-1111-4111-8111-111111111111',
    title: 'Real plan',
    target_country_code: 'AE',
    budget: null,
    currency: 'INR',
    profile_data: { name: 'Acme', industry: 'FinTech' },
    workforce: [],
  };

  it('never substitutes demo workforce for a plan with no roles', () => {
    const plan = mapBackendPlanToExpansionPlan(base as never);
    expect(plan.workforce).toEqual([]);
  });

  it('does not invent a budget', () => {
    const plan = mapBackendPlanToExpansionPlan(base as never);
    expect(plan.profile.expansionBudgetHomeCurrency).toBe(0);
  });

  it('leaves missing company fields blank instead of filling in a sample company', () => {
    const plan = mapBackendPlanToExpansionPlan({ ...base, profile_data: {} } as never);
    expect(plan.profile.name).toBe('');
    expect(plan.profile.industry).toBe('');
    expect(plan.profile.currentCountry).toBe('');
    expect(plan.objectives).toEqual([]);
    expect(plan.selectedCountries).toEqual(['AE']);
  });
});

describe('request error handling', () => {
  it('exposes the backend error code and request id', async () => {
    mockFetch(403, { detail: 'This action requires the analyst role or higher.', code: 'forbidden', request_id: 'abc123' });
    const err = await ApiService.getPlans().catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(403);
    expect(err.code).toBe('forbidden');
    expect(err.requestId).toBe('abc123');
    expect(err.message).toBe('This action requires the analyst role or higher.');
  });

  it('turns validation arrays into readable messages', async () => {
    mockFetch(422, {
      detail: [{ loc: ['body', 'industry'], msg: "Value error, Unsupported industry 'Mining'" }],
      code: 'validation_error',
    });
    const err = await ApiService.getPlans().catch((e) => e);
    expect(err.detail).toBe("industry: Value error, Unsupported industry 'Mining'");
  });

  it('broadcasts migration_pending so the app can show one banner', async () => {
    const listener = vi.fn();
    window.addEventListener(API_ERROR_EVENT, listener);
    mockFetch(503, { detail: 'Database migration pending', code: 'migration_pending' });
    await ApiService.getPlans().catch(() => undefined);
    window.removeEventListener(API_ERROR_EVENT, listener);
    expect(listener).toHaveBeenCalledTimes(1);
  });

  it('reports an unreachable backend clearly', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'));
    const err = await ApiService.getPlans().catch((e) => e);
    expect(err.status).toBe(0);
    expect(err.detail).toMatch(/unreachable/i);
  });
});

describe('savePlanSnapshot', () => {
  it('refuses demo ids so a retry can never create a duplicate', async () => {
    await expect(ApiService.savePlanSnapshot(SAMPLE_PLAN)).rejects.toThrow(/UUID/);
  });

  it('PUTs the full plan to the idempotent snapshot endpoint with USD salaries', async () => {
    const id = '3f2b8c1e-4d5a-4b6c-9d7e-8f9a0b1c2d3e';
    const spy = mockFetch(201, {
      created: true,
      plan: { id, company_id: '11111111-1111-4111-8111-111111111111', title: 'x', workforce: [] },
    });
    const plan = { ...SAMPLE_PLAN, id };
    const res = await ApiService.savePlanSnapshot(plan);
    expect(res.created).toBe(true);
    const [url, init] = spy.mock.calls[0];
    expect(String(url)).toMatch(new RegExp(`/api/v1/plans/${id}/snapshot$`));
    expect(init?.method).toBe('PUT');
    const body = JSON.parse(String(init?.body));
    expect(body.profile_data.objectives).toEqual(plan.objectives);
    expect(body.profile_data.selectedCountries).toEqual(plan.selectedCountries);
    expect(body.workforce.every((w: { currency: string; id: string | null }) => w.currency === 'USD' && w.id === null)).toBe(true);
    expect(body).not.toHaveProperty('user_id');
  });

  it('sends the company details and role details the expansion form collects', async () => {
    const id = '3f2b8c1e-4d5a-4b6c-9d7e-8f9a0b1c2d3e';
    const spy = mockFetch(200, { created: false, plan: { id, title: 'x', workforce: [] } });
    const plan = {
      ...SAMPLE_PLAN,
      id,
      profile: { ...SAMPLE_PLAN.profile, website: 'acme.com', currentEmployees: 24, annualRevenueUSD: 450000 },
      workforce: [{ ...SAMPLE_PLAN.workforce[0], languageRequirement: 'German B2', qualification: 'CFA' }],
    };
    await ApiService.savePlanSnapshot(plan);
    const body = JSON.parse(String(spy.mock.calls[0][1]?.body));
    expect(body.company).toMatchObject({
      website: 'https://acme.com',
      employee_count: 24,
      annual_revenue_usd: 450000,
      business_model: plan.profile.businessModel,
    });
    expect(body.workforce[0].details).toMatchObject({ languageRequirement: 'German B2', qualification: 'CFA' });
  });

  it('sends no target country while the form has not reached that step', async () => {
    const id = '3f2b8c1e-4d5a-4b6c-9d7e-8f9a0b1c2d3e';
    const spy = mockFetch(200, { created: true, plan: { id, title: 'x', target_country_code: null, workforce: [] } });
    const { plan } = await ApiService.savePlanSnapshot({ ...SAMPLE_PLAN, id, targetCountryCode: '' });
    expect(JSON.parse(String(spy.mock.calls[0][1]?.body)).target_country_code).toBeNull();
    expect(plan.targetCountryCode).toBe('');
  });

  it('leaves an unusable website unset instead of failing the save', async () => {
    const id = '3f2b8c1e-4d5a-4b6c-9d7e-8f9a0b1c2d3e';
    const spy = mockFetch(200, { created: false, plan: { id, title: 'x', workforce: [] } });
    await ApiService.savePlanSnapshot({ ...SAMPLE_PLAN, id, profile: { ...SAMPLE_PLAN.profile, website: 'n/a' } });
    expect(JSON.parse(String(spy.mock.calls[0][1]?.body)).company.website).toBeNull();
  });
});

describe('workforce details round trip', () => {
  it('reads language and qualification back from the stored role details', () => {
    const plan = mapBackendPlanToExpansionPlan({
      id: 'p',
      title: 't',
      workforce: [{ id: 'w', plan_id: 'p', role_category: 'Sales', headcount: 2, details: { languageRequirement: 'Arabic', qualification: 'MBA' } }],
    } as never);
    expect(plan.workforce[0]).toMatchObject({ role: 'Sales', count: 2, languageRequirement: 'Arabic', qualification: 'MBA' });
  });
});
