/**
 * The expansion form: five input steps that collect the plan's data. Analysis
 * is not part of the form; it is generated from the saved inputs and lives in
 * the main navigation.
 *
 * The form's position and submission time are saved in the plan's
 * workflow_state, so a partly completed form resumes where it stopped.
 */
import type { ExpansionPlan, ExpansionObjective, FactorWeights, RoleRequirement, StartupProfile } from '../types';
import { FactorService } from '../services/factorService';

export const FORM_STEPS = [
  { id: 'company', label: 'Company profile' },
  { id: 'documents', label: 'Business documents', optional: true },
  { id: 'markets', label: 'Target markets' },
  { id: 'workforce', label: 'Workforce & operations' },
  { id: 'budget', label: 'Budget & priorities' },
] as const;

export type FormStepId = (typeof FORM_STEPS)[number]['id'];
export const FORM_STEP_COUNT = FORM_STEPS.length;

/** The data the form edits, held locally until a step is committed. */
export interface FormDraft {
  profile: StartupProfile;
  objectives: ExpansionObjective[];
  workforce: RoleRequirement[];
  factorWeights: FactorWeights;
  selectedCountries: string[];
  targetCountryCode: string;
}

export function draftFromPlan(plan: ExpansionPlan): FormDraft {
  return {
    profile: plan.profile,
    objectives: plan.objectives,
    workforce: plan.workforce,
    factorWeights: plan.factorWeights,
    selectedCountries: plan.selectedCountries,
    targetCountryCode: plan.targetCountryCode,
  };
}

/** Adds a scheme to a bare domain; returns null when it is not a usable web address. */
export function normaliseWebsite(raw: string | undefined): string | null {
  const v = (raw ?? '').trim();
  if (!v) return null;
  const withScheme = /^https?:\/\//i.test(v) ? v : `https://${v}`;
  try {
    const url = new URL(withScheme);
    return url.hostname.includes('.') ? withScheme : null;
  } catch {
    return null;
  }
}

/** First problem with a step's required inputs, or null when it can be submitted. */
export function validateStep(id: FormStepId, d: FormDraft): string | null {
  const p = d.profile;
  switch (id) {
    case 'company':
      if (!p.name?.trim()) return 'Enter the company name.';
      if (p.website?.trim() && !normaliseWebsite(p.website)) return 'Enter a valid website, e.g. example.com.';
      if (!p.industry) return 'Choose an industry.';
      if (!p.businessModel) return 'Choose a business model.';
      if (!p.currentCountry?.trim() || p.currentCountry.trim().length < 2) return 'Enter the headquarters country.';
      if (!p.companySize) return 'Choose the company size.';
      if (p.currentEmployees != null && p.currentEmployees < 0) return 'Current employees cannot be negative.';
      if (p.annualRevenueUSD != null && p.annualRevenueUSD < 0) return 'Annual revenue cannot be negative.';
      return null;
    case 'documents':
      return null;
    case 'markets':
      if (d.selectedCountries.length === 0) return 'Select at least one country.';
      if (!d.selectedCountries.includes(d.targetCountryCode)) return 'Choose the primary market from the selected countries.';
      if (d.objectives.length === 0) return 'Select at least one expansion objective.';
      return null;
    case 'workforce':
      if (!d.workforce.some((r) => r.count > 0)) return 'Add at least one role with a headcount.';
      return null;
    case 'budget':
      if (!(p.expansionBudgetHomeCurrency > 0)) return 'Enter an initial investment budget greater than zero.';
      if ((p.monthlyOperatingBudgetHomeCurrency ?? 0) < 0) return 'The monthly operating budget cannot be negative.';
      if (!FactorService.validateWeights(d.factorWeights).isValid) return 'Priorities must total exactly 100%.';
      return null;
  }
}

/** First step (1-based) whose inputs are incomplete, or null when all are complete. */
export function firstInvalidStep(d: FormDraft): number | null {
  const i = FORM_STEPS.findIndex((s) => validateStep(s.id, d) !== null);
  return i < 0 ? null : i + 1;
}

export interface OnboardingStatus {
  /** 1-based step to open when resuming. */
  step: number;
  completed: boolean;
  /** Steps the user has passed with Continue (all five once submitted). */
  completedSteps: number;
}

/**
 * Where the plan stands in the form. Plans saved before the form recorded its
 * position were created by the earlier wizard's final step, so a saved plan
 * whose inputs are all complete counts as submitted.
 */
export function onboardingStatus(plan: ExpansionPlan, isSaved: boolean): OnboardingStatus {
  const ob = plan.workflowState?.onboarding;
  if (ob?.completedAt) return { step: 1, completed: true, completedSteps: FORM_STEP_COUNT };
  if (ob?.step) {
    const step = Math.min(Math.max(Math.round(ob.step), 1), FORM_STEP_COUNT);
    return { step, completed: false, completedSteps: step - 1 };
  }
  if (isSaved && firstInvalidStep(draftFromPlan(plan)) === null) {
    return { step: 1, completed: true, completedSteps: FORM_STEP_COUNT };
  }
  return { step: 1, completed: false, completedSteps: 0 };
}
