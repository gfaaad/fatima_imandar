/**
 * ARGUS AI Business Expansion Advisor - API Client Service
 * Encapsulates all HTTP communications with the FastAPI backend and Supabase.
 */

import type {
  CompanyRecord,
  ExpansionPlan,
  RoleRequirement,
} from '../types';
import { DEFAULT_EXPANSION_PLAN } from '../data/mockPlans';

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8001'
).replace(/\/+$/, '');

export class ApiError extends Error {
  public status: number;
  public detail: string;

  constructor(status: number, detail: string) {
    super(`API Error ${status}: ${detail}`);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const url = `${API_BASE_URL}${path.startsWith('/') ? path : `/${path}`}`;
  const headers = new Headers(options.headers || {});

  if (!headers.has('Content-Type') && options.body && typeof options.body === 'string') {
    headers.set('Content-Type', 'application/json');
  }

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
    const msg = err instanceof Error ? err.message : String(err);
    if (msg.includes('Failed to fetch') || msg.includes('NetworkError') || msg.includes('Load failed')) {
      throw new ApiError(
        0,
        `Backend server unreachable (${API_BASE_URL}). Please verify that FastAPI is running on port 8001.`
      );
    }
    throw new ApiError(0, `Network request failed: ${msg}`);
  }

  if (!response.ok) {
    let errorDetail = response.statusText;
    try {
      const errJson = await response.json();
      if (errJson && errJson.detail) {
        errorDetail = typeof errJson.detail === 'string' ? errJson.detail : JSON.stringify(errJson.detail);
      }
    } catch {
      // Body not JSON
    }
    throw new ApiError(response.status, errorDetail);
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
  created_at?: string;
}

interface BackendPlan {
  id: string;
  company_id: string;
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
    languages: ['English'],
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
      expansionBudgetHomeCurrency: Number(raw.budget || profileData.expansionBudgetHomeCurrency || 5000000),
      homeCurrency: (raw.currency as ExpansionPlan['profile']['homeCurrency']) || 'INR',
      timeline: (raw.timeline as string) || (profileData.timeline as string) || '3-6 months',
    },
    workforce: workforce.length > 0 ? workforce : DEFAULT_EXPANSION_PLAN.workforce,
  };
}

// -----------------------------------------------------------------------------
// Exported API Client Methods
// -----------------------------------------------------------------------------

export const ApiService = {
  // Health
  async getHealth(): Promise<{ status: string; service: string; version: string }> {
    return request('/health');
  },

  async getDatabaseHealth(): Promise<{ status: string; database: string; detail?: string }> {
    return request('/health/database');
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
  async getPlans(companyId?: string): Promise<ExpansionPlan[]> {
    const endpoint = companyId ? `/api/v1/plans?company_id=${companyId}` : '/api/v1/plans';
    const list = await request<BackendPlan[]>(endpoint);
    return list.map(mapBackendPlanToExpansionPlan);
  },

  async getPlan(planId: string): Promise<ExpansionPlan> {
    const raw = await request<BackendPlan>(`/api/v1/plans/${planId}`);
    return mapBackendPlanToExpansionPlan(raw);
  },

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
}

export interface CountryEconomicProfile {
  country_code: string;
  country_name: string;
  indicators: Record<string, EconomicIndicatorItem>;
  retrieved_at: string;
  cached: boolean;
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
  similarity: number;
}

export interface RegulatoryQueryResponse {
  query: string;
  country_code: string;
  answer: string;
  mode: string;
  chunks: RegulatoryChunk[];
  disclaimer: string;
  supported_countries: string[];
  notice?: string | null;
}


