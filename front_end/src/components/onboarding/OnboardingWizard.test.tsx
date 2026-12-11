import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { OnboardingWizard } from './OnboardingWizard';
import { DEFAULT_EXPANSION_PLAN } from '../../data/mockPlans';
import type { ExpansionPlan } from '../../types';

const SAVED_ID = '3f2b8c1e-4d5a-4b6c-9d7e-8f9a0b1c2d3e';
let activePlan: ExpansionPlan;
const ctx = {
  updatePlan: vi.fn(),
  savePlanToApi: vi.fn(),
  setActiveView: vi.fn(),
  setSelectedCountryCode: vi.fn(),
};
const assessRisk = vi.fn();

vi.mock('../../context/PlanContext', () => ({
  usePlan: () => ({ ...ctx, activePlan }),
}));
vi.mock('../../services/apiService', async (orig) => {
  const real = await orig<typeof import('../../services/apiService')>();
  return { ...real, ApiService: { ...real.ApiService, assessRisk: (...a: unknown[]) => assessRisk(...a) } };
});

const savedPlan = (p: ExpansionPlan): ExpansionPlan => ({ ...p, id: SAVED_ID });
const lastSaved = (): ExpansionPlan => ctx.savePlanToApi.mock.calls.at(-1)![0];

beforeEach(() => {
  activePlan = { ...DEFAULT_EXPANSION_PLAN, workflowState: {} };
  Object.values(ctx).forEach((f) => f.mockReset());
  ctx.savePlanToApi.mockImplementation(async (p: ExpansionPlan) => savedPlan(p));
  assessRisk.mockReset();
});

const continueBtn = () => screen.getByRole('button', { name: /^continue/i });

describe('Expansion form', () => {
  it('shows one step at a time with a step count and no Previous on step 1', () => {
    render(<OnboardingWizard />);
    expect(screen.getByText('Step 1 of 5')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Company profile' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /previous/i })).toBeNull();
    expect(screen.getByRole('button', { name: /save & exit/i })).toBeInTheDocument();
    expect(screen.getByText('Website').parentElement).toHaveTextContent('(optional)');
  });

  it('validates the step before moving on', async () => {
    render(<OnboardingWizard />);
    const name = screen.getByRole('textbox', { name: /company name/i });
    await userEvent.clear(name);
    await userEvent.click(continueBtn());
    expect(screen.getByRole('alert')).toHaveTextContent(/company name/i);
    expect(ctx.savePlanToApi).not.toHaveBeenCalled();
    expect(screen.getByText('Step 1 of 5')).toBeInTheDocument();
  });

  it('saves on Continue with the next position recorded, then shows the next step', async () => {
    render(<OnboardingWizard />);
    await userEvent.type(screen.getByRole('textbox', { name: /website/i }), 'acme.com');
    await userEvent.click(continueBtn());
    expect(ctx.savePlanToApi).toHaveBeenCalledTimes(1);
    expect(lastSaved().workflowState?.onboarding?.step).toBe(2);
    expect(lastSaved().profile.website).toBe('https://acme.com');
    expect(await screen.findByText('Step 2 of 5 · Optional')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Business documents' })).toBeInTheDocument();
  });

  it('lets the optional documents step be passed without an upload, and Previous keeps the inputs', async () => {
    activePlan = { ...activePlan, id: SAVED_ID, workflowState: { onboarding: { step: 2 } } };
    render(<OnboardingWizard />);
    await userEvent.click(continueBtn());
    expect(await screen.findByRole('heading', { name: 'Target markets' })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: /previous/i }));
    await userEvent.click(screen.getByRole('button', { name: /previous/i }));
    expect(screen.getByRole('textbox', { name: /company name/i })).toHaveValue(DEFAULT_EXPANSION_PLAN.profile.name);
  });

  it('requires a country on the target markets step', async () => {
    activePlan = { ...activePlan, id: SAVED_ID, workflowState: { onboarding: { step: 3 } } };
    render(<OnboardingWizard />);
    for (const box of screen.getAllByRole('checkbox')) {
      if ((box as HTMLInputElement).checked) await userEvent.click(box);
    }
    await userEvent.click(continueBtn());
    expect(screen.getByRole('alert')).toHaveTextContent(/at least one country/i);
  });

  it('does not advance when the save fails', async () => {
    ctx.savePlanToApi.mockResolvedValue(null);
    render(<OnboardingWizard />);
    await userEvent.click(continueBtn());
    expect(screen.getByRole('alert')).toHaveTextContent(/could not be saved/i);
    expect(screen.getByText('Step 1 of 5')).toBeInTheDocument();
  });

  it('Save & exit stores the current position and returns home', async () => {
    activePlan = { ...activePlan, id: SAVED_ID, workflowState: { onboarding: { step: 4 } } };
    render(<OnboardingWizard />);
    await userEvent.click(screen.getByRole('button', { name: /save & exit/i }));
    expect(lastSaved().workflowState?.onboarding?.step).toBe(4);
    expect(ctx.setActiveView).toHaveBeenCalledWith('landing');
  });

  it('submits: saves as complete, generates the risk analysis and points to the analysis', async () => {
    activePlan = { ...activePlan, id: SAVED_ID, workflowState: { onboarding: { step: 5 } } };
    assessRisk.mockResolvedValue({ overall_score: 38, overall_band: 'moderate', categories: [] });
    render(<OnboardingWizard />);
    await userEvent.click(screen.getByRole('button', { name: /^submit$/i }));
    expect(lastSaved().workflowState?.onboarding?.completedAt).toBeTruthy();
    expect(assessRisk).toHaveBeenCalledWith(SAVED_ID, DEFAULT_EXPANSION_PLAN.targetCountryCode);
    const summary = await screen.findByText(/generated for/i);
    expect(summary).toHaveTextContent('38 / 100 (moderate)');
    await userEvent.click(screen.getByRole('button', { name: /open analysis/i }));
    expect(ctx.setActiveView).toHaveBeenCalledWith('overview');
  });

  it('still completes when the analysis cannot be generated, and says so', async () => {
    activePlan = { ...activePlan, id: SAVED_ID, workflowState: { onboarding: { step: 5 } } };
    assessRisk.mockRejectedValue(new Error('Risk service unavailable'));
    render(<OnboardingWizard />);
    await userEvent.click(screen.getByRole('button', { name: /^submit$/i }));
    const row = (await screen.findByText('Risk assessment')).closest('div')!;
    expect(within(row).getByText(/not generated: risk service unavailable/i)).toBeInTheDocument();
  });

  it('sends the user back to the first incomplete step on submit', async () => {
    activePlan = { ...activePlan, id: SAVED_ID, workforce: [], workflowState: { onboarding: { step: 5 } } };
    render(<OnboardingWizard />);
    await userEvent.click(screen.getByRole('button', { name: /^submit$/i }));
    expect(screen.getByRole('heading', { name: 'Workforce & operations' })).toBeInTheDocument();
    expect(screen.getByRole('alert')).toHaveTextContent(/at least one role/i);
    expect(ctx.savePlanToApi).not.toHaveBeenCalled();
  });
});
