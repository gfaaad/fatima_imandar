/**
 * ARGUS AI Business Expansion Advisor - API Client Service
 * Encapsulates all HTTP communications with the FastAPI backend and Supabase.
 */

import { normaliseWebsite } from '../workflow/onboarding';
import type {
  CompanyRecord,
  ExpansionPlan,
  NotificationItem,
  RoleRequirement,
} from '../types';
import { DEFAULT_EXPANSION_PLAN } from '../data/mockPlans';
import { getAccessToken, getActiveWorkspaceId } from '../auth/supabaseClient';
import { API_BASE_URL, HEALTH_PATH, READINESS_PATH, apiUrl } from '../config/api';

export interface MeResponse {
  user_id: string;
  email: string | null;
  auth_mode: 'supabase' | 'development';
  active_workspace_id: string | null;
  workspaces: { workspace_id: string; name: string; role: 'owner' | 'admin' | 'analyst' | 'viewer' }[];
}

interface BackendNotification {
  id: string;
  title: string;
  message: string;
  category: string;
  severity: 'info' | 'warning' | 'critical';
  link: string | null;
  created_at: string;
  read_at: string | null;
}

export class ApiError extends Error {
  public status: number;
  public detail: string;
  /** Machine-readable code from the backend error body (e.g. 'migration_pending', 'forbidden'). */
  public code?: string;
  public requestId?: string;

  constructor(status: number, detail: string, code?: string, requestId?: string) {
    super(detail);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
    this.code = code;
    this.requestId = requestId;
  }
}

/** Fired for errors that the whole UI should react to (auth expiry, pending migration,
 * backend unreachable, database unavailable). */
export const API_ERROR_EVENT = 'argus:api-error';

/** Error codes the status banner reacts to. */
export const BACKEND_UNREACHABLE = 'backend_unreachable';
export const DATABASE_UNAVAILABLE = 'database_unavailable';
const APP_WIDE_CODES = new Set(['migration_pending', DATABASE_UNAVAILABLE]);

/** Fired after an action that saves a plan artifact (risk run, simulation,
 * report, document upload/review) so the workflow progress can refresh. */
export const PLAN_ARTIFACTS_EVENT = 'argus:plan-artifacts-changed';
function artifactsChanged(): void {
  window.dispatchEvent(new Event(PLAN_ARTIFACTS_EVENT));
}

export interface PlanProgress {
  plan_id: string;
  workforce_roles: number;
  documents_uploaded: number;
  documents_reviewed: number;
  risk_assessments: number;
  simulation_runs: number;
  reports: number;
  last_activity_at: string | null;
}

function broadcast(error: ApiError): void {
  window.dispatchEvent(new CustomEvent(API_ERROR_EVENT, { detail: error }));
}

function describeValidation(detail: unknown): string {
  if (!Array.isArray(detail)) return JSON.stringify(detail);
  return detail
    .map((d: { loc?: unknown[]; msg?: string }) => {
      const field = Array.isArray(d.loc) ? d.loc.filter((x) => x !== 'body').join('.') : '';
      return field ? `${field}: ${d.msg ?? 'invalid'}` : d.msg ?? 'invalid value';
    })
    .join('; ');
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const url = apiUrl(path);
  const headers = new Headers(options.headers || {});

  if (!headers.has('Content-Type') && options.body && typeof options.body === 'string') {
    headers.set('Content-Type', 'application/json');
  }
  const token = await getAccessToken();
  if (token) headers.set('Authorization', `Bearer ${token}`);
  const workspaceId = getActiveWorkspaceId();
  if (token && workspaceId) headers.set('X-Workspace-ID', workspaceId);

  let response: Response;
  try {
    response = await fetch(url, {
      ...options,
      headers,
    });
  } catch (err: unknown) {
    if (err instanceof ApiError) {
      throw err;
    }
    // fetch() only rejects when no HTTP response arrived at all: the server is
    // down, the URL is wrong, or the browser blocked the request (CORS). An
    // HTTP error status (4xx/5xx), including a database outage, never lands here.
    if ((err as { name?: string })?.name === 'AbortError') throw err;
    const msg = err instanceof Error ? err.message : String(err);
    const error = new ApiError(
      0,
      `Backend server unreachable (${API_BASE_URL}). Start it with dev.cmd, or check VITE_API_BASE_URL. (${msg})`,
      BACKEND_UNREACHABLE,
    );
    broadcast(error);
    throw error;
  }

  if (!response.ok) {
    let errorDetail = response.statusText || `HTTP ${response.status}`;
    let code: string | undefined;
    let requestId: string | undefined = response.headers.get('X-Request-ID') ?? undefined;
    try {
      const errJson = await response.json();
      if (errJson?.detail !== undefined) {
        errorDetail = typeof errJson.detail === 'string' ? errJson.detail : describeValidation(errJson.detail);
      }
      code = errJson?.code;
      requestId = errJson?.request_id ?? requestId;
    } catch {
      // Body not JSON
    }
    const error = new ApiError(response.status, errorDetail, code, requestId);
    if (response.status === 401 || (code && APP_WIDE_CODES.has(code))) broadcast(error);
    throw error;
  }

  // Handle 204 No Content
  if (response.status === 204) {
    return null as T;
  }

  return (await response.json()) as T;
}

// -----------------------------------------------------------------------------
// Data Normalization Helpers
// -----------------------------------------------------------------------------

interface BackendCompany {
  id: string;
  name: string;
  headquarters_country: string;
  current_country?: string;
  industry: string;
  business_scale?: string;
  company_size?: string;
  expansion_objective?: string;
  created_at: string;
  updated_at: string;
}

interface BackendWorkforce {
  id: string;
  plan_id: string;
  role_category: string;
  role?: string;
  headcount: number;
  count?: number;
  experience_level?: string;
  experience?: string;
  hiring_preference?: string;
  preference?: string;
  work_mode?: string;
  expected_monthly_salary?: number;
  salary_expectation_monthly_usd?: number;
  currency?: string;
  /** Free-form role details stored with the role (language, qualification…). */
  details?: Record<string, unknown> | null;
  created_at?: string;
}

interface BackendPlan {
  id: string;
  company_id: string;
  current_step?: number | null;
  workflow_state?: Record<string, unknown> | null;
  status?: string;
  title: string;
  name?: string;
  target_country_code?: string;
  budget?: number;
  currency?: string;
  timeline?: string;
  factor_weights?: Record<string, number>;
  factorWeights?: Record<string, number>;
  profile_data?: Record<string, unknown>;
  profile?: Record<string, unknown>;
  cost_overrides?: Record<string, number>;
  costOverrides?: Record<string, number>;
  completed_checklist?: string[];
  completedChecklistIds?: string[];
  created_at: string;
  updated_at: string;
  workforce?: BackendWorkforce[];
  company?: BackendCompany;
}

export function mapBackendWorkforceToRoleRequirement(wf: BackendWorkforce): RoleRequirement {
  return {
    id: wf.id,
    role: (wf.role || wf.role_category || 'Software / IT') as RoleRequirement['role'],
    count: wf.count || wf.headcount || 1,
    experience: (wf.experience || wf.experience_level || 'Mid') as RoleRequirement['experience'],
    preference: (wf.preference || wf.hiring_preference || 'Local employee') as RoleRequirement['preference'],
    workMode: (wf.work_mode || 'On-site') as RoleRequirement['workMode'],
    salaryExpectationMonthlyUSD: Number(wf.salary_expectation_monthly_usd ?? wf.expected_monthly_salary ?? 0),
    languages: Array.isArray(wf.details?.languages) ? (wf.details!.languages as string[]) : ['English'],
    languageRequirement: typeof wf.details?.languageRequirement === 'string' ? wf.details.languageRequirement : undefined,
    qualification: typeof wf.details?.qualification === 'string' ? wf.details.qualification : undefined,
  };
}

export function mapBackendPlanToExpansionPlan(raw: BackendPlan): ExpansionPlan {
  const profileData = (raw.profile_data || raw.profile || {}) as Record<string, unknown>;

  const workforce: RoleRequirement[] = Array.isArray(raw.workforce)
    ? raw.workforce.map(mapBackendWorkforceToRoleRequirement)
    : [];

  return {
    id: raw.id,
    name: raw.name || raw.title || 'Expansion Plan',
    companyId: raw.company_id,
    createdAt: (raw.created_at || new Date().toISOString()).split('T')[0],
    updatedAt: (raw.updated_at || new Date().toISOString()).split('T')[0],
    targetCountryCode: raw.target_country_code || (profileData.targetCountryCode as string) || 'SG',
    selectedCountries: (profileData.selectedCountries as string[]) || ['SG', 'AE', 'DE'],
    completedChecklistIds: raw.completed_checklist || raw.completedChecklistIds || [],
    costOverrides: raw.cost_overrides || raw.costOverrides || {},
    factorWeights: {
      ...DEFAULT_EXPANSION_PLAN.factorWeights,
      ...(raw.factor_weights || raw.factorWeights || {}),
    },
    priorities: {
      ...DEFAULT_EXPANSION_PLAN.priorities,
      ...((profileData.priorities as typeof DEFAULT_EXPANSION_PLAN.priorities) || {}),
    },
    objectives: Array.isArray(profileData.objectives)
      ? (profileData.objectives as ExpansionPlan['objectives'])
      : ['Enter a new market'],
    profile: {
      ...DEFAULT_EXPANSION_PLAN.profile,
      ...profileData,
      name: (profileData.name as string) || raw.title || DEFAULT_EXPANSION_PLAN.profile.name,
      currentCountry: (profileData.currentCountry as string) || (raw.company?.headquarters_country as string) || 'India',
      industry: (profileData.industry as ExpansionPlan['profile']['industry']) || 'Software / SaaS',
      expansionBudgetHomeCurrency: Number(raw.budget ?? profileData.expansionBudgetHomeCurrency ?? 0),
      homeCurrency: (raw.currency as ExpansionPlan['profile']['homeCurrency']) || 'INR',
      timeline: (raw.timeline as string) || (profileData.timeline as string) || '3-6 months',
    },
    // A saved plan with no roles has no roles — never substitute demo data.
    workforce,
    currentStep: typeof raw.current_step === 'number' ? raw.current_step : undefined,
    workflowState: (raw.workflow_state as ExpansionPlan['workflowState']) || {},
  };
}

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

/** True when the id is a server-side UUID (as opposed to a demo/local id such as 'plan-default-saas-sg'). */
export function isPersistedId(id: string | undefined | null): id is string {
  return !!id && UUID_RE.test(id);
}

export function newPlanId(): string {
  return crypto.randomUUID();
}

function toSnapshotPayload(plan: ExpansionPlan) {
  const { profile } = plan;
  return {
    company: {
      id: isPersistedId(plan.companyId) ? plan.companyId : null,
      name: profile.name || plan.name,
      headquarters_country: profile.currentCountry || 'India',
      industry: profile.industry,
      business_scale: profile.companySize || null,
      expansion_objective: plan.objectives?.[0] || null,
      business_model: profile.businessModel || null,
      annual_revenue_usd: Number.isFinite(profile.annualRevenueUSD) && profile.annualRevenueUSD >= 0 ? profile.annualRevenueUSD : null,
      employee_count:
        Number.isInteger(profile.currentEmployees) && profile.currentEmployees >= 0 ? profile.currentEmployees : null,
      // The API accepts only http(s) URLs; anything else is left unset rather than rejected.
      website: normaliseWebsite(profile.website),
    },
    title: plan.name,
    target_country_code: (plan.targetCountryCode || 'SG').toUpperCase(),
    budget: profile.expansionBudgetHomeCurrency ?? null,
    currency: profile.homeCurrency || 'INR',
    timeline: profile.timeline || null,
    factor_weights: plan.factorWeights,
    // profile_data always carries the complete set, so no field can be dropped by a partial update.
    profile_data: {
      ...profile,
      objectives: plan.objectives,
      selectedCountries: plan.selectedCountries,
      priorities: plan.priorities,
    },
    cost_overrides: plan.costOverrides || {},
    completed_checklist: plan.completedChecklistIds || [],
    current_step: plan.currentStep ?? null,
    workflow_state: plan.workflowState ?? null,
    workforce: (plan.workforce || []).map((w) => ({
      id: isPersistedId(w.id) ? w.id : null,
      role_category: w.role,
      headcount: Math.max(1, w.count),
      experience_level: w.experience,
      hiring_preference: w.preference,
      work_mode: w.workMode || 'On-site',
      expected_monthly_salary: w.salaryExpectationMonthlyUSD || 0,
      currency: 'USD', // the UI captures salaries in USD
      details: {
        ...(w.languageRequirement ? { languageRequirement: w.languageRequirement } : {}),
        ...(w.qualification ? { qualification: w.qualification } : {}),
        ...(w.languages?.length ? { languages: w.languages } : {}),
      },
    })),
  };
}

// -----------------------------------------------------------------------------
// Exported API Client Methods
// -----------------------------------------------------------------------------

export const ApiService = {
  // Health
  async getHealth(): Promise<{ status: string; service: string; version: string }> {
    return request(HEALTH_PATH);
  },

  async getDatabaseHealth(): Promise<{ status: string; database: string; detail?: string }> {
    return request(READINESS_PATH);
  },

  // Companies
  async getCompanies(): Promise<CompanyRecord[]> {
    const list = await request<BackendCompany[]>('/api/v1/companies');
    return list.map((c) => ({
      id: c.id,
      name: c.name,
      headquarters_country: c.headquarters_country,
      current_country: c.headquarters_country,
      industry: c.industry,
      business_scale: c.business_scale,
      company_size: c.business_scale,
      expansion_objective: c.expansion_objective,
      created_at: c.created_at,
      updated_at: c.updated_at,
    }));
  },

  async getCompany(companyId: string): Promise<CompanyRecord> {
    const c = await request<BackendCompany>(`/api/v1/companies/${companyId}`);
    return {
      id: c.id,
      name: c.name,
      headquarters_country: c.headquarters_country,
      current_country: c.headquarters_country,
      industry: c.industry,
      business_scale: c.business_scale,
      company_size: c.business_scale,
      expansion_objective: c.expansion_objective,
      created_at: c.created_at,
      updated_at: c.updated_at,
    };
  },

  async createCompany(data: {
    name: string;
    current_country: string;
    industry: string;
    company_size?: string;
    expansion_objective?: string;
  }): Promise<CompanyRecord> {
    const c = await request<BackendCompany>('/api/v1/companies', {
      method: 'POST',
      body: JSON.stringify({
        name: data.name,
        current_country: data.current_country,
        headquarters_country: data.current_country,
        industry: data.industry,
        business_scale: data.company_size || '11-50 employees',
        expansion_objective: data.expansion_objective,
      }),
    });
    return {
      id: c.id,
      name: c.name,
      headquarters_country: c.headquarters_country,
      current_country: c.headquarters_country,
      industry: c.industry,
      business_scale: c.business_scale,
      company_size: c.business_scale,
      expansion_objective: c.expansion_objective,
      created_at: c.created_at,
      updated_at: c.updated_at,
    };
  },

  // Plans
  /** Counts of saved work for a plan; the workflow derives step completion from it. */
  async getPlanProgress(planId: string): Promise<PlanProgress> {
    return request<PlanProgress>(`/api/v1/plans/${planId}/progress`);
  },

  async getPlans(companyId?: string): Promise<ExpansionPlan[]> {
    const endpoint = companyId ? `/api/v1/plans?company_id=${companyId}` : '/api/v1/plans';
    const list = await request<BackendPlan[]>(endpoint);
    return list.map(mapBackendPlanToExpansionPlan);
  },

  async getPlan(planId: string): Promise<ExpansionPlan> {
    const raw = await request<BackendPlan>(`/api/v1/plans/${planId}`);
    return mapBackendPlanToExpansionPlan(raw);
  },

  /**
   * Create-or-replace the whole plan (company, plan, workforce) in one transaction.
   * The plan must already carry a UUID (see newPlanId) so that retries are idempotent.
   */
  async savePlanSnapshot(plan: ExpansionPlan): Promise<{ created: boolean; plan: ExpansionPlan }> {
    if (!isPersistedId(plan.id)) {
      throw new Error('savePlanSnapshot requires a UUID plan id; assign one with newPlanId() first.');
    }
    const res = await request<{ created: boolean; plan: BackendPlan }>(`/api/v1/plans/${plan.id}/snapshot`, {
      method: 'PUT',
      body: JSON.stringify(toSnapshotPayload(plan)),
    });
    return { created: res.created, plan: mapBackendPlanToExpansionPlan(res.plan) };
  },

  async getMe(): Promise<MeResponse> {
    return request<MeResponse>('/api/v1/me');
  },

  async getNotifications(): Promise<NotificationItem[]> {
    const list = await request<BackendNotification[]>('/api/v1/notifications?limit=50');
    return list.map((n) => ({
      id: n.id,
      title: n.title,
      message: n.message,
      date: n.created_at,
      read: n.read_at !== null,
      type: n.severity === 'warning' || n.severity === 'critical' ? 'warning' : n.category === 'regulatory_change' ? 'update' : 'info',
      link: n.link ?? undefined,
    }));
  },

  async markNotificationRead(id: string): Promise<void> {
    await request<void>(`/api/v1/notifications/${id}/read`, { method: 'POST' });
  },

  /** @deprecated Non-atomic (company, plan and each role are separate requests). Use savePlanSnapshot. */
  async createPlan(plan: ExpansionPlan, companyId?: string): Promise<ExpansionPlan> {
    let targetCompanyId = companyId || plan.companyId;

    // If companyId is not provided, register the company first
    if (!targetCompanyId) {
      const company = await this.createCompany({
        name: plan.profile.name || plan.name,
        current_country: plan.profile.currentCountry || 'India',
        industry: plan.profile.industry || 'Software / SaaS',
        company_size: plan.profile.companySize || '11-50 employees',
        expansion_objective: plan.objectives?.[0] || 'Enter a new market',
      });
      targetCompanyId = company.id;
    }

    const payload = {
      company_id: targetCompanyId,
      title: plan.name,
      target_country_code: plan.targetCountryCode || 'SG',
      budget: plan.profile.expansionBudgetHomeCurrency,
      currency: plan.profile.homeCurrency || 'INR',
      timeline: plan.profile.timeline || '3-6 months',
      factor_weights: plan.factorWeights,
      profile_data: {
        ...plan.profile,
        objectives: plan.objectives,
        selectedCountries: plan.selectedCountries,
        priorities: plan.priorities,
      },
      cost_overrides: plan.costOverrides || {},
      completed_checklist: plan.completedChecklistIds || [],
    };

    const createdPlan = await request<BackendPlan>('/api/v1/plans', {
      method: 'POST',
      body: JSON.stringify(payload),
    });

    // Persist workforce requirements under this plan
    const createdWorkforce: RoleRequirement[] = [];
    if (Array.isArray(plan.workforce) && plan.workforce.length > 0) {
      for (const w of plan.workforce) {
        try {
          const added = await this.addWorkforceItem(createdPlan.id, w);
          createdWorkforce.push(added);
        } catch (err) {
          console.warn('Could not persist workforce role:', w.role, err);
        }
      }
    }

    const result = mapBackendPlanToExpansionPlan(createdPlan);
    if (createdWorkforce.length > 0) {
      result.workforce = createdWorkforce;
    }
    result.companyId = targetCompanyId;
    return result;
  },

  async updatePlan(planId: string, updates: Partial<ExpansionPlan>): Promise<ExpansionPlan> {
    const payload: Record<string, unknown> = {};

    if (updates.name) payload.title = updates.name;
    if (updates.targetCountryCode) payload.target_country_code = updates.targetCountryCode;
    if (updates.factorWeights) payload.factor_weights = updates.factorWeights;
    if (updates.costOverrides) payload.cost_overrides = updates.costOverrides;
    if (updates.completedChecklistIds) payload.completed_checklist = updates.completedChecklistIds;

    if (updates.profile) {
      payload.budget = updates.profile.expansionBudgetHomeCurrency;
      payload.currency = updates.profile.homeCurrency;
      payload.timeline = updates.profile.timeline;
      payload.profile_data = {
        ...updates.profile,
        objectives: updates.objectives,
        selectedCountries: updates.selectedCountries,
        priorities: updates.priorities,
      };
    }

    const updated = await request<BackendPlan>(`/api/v1/plans/${planId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });

    return mapBackendPlanToExpansionPlan(updated);
  },

  async deletePlan(planId: string): Promise<void> {
    await request<void>(`/api/v1/plans/${planId}`, {
      method: 'DELETE',
    });
  },

  // Workforce Requirements
  async getPlanWorkforce(planId: string): Promise<RoleRequirement[]> {
    const list = await request<BackendWorkforce[]>(`/api/v1/plans/${planId}/workforce`);
    return list.map(mapBackendWorkforceToRoleRequirement);
  },

  async addWorkforceItem(planId: string, item: RoleRequirement): Promise<RoleRequirement> {
    const payload = {
      role_category: item.role,
      headcount: item.count,
      experience_level: item.experience,
      hiring_preference: item.preference,
      work_mode: item.workMode || 'On-site',
      expected_monthly_salary: item.salaryExpectationMonthlyUSD || 0,
      currency: 'INR',
    };

    const added = await request<BackendWorkforce>(`/api/v1/plans/${planId}/workforce`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });

    return mapBackendWorkforceToRoleRequirement(added);
  },

  async updateWorkforceItem(
    workforceId: string,
    updates: Partial<RoleRequirement>
  ): Promise<RoleRequirement> {
    const payload: Record<string, unknown> = {};
    if (updates.role) payload.role_category = updates.role;
    if (updates.count !== undefined) payload.headcount = updates.count;
    if (updates.experience) payload.experience_level = updates.experience;
    if (updates.preference) payload.hiring_preference = updates.preference;
    if (updates.workMode) payload.work_mode = updates.workMode;
    if (updates.salaryExpectationMonthlyUSD !== undefined) {
      payload.expected_monthly_salary = updates.salaryExpectationMonthlyUSD;
    }

    const updated = await request<BackendWorkforce>(`/api/v1/workforce/${workforceId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });

    return mapBackendWorkforceToRoleRequirement(updated);
  },

  async deleteWorkforceItem(workforceId: string): Promise<void> {
    await request<void>(`/api/v1/workforce/${workforceId}`, {
      method: 'DELETE',
    });
  },

  // ---------------------------------------------------------------------------
  // Real-World Competitor Intelligence (Google Places & OpenStreetMap Overpass)
  // ---------------------------------------------------------------------------
  async searchCompetitors(params: {
    country: string;
    city?: string;
    industry?: string;
    provider?: 'osm' | 'google';
    radius?: number;
    lat?: number;
    lng?: number;
    limit?: number;
  }): Promise<CompetitorSearchResponse> {
    const q = new URLSearchParams();
    q.set('country', params.country);
    if (params.city) q.set('city', params.city);
    if (params.industry) q.set('industry', params.industry);
    if (params.provider) q.set('provider', params.provider);
    if (params.radius) q.set('radius', String(params.radius));
    if (params.lat !== undefined) q.set('lat', String(params.lat));
    if (params.lng !== undefined) q.set('lng', String(params.lng));
    if (params.limit) q.set('limit', String(params.limit));

    return request<CompetitorSearchResponse>(`/api/v1/competitors/search?${q.toString()}`);
  },

  // ---------------------------------------------------------------------------
  // Macroeconomic Indicators (World Bank API)
  // ---------------------------------------------------------------------------
  async getCountryEconomicIndicators(countryCode: string): Promise<CountryEconomicProfile> {
    return request<CountryEconomicProfile>(`/api/v1/economic/indicators?country=${encodeURIComponent(countryCode)}`);
  },

  async getEconomicComparison(countryCodes: string[] = ['SG', 'AE', 'DE']): Promise<EconomicComparisonResponse> {
    const joined = countryCodes.join(',');
    return request<EconomicComparisonResponse>(`/api/v1/economic/compare?countries=${encodeURIComponent(joined)}`);
  },

  // ---------------------------------------------------------------------------
  // Foreign Exchange Reference Rates (Frankfurter / European Central Bank)
  // ---------------------------------------------------------------------------
  async getLatestFxRates(base: string = 'INR'): Promise<FxRateResponse> {
    return request<FxRateResponse>(`/api/v1/fx/latest?base=${encodeURIComponent(base)}`);
  },

  async convertCurrency(params: {
    amount: number;
    from: string;
    to: string;
  }): Promise<FxConvertResponse> {
    return request<FxConvertResponse>('/api/v1/fx/convert', {
      method: 'POST',
      body: JSON.stringify({
        amount: params.amount,
        from_currency: params.from,
        to_currency: params.to,
      }),
    });
  },

  // ---------------------------------------------------------------------------
  // Machine Learning Expansion Readiness Scoring
  // ---------------------------------------------------------------------------
  async predictMlReadiness(payload: {
    country: string;
    industry?: string;
    business_model?: string;
    team_size?: number;
    annual_revenue?: number;
    budget?: number;
    timeline_months?: number;
    strategic_goals?: string;
    weights?: Record<string, number>;
  }): Promise<MlPredictionResponse> {
    return request<MlPredictionResponse>('/api/v1/ml/readiness-prediction', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  async getMlModelInfo(): Promise<MlModelInfoResponse> {
    return request<MlModelInfoResponse>('/api/v1/ml/model-info');
  },

  async getDatasetAudit(): Promise<DatasetAuditResponse> {
    return request<DatasetAuditResponse>('/api/v1/ml/dataset-audit');
  },

  // ---------------------------------------------------------------------------
  // Regulatory RAG Knowledge Assistant
  // ---------------------------------------------------------------------------
  async getRegulatoryCoverage(): Promise<RegulatoryCoverageItem[]> {
    return request<RegulatoryCoverageItem[]>('/api/v1/regulatory/coverage');
  },

  async getRegulatorySources(): Promise<RegulatorySourceItem[]> {
    return request<RegulatorySourceItem[]>('/api/v1/regulatory/sources');
  },

  async getRegulatoryChanges(): Promise<RegulatoryChangeItem[]> {
    return request<RegulatoryChangeItem[]>('/api/v1/regulatory/changes');
  },

  async checkRegulatorySources(countryCode?: string): Promise<{ checked: number; results: { source: string; status: string }[] }> {
    const qs = countryCode ? `?only_due=false&country_code=${encodeURIComponent(countryCode)}` : '?only_due=false';
    return request(`/api/v1/regulatory/sources/check${qs}`, { method: 'POST' });
  },

  // ---------------------------------------------------------------------------
  // Analytics: risk, Monte Carlo, reports, documents
  // ---------------------------------------------------------------------------
  async assessRisk(planId: string, countryCode: string): Promise<RiskAssessmentResponse> {
    const res = await request<RiskAssessmentResponse>(`/api/v1/plans/${planId}/risk?country=${encodeURIComponent(countryCode)}`, { method: 'POST' });
    artifactsChanged();
    return res;
  },

  async runSimulation(planId: string, body: SimulationRequestBody): Promise<SimulationResponse> {
    const res = await request<SimulationResponse>(`/api/v1/plans/${planId}/simulations`, { method: 'POST', body: JSON.stringify(body) });
    artifactsChanged();
    return res;
  },

  async downloadReport(planId: string, format: 'pdf' | 'csv'): Promise<Blob> {
    const headers = new Headers();
    const token = await getAccessToken();
    if (token) headers.set('Authorization', `Bearer ${token}`);
    const ws = getActiveWorkspaceId();
    if (token && ws) headers.set('X-Workspace-ID', ws);
    const res = await fetch(apiUrl(`/api/v1/plans/${planId}/report?format=${format}`), { headers });
    if (!res.ok) {
      let msg = `HTTP ${res.status}`;
      try { msg = (await res.json()).detail ?? msg; } catch { /* not JSON */ }
      throw new ApiError(res.status, String(msg));
    }
    const blob = await res.blob();
    artifactsChanged();
    return blob;
  },

  async uploadDocument(file: File, planId?: string): Promise<UploadedDocumentResponse> {
    const form = new FormData();
    form.append('file', file);
    if (planId) form.append('plan_id', planId);
    const res = await request<UploadedDocumentResponse>('/api/v1/documents', { method: 'POST', body: form });
    artifactsChanged();
    return res;
  },

  async listDocuments(): Promise<UploadedDocumentResponse[]> {
    return request<UploadedDocumentResponse[]>('/api/v1/documents');
  },

  async reviewDocument(id: string, decision: 'applied' | 'rejected', acceptedFields: Record<string, unknown>): Promise<UploadedDocumentResponse> {
    const res = await request<UploadedDocumentResponse>(`/api/v1/documents/${id}/review`, {
      method: 'POST',
      body: JSON.stringify({ decision, accepted_fields: acceptedFields }),
    });
    artifactsChanged();
    return res;
  },

  async queryRegulatoryAssistant(payload: {
    query: string;
    country_code?: string;
    top_k?: number;
  }): Promise<RegulatoryQueryResponse> {
    return request<RegulatoryQueryResponse>('/api/v1/regulatory/query', {
      method: 'POST',
      body: JSON.stringify({
        query: payload.query,
        country_code: payload.country_code || 'SG',
        top_k: payload.top_k || 4,
      }),
    });
  },
};

export const apiService = ApiService;


// -----------------------------------------------------------------------------
// Type Definitions for Real Data Integrations
// -----------------------------------------------------------------------------

export interface CompetitorItem {
  name: string;
  address: string;
  latitude: number;
  longitude: number;
  category: string;
  website_url?: string | null;
  map_url?: string | null;
  provider: string;
  retrieved_at: string;
  place_id?: string | null;
  distance_km?: number | null;
}

export interface CompetitorSearchResponse {
  search_center?: { lat: number; lng: number };
  results: CompetitorItem[];
  total_found: number;
  search_area: string;
  industry: string;
  provider: string;
  retrieved_at: string;
  cached: boolean;
  notice: string;
}

export interface EconomicIndicatorItem {
  indicator_id: string;
  indicator_name: string;
  value?: number | null;
  formatted_value: string;
  year?: string | null;
  source: string;
  retrieved_at: string;
  unit?: string | null;
  category?: string | null;
  source_url?: string | null;
  data_status?: 'actual' | 'estimate' | 'forecast' | 'unavailable';
  frequency?: string | null;
  history?: { year: string; value: number | null }[];
}

export interface CountryEconomicProfile {
  country_code: string;
  country_name: string;
  indicators: Record<string, EconomicIndicatorItem>;
  retrieved_at: string;
  cached: boolean;
  unavailable_indicators?: string[];
}

export interface EconomicComparisonResponse {
  countries: Record<string, CountryEconomicProfile>;
  indicators_meta: Record<string, string>;
  source: string;
  retrieved_at: string;
  notice: string;
}

export interface FxRateResponse {
  base: string;
  date: string;
  rates: Record<string, number>;
  source: string;
  disclaimer: string;
  retrieved_at: string;
  cached: boolean;
}

export interface FxConvertResponse {
  source_currency: string;
  target_currency: string;
  amount: number;
  converted_amount: number;
  rate: number;
  date: string;
  source: string;
  disclaimer: string;
  retrieved_at: string;
}

// -----------------------------------------------------------------------------
// Type Definitions for ML Readiness Score
// -----------------------------------------------------------------------------

export interface MlPrimaryDriver {
  feature: string;
  value: string;
  impact: string;
  note: string;
}

export interface MlExplanation {
  summary: string;
  primary_drivers: MlPrimaryDriver[];
  pillar_breakdown?: Record<string, number | null>;
  macro_indicators_applied?: Record<string, unknown>;
}

export interface MlPredictionResponse {
  ml_readiness_score: number;
  rule_based_readiness_score: number;
  score_delta: number;
  destination_country: string;
  model_version: string;
  model_name: string;
  prediction_type: string;
  explanation: MlExplanation;
  data_quality_warnings: string[];
  limitations: string[];
}

export interface MlModelInfoResponse {
  model_name: string;
  model_version: string;
  trained_at: string;
  features: string[];
  training_samples: number;
  test_samples: number;
  test_metrics: Record<string, number>;
  surrogate_teacher: string;
  disclaimer: string;
}

export interface DatasetAuditResponse {
  status: string;
  datasets_detected: number;
  country_coverage: Record<string, boolean>;
  files: Array<Record<string, unknown>>;
  recommendations: string[];
}

// -----------------------------------------------------------------------------
// Type Definitions for Regulatory RAG
// -----------------------------------------------------------------------------

export interface RegulatoryChunk {
  source: string;
  section: string;
  chunk_id: number;
  text: string;
  source_url?: string | null;
  document_title?: string | null;
  authority?: string | null;
  retrieved_at?: string | null;
  similarity: number;
  retrieval_method: 'vector' | 'keyword';
  score_type: 'cosine_similarity' | 'keyword_coverage';
}

export type RegulatoryAnswerMode = 'retrieval_augmented' | 'retrieval_only' | 'no_answer' | 'unsupported';

export interface RegulatoryQueryResponse {
  query: string;
  country_code: string;
  answer: string;
  mode: RegulatoryAnswerMode;
  chunks: RegulatoryChunk[];
  citations: number[];
  model?: string | null;
  similarity_threshold?: number | null;
  disclaimer: string;
  supported_countries: string[];
  notice?: string | null;
}

export interface RegulatoryCoverageItem {
  country_code: string;
  country_name: string;
  indexed_chunks: number;
  source_documents: number;
  authorities: string[];
  available: boolean;
}



export interface RegulatorySourceItem {
  id: string;
  country_code: string;
  title: string;
  authority: string;
  url: string;
  category?: string;
  last_checked_at?: string | null;
  last_status?: string | null;
}

export interface RegulatoryChangeItem {
  id: string;
  source_title?: string;
  url?: string;
  authority?: string;
  country_code?: string;
  detected_at: string;
  added_lines: number;
  removed_lines: number;
  diff_excerpt?: string;
  ai_summary?: string | null;
  ai_model?: string | null;
  review_status?: string;
}

export interface RiskEvidence {
  indicator: string;
  value: number | string | null;
  period?: string | null;
  source?: string | null;
  source_url?: string | null;
  status?: string | null;
}

export interface RiskCategory {
  id: string;
  label: string;
  basis: 'measured' | 'rule_based' | 'unavailable';
  score: number | null;
  band: string | null;
  explanation: string;
  evidence: RiskEvidence[];
  mitigation?: string;
}

export interface RiskAssessmentResponse {
  country_code: string;
  method_version: string;
  overall_score: number | null;
  overall_band: string | null;
  measured_categories: number;
  rule_based_categories: number;
  categories: RiskCategory[];
  persisted: boolean;
}

export interface SimulationLine {
  name: string;
  low: number;
  most_likely: number;
  high: number;
  fx_exposed?: boolean;
}

export interface SimulationRequestBody {
  country_code: string;
  currency?: string;
  lines: SimulationLine[];
  iterations?: number;
  seed?: number;
  fx_volatility_pct?: number;
  budget?: number;
}

export interface SimulationResponse {
  seed: number;
  persisted: boolean;
  assumptions: Record<string, unknown> & { fx_volatility_pct: number; fx_volatility_source: string; distribution: string };
  results: {
    iterations: number;
    p10: number;
    p50: number;
    p90: number;
    mean: number;
    std: number;
    min: number;
    max: number;
    histogram: { from: number; to: number; count: number }[];
    probability_within_budget?: number | null;
    sensitivity?: { name: string; share_of_variance: number }[];
  };
}

export interface ProposedField {
  value: unknown;
  quote: string;
  method: 'ai' | 'pattern';
}

export interface UploadedDocumentResponse {
  id: string | null;
  persisted: boolean;
  filename: string;
  content_type: string;
  byte_size: number;
  status: string;
  extraction_method?: string | null;
  page_count?: number | null;
  extraction?: {
    fields: Record<string, ProposedField>;
    unsupported_discarded: string[];
    model?: string | null;
    warning?: string;
    note?: string;
  } | null;
  error?: string | null;
  note?: string;
  created_at?: string;
}
