import { describe, expect, it } from 'vitest';
import { SAMPLE_PLAN } from '../test/fixtures';
import { createBlankPlan } from '../data/planDefaults';
import type { ExpansionPlan } from '../types';
import { draftFromPlan, firstInvalidStep, normaliseWebsite, onboardingStatus, validateStep } from './onboarding';

const plan = (over: Partial<ExpansionPlan> = {}): ExpansionPlan => ({ ...SAMPLE_PLAN, ...over });
const draft = (over: Partial<ExpansionPlan> = {}) => draftFromPlan(plan(over));

describe('normaliseWebsite', () => {
  it('adds a scheme to a bare domain and rejects non-addresses', () => {
    expect(normaliseWebsite('acme.com')).toBe('https://acme.com');
    expect(normaliseWebsite('http://acme.com/about')).toBe('http://acme.com/about');
    expect(normaliseWebsite('  ')).toBeNull();
    expect(normaliseWebsite('not a site')).toBeNull();
    expect(normaliseWebsite('localhost')).toBeNull();
  });
});

describe('validateStep', () => {
  it('accepts the complete demo plan on every step', () => {
    expect(firstInvalidStep(draft())).toBeNull();
  });

  it('requires the company name and a valid website if given', () => {
    const d = draft();
    expect(validateStep('company', { ...d, profile: { ...d.profile, name: ' ' } })).toMatch(/company name/i);
    expect(validateStep('company', { ...d, profile: { ...d.profile, website: 'bad site' } })).toMatch(/website/i);
    expect(validateStep('company', { ...d, profile: { ...d.profile, website: '' } })).toBeNull();
  });

  it('never blocks on the optional documents step', () => {
    expect(validateStep('documents', draft({ workforce: [] }))).toBeNull();
  });

  it('requires a selected country, a primary market among them and an objective', () => {
    expect(validateStep('markets', draft({ selectedCountries: [] }))).toMatch(/at least one country/i);
    expect(validateStep('markets', draft({ selectedCountries: ['AE'], targetCountryCode: 'SG' }))).toMatch(/primary market/i);
    expect(validateStep('markets', draft({ objectives: [] }))).toMatch(/objective/i);
  });

  it('requires a role and a budget with priorities totalling 100%', () => {
    expect(validateStep('workforce', draft({ workforce: [] }))).toMatch(/at least one role/i);
    const d = draft();
    expect(validateStep('budget', { ...d, profile: { ...d.profile, expansionBudgetHomeCurrency: 0 } })).toMatch(/budget/i);
    expect(validateStep('budget', { ...d, factorWeights: { ...d.factorWeights, market: d.factorWeights.market + 5 } })).toMatch(/100%/);
  });

  it('reports the first incomplete step', () => {
    expect(firstInvalidStep(draft({ selectedCountries: [], workforce: [] }))).toBe(3);
  });
});

describe('onboardingStatus', () => {
  it('starts at step 1 for a plan that has not begun the form', () => {
    expect(onboardingStatus(plan(), false)).toEqual({ step: 1, completed: false, completedSteps: 0 });
  });

  it('resumes at the saved step', () => {
    const s = onboardingStatus(plan({ workflowState: { onboarding: { step: 4 } } }), true);
    expect(s).toEqual({ step: 4, completed: false, completedSteps: 3 });
  });

  it('is complete once submitted, and clamps bad positions', () => {
    expect(onboardingStatus(plan({ workflowState: { onboarding: { step: 5, completedAt: '2026-12-11' } } }), true).completed).toBe(true);
    expect(onboardingStatus(plan({ workflowState: { onboarding: { step: 11 } } }), true).step).toBe(5);
  });

  it('treats a saved plan with complete inputs from the earlier wizard as submitted, but not an unsaved demo', () => {
    expect(onboardingStatus(plan(), true).completed).toBe(true);
    expect(onboardingStatus(plan(), false).completed).toBe(false);
    expect(onboardingStatus(plan({ workforce: [] }), true).completed).toBe(false);
  });
});

describe('createBlankPlan', () => {
  it('starts a new plan with no company data, so the form must be completed before any analysis', () => {
    const blank = createBlankPlan();
    expect(blank.profile.name).toBe('');
    expect(blank.workforce).toEqual([]);
    expect(blank.selectedCountries).toEqual([]);
    expect(firstInvalidStep(draftFromPlan(blank))).toBe(1);
    expect(onboardingStatus(blank, false)).toMatchObject({ step: 1, completed: false, completedSteps: 0 });
  });

  it('gives every new plan its own local id', () => {
    expect(createBlankPlan().id).not.toBe(createBlankPlan().id);
  });
});
