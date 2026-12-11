import type { BusinessModelType, ExpansionPlan, FactorWeights, IndustryType, PriorityWeights } from '../types';

/** Default factor weights (sum 100). Users change them in the budget step. */
export const DEFAULT_FACTOR_WEIGHTS: FactorWeights = {
  market: 20,
  cost: 25,
  labour: 25,
  businessEnvironment: 10,
  regulatory: 15,
  risk: 5,
};

export const DEFAULT_PRIORITIES: PriorityWeights = {
  marketFit: 25,
  talentAvailability: 25,
  costEfficiency: 15,
  taxFavorability: 15,
  regulatoryPredictability: 10,
  foreignWorkerEase: 5,
  infrastructure: 5,
};

/**
 * An empty plan for a new expansion. Company, markets, workforce and budget
 * are blank and must be entered in the expansion form; analysis pages stay
 * closed until the form is submitted, so no placeholder company is ever
 * analysed. Empty select values ('') are rejected by the form's validation.
 */
export function createBlankPlan(): ExpansionPlan {
  const today = new Date().toISOString().split('T')[0];
  return {
    // A local id (not a UUID) until the first save; unique so a second new plan resets the form.
    id: `local-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`,
    name: '',
    createdAt: today,
    updatedAt: today,
    targetCountryCode: '',
    selectedCountries: [],
    completedChecklistIds: [],
    profile: {
      name: '',
      currentCountry: '',
      industry: '' as IndustryType,
      businessModel: '' as BusinessModelType,
      companySize: '',
      annualRevenueUSD: 0,
      currentEmployees: 0,
      expansionBudgetHomeCurrency: 0,
      expansionBudgetUSD: 0,
      homeCurrency: 'USD',
      timeline: '3-6 months',
      hasPhysicalProducts: false,
    },
    objectives: [],
    workforce: [],
    factorWeights: { ...DEFAULT_FACTOR_WEIGHTS },
    costOverrides: {},
    priorities: { ...DEFAULT_PRIORITIES },
    workflowState: {},
  };
}
