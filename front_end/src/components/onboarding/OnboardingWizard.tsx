import React, { useEffect, useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, Check, Trash2 } from 'lucide-react';
import { usePlan } from '../../context/PlanContext';
import type {
  BusinessModelType,
  CurrencyCode,
  ExpansionObjective,
  ExpansionPlan,
  IndustryType,
  RoleCategory,
  RoleRequirement,
} from '../../types';
import { ApiService, isPersistedId, type RiskAssessmentResponse } from '../../services/apiService';
import { CurrencyService } from '../../services/currencyService';
import { FactorService, FACTOR_CATEGORIES } from '../../services/factorService';
import { LabourService } from '../../services/labourService';
import { COUNTRIES_DATA } from '../../data/countriesData';
import {
  FORM_STEPS,
  FORM_STEP_COUNT,
  draftFromPlan,
  firstInvalidStep,
  normaliseWebsite,
  onboardingStatus,
  validateStep,
  type FormDraft,
} from '../../workflow/onboarding';
import { DocumentImport } from '../documents/DocumentsView';
import { IconAction } from '../ui/primitives';
import './expansionForm.css';

const INDUSTRIES: IndustryType[] = [
  'Software / SaaS',
  'E-commerce',
  'Retail',
  'Manufacturing',
  'Logistics',
  'Consulting / Professional Services',
  'Healthcare',
  'FinTech',
  'EdTech',
  'Food / Hospitality',
  'Other',
];

const BUSINESS_MODELS: { value: BusinessModelType; label: string }[] = [
  { value: 'B2B', label: 'B2B' },
  { value: 'B2C', label: 'B2C' },
  { value: 'B2B2C', label: 'B2B2C' },
  { value: 'Marketplace', label: 'Marketplace / platform' },
  { value: 'Subscription', label: 'Subscription' },
  { value: 'Physical Product', label: 'Physical product' },
  { value: 'Services', label: 'Services' },
  { value: 'Other', label: 'Other' },
];

const COMPANY_SIZES = ['1-10 employees', '11-50 employees', '51-200 employees', '201+ employees'];

const OBJECTIVES: ExpansionObjective[] = [
  'Enter a new market',
  'Open sales office',
  'Open development centre',
  'Hire employees',
  'Manufacturing / production',
  'Retail / physical location',
  'Regional headquarters',
  'Import / export',
  'Remote operations',
];

const TIMELINES = [
  { value: '1-3 months', label: '1–3 months' },
  { value: '3-6 months', label: '3–6 months' },
  { value: '6-12 months', label: '6–12 months' },
  { value: '12+ months', label: '12+ months' },
];

const ROLE_CATEGORIES: RoleCategory[] = [
  'Software / IT',
  'Customer Support',
  'Sales',
  'Marketing',
  'Finance / Accounting',
  'Human Resources',
  'Management',
  'Skilled Technical Workers',
  'Physical / Manual Labour',
  'Warehouse / Logistics',
  'Manufacturing Workers',
  'Delivery / Operations',
  'Healthcare / Specialized Professionals',
  'Other',
];

const CURRENCIES: CurrencyCode[] = ['INR', 'USD', 'EUR', 'GBP', 'SGD', 'AED'];

type Experience = RoleRequirement['experience'];
type Preference = RoleRequirement['preference'];
type WorkMode = RoleRequirement['workMode'];

interface Completion {
  plan: ExpansionPlan;
  risk: RiskAssessmentResponse | null;
  riskError: string | null;
}

const num = (v: string): number | undefined => (v.trim() === '' ? undefined : Number(v));

/**
 * The expansion form: five input steps, one at a time. Each Continue validates
 * the step and saves the plan, so the form can be resumed. Submitting saves
 * all inputs, marks the form complete and generates the stored risk analysis;
 * results are then read in the analysis sections of the main navigation.
 */
export const OnboardingWizard: React.FC = () => {
  const { activePlan, updatePlan, savePlanToApi, apiError, setActiveView, setSelectedCountryCode } = usePlan();
  const initial = onboardingStatus(activePlan, isPersistedId(activePlan.id));
  const [draft, setDraft] = useState<FormDraft>(() => draftFromPlan(activePlan));
  const [step, setStep] = useState(initial.step);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<'continue' | 'exit' | 'submit' | null>(null);
  const [done, setDone] = useState<Completion | null>(null);
  const submitted = !!activePlan.workflowState?.onboarding?.completedAt || initial.completed;

  // Reload the form only when a different plan is opened. Background syncs of
  // this plan, and the server id our own first save assigns, keep the draft.
  const planKey = useRef(activePlan.id);
  const saving = useRef(false);
  useEffect(() => {
    if (planKey.current === activePlan.id) return;
    const ownFirstSave = saving.current && !isPersistedId(planKey.current);
    planKey.current = activePlan.id;
    if (ownFirstSave) return;
    setDraft(draftFromPlan(activePlan));
    setStep(onboardingStatus(activePlan, isPersistedId(activePlan.id)).step);
    setDone(null);
    setError(null);
  }, [activePlan]);

  const current = FORM_STEPS[step - 1];
  const isLast = step === FORM_STEP_COUNT;
  const setProfile = (patch: Partial<FormDraft['profile']>) =>
    setDraft((d) => ({ ...d, profile: { ...d.profile, ...patch } }));

  const go = (n: number) => {
    setStep(n);
    setError(null);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  /** The plan with the draft applied and the form position recorded. */
  const buildPlan = (onboarding: { step: number; completedAt?: string }, normaliseWeights = false): ExpansionPlan => {
    const p = draft.profile;
    const name = p.name.trim();
    return {
      ...activePlan,
      name: `${name} Expansion Plan`,
      profile: {
        ...p,
        name,
        website: normaliseWebsite(p.website) ?? undefined,
        financialConstraints: p.financialConstraints?.trim() || undefined,
        expansionBudgetUSD: Math.round(CurrencyService.convert(p.expansionBudgetHomeCurrency, p.homeCurrency, 'USD')),
      },
      objectives: draft.objectives,
      workforce: draft.workforce,
      factorWeights: normaliseWeights ? FactorService.normalizeWeights(draft.factorWeights) : draft.factorWeights,
      selectedCountries: draft.selectedCountries,
      targetCountryCode: draft.targetCountryCode,
      workflowState: {
        ...activePlan.workflowState,
        onboarding: { ...activePlan.workflowState?.onboarding, ...onboarding },
      },
    };
  };

  const persist = async (plan: ExpansionPlan) => {
    updatePlan(plan);
    setSelectedCountryCode(plan.targetCountryCode || 'SG');
    saving.current = true;
    try {
      return await savePlanToApi(plan);
    } finally {
      saving.current = false;
    }
  };

  const SAVE_FAILED = 'Your inputs could not be saved.';

  const onContinue = async () => {
    const problem = validateStep(current.id, draft);
    if (problem) return setError(problem);
    setBusy('continue');
    const saved = await persist(buildPlan({ step: step + 1 }));
    setBusy(null);
    if (!saved) return setError(SAVE_FAILED);
    go(step + 1);
  };

  const onSaveExit = async () => {
    // The server needs the company basics to store a plan at all.
    const problem = validateStep('company', draft);
    if (problem) return setError(`Complete step 1 before saving: ${problem}`);
    setBusy('exit');
    const saved = await persist(buildPlan({ step }));
    setBusy(null);
    if (!saved) return setError(SAVE_FAILED);
    setActiveView('landing');
  };

  const onSubmit = async () => {
    const bad = firstInvalidStep(draft);
    if (bad) {
      go(bad);
      setError(validateStep(FORM_STEPS[bad - 1].id, draft));
      return;
    }
    setBusy('submit');
    const saved = await persist(buildPlan({ step: FORM_STEP_COUNT, completedAt: new Date().toISOString() }, true));
    if (!saved) {
      setBusy(null);
      return setError(SAVE_FAILED);
    }
    // Generate the stored analysis from the saved inputs.
    let risk: RiskAssessmentResponse | null = null;
    let riskError: string | null = null;
    try {
      risk = await ApiService.assessRisk(saved.id, saved.targetCountryCode);
    } catch (e) {
      riskError = e instanceof Error ? e.message : String(e);
    }
    setBusy(null);
    setDone({ plan: saved, risk, riskError });
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  if (done) {
    return (
      <CompletionState
        result={done}
        onOpenAnalysis={() => setActiveView('overview')}
        onEdit={() => {
          setDone(null);
          go(1);
        }}
      />
    );
  }

  return (
    <div className="xf">
      <header className="xf-head">
        <p className="xf-count">
          Step {step} of {FORM_STEP_COUNT}
          {'optional' in current && current.optional ? ' · Optional' : ''}
        </p>
        <h1 className="xf-title">{current.label}</h1>
        <ol className="xf-progress" aria-label={`Step ${step} of ${FORM_STEP_COUNT}`}>
          {FORM_STEPS.map((s, i) => (
            <li key={s.id} className={i + 1 < step ? 'is-done' : i + 1 === step ? 'is-current' : ''}>
              <span className="ds-sr-only">
                {s.label}
                {i + 1 < step ? ' (done)' : i + 1 === step ? ' (current)' : ''}
              </span>
            </li>
          ))}
        </ol>
      </header>

      <div className="xf-body">
        {current.id === 'company' && <CompanyStep draft={draft} setProfile={setProfile} />}
        {current.id === 'documents' && (
          <DocumentsStep onApplied={(patch) => setProfile(patch)} />
        )}
        {current.id === 'markets' && <MarketsStep draft={draft} setDraft={setDraft} setProfile={setProfile} />}
        {current.id === 'workforce' && <WorkforceStep draft={draft} setDraft={setDraft} setProfile={setProfile} />}
        {current.id === 'budget' && <BudgetStep draft={draft} setDraft={setDraft} setProfile={setProfile} />}
      </div>

      {error && (
        <p className="ds-note ds-note--error xf-error" role="alert">
          {error}
          {error === SAVE_FAILED && apiError ? ` ${apiError}` : ''}
        </p>
      )}

      <footer className="xf-nav">
        <button type="button" className="xf-exit" onClick={() => void onSaveExit()} disabled={busy !== null}>
          {busy === 'exit' ? 'Saving…' : 'Save & exit'}
        </button>
        <div className="xf-nav__main">
          {step > 1 && (
            <button type="button" className="btn-secondary" onClick={() => go(step - 1)} disabled={busy !== null}>
              <ArrowLeft size={14} aria-hidden /> Previous
            </button>
          )}
          {isLast ? (
            <button type="button" className="btn-primary" onClick={() => void onSubmit()} disabled={busy !== null}>
              {busy === 'submit' ? 'Submitting…' : submitted ? 'Save and update analysis' : 'Submit'}
            </button>
          ) : (
            <button type="button" className="btn-primary" onClick={() => void onContinue()} disabled={busy !== null}>
              {busy === 'continue' ? 'Saving…' : 'Continue'}
              <ArrowRight size={14} aria-hidden />
            </button>
          )}
        </div>
      </footer>
    </div>
  );
};

/* ------------------------------------------------------------------ steps -- */

interface StepProps {
  draft: FormDraft;
  setDraft: React.Dispatch<React.SetStateAction<FormDraft>>;
  setProfile: (patch: Partial<FormDraft['profile']>) => void;
}

const Field: React.FC<{ label: string; optional?: boolean; wide?: boolean; hint?: React.ReactNode; children: React.ReactNode }> = ({
  label,
  optional,
  wide,
  hint,
  children,
}) => (
  <label className={`xf-field${wide ? ' xf-field--wide' : ''}`}>
    <span className="xf-label">
      {label}
      {optional && <span className="xf-optional"> (optional)</span>}
    </span>
    {children}
    {hint && <span className="xf-hint">{hint}</span>}
  </label>
);

const CompanyStep: React.FC<Pick<StepProps, 'draft' | 'setProfile'>> = ({ draft, setProfile }) => {
  const p = draft.profile;
  return (
    <div className="xf-grid">
      <Field label="Company name">
        <input className="form-input" value={p.name} onChange={(e) => setProfile({ name: e.target.value })} autoComplete="organization" />
      </Field>
      <Field label="Website" optional>
        <input
          className="form-input"
          value={p.website ?? ''}
          placeholder="example.com"
          inputMode="url"
          onChange={(e) => setProfile({ website: e.target.value })}
        />
      </Field>
      <Field label="Industry">
        <select className="form-select" value={p.industry} onChange={(e) => setProfile({ industry: e.target.value as IndustryType })}>
          <option value="" disabled>
            Choose an industry
          </option>
          {INDUSTRIES.map((i) => (
            <option key={i} value={i}>
              {i}
            </option>
          ))}
        </select>
      </Field>
      <Field label="Business model">
        <select
          className="form-select"
          value={p.businessModel}
          onChange={(e) => setProfile({ businessModel: e.target.value as BusinessModelType })}
        >
          <option value="" disabled>
            Choose a business model
          </option>
          {BUSINESS_MODELS.map((m) => (
            <option key={m.value} value={m.value}>
              {m.label}
            </option>
          ))}
        </select>
      </Field>
      <Field label="Headquarters country">
        <input className="form-input" value={p.currentCountry} onChange={(e) => setProfile({ currentCountry: e.target.value })} />
      </Field>
      <Field label="Company size">
        <select className="form-select" value={p.companySize} onChange={(e) => setProfile({ companySize: e.target.value })}>
          <option value="" disabled>
            Choose a size
          </option>
          {COMPANY_SIZES.map((s) => (
            <option key={s} value={s}>
              {s.replace('-', '–')}
            </option>
          ))}
        </select>
      </Field>
      <Field label="Current employees" optional>
        <input
          className="form-input"
          type="number"
          min={0}
          value={p.currentEmployees ?? ''}
          onChange={(e) => setProfile({ currentEmployees: num(e.target.value) as number })}
        />
      </Field>
      <Field label="Annual revenue (USD)" optional>
        <input
          className="form-input"
          type="number"
          min={0}
          step={1000}
          value={p.annualRevenueUSD ?? ''}
          onChange={(e) => setProfile({ annualRevenueUSD: num(e.target.value) as number })}
        />
      </Field>
    </div>
  );
};

const DocumentsStep: React.FC<{ onApplied: (patch: Partial<FormDraft['profile']>) => void }> = ({ onApplied }) => (
  <div>
    <p className="xf-lead">
      Upload a pitch deck, business plan or company profile. Extracted details are shown for review before anything is
      applied. You can skip this step.
    </p>
    <DocumentImport inForm onApplied={onApplied} />
  </div>
);

const MarketsStep: React.FC<StepProps> = ({ draft, setDraft, setProfile }) => {
  const toggleCountry = (code: string) =>
    setDraft((d) => {
      const selected = d.selectedCountries.includes(code)
        ? d.selectedCountries.filter((c) => c !== code)
        : [...d.selectedCountries, code];
      const target = selected.includes(d.targetCountryCode) ? d.targetCountryCode : (selected[0] ?? d.targetCountryCode);
      return { ...d, selectedCountries: selected, targetCountryCode: target };
    });
  const toggleObjective = (o: ExpansionObjective) =>
    setDraft((d) => ({
      ...d,
      objectives: d.objectives.includes(o) ? d.objectives.filter((x) => x !== o) : [...d.objectives, o],
    }));

  return (
    <div className="xf-stack">
      <fieldset className="xf-set">
        <legend className="xf-label">Countries to evaluate</legend>
        <div className="xf-options">
          {Object.values(COUNTRIES_DATA).map((c) => {
            const on = draft.selectedCountries.includes(c.code);
            return (
              <label key={c.code} className={`xf-option${on ? ' is-on' : ''}`}>
                <input type="checkbox" checked={on} onChange={() => toggleCountry(c.code)} />
                <span className="xf-option__main">
                  <span aria-hidden>{c.flag}</span> {c.name}
                </span>
                <span className="xf-option__meta">{c.region}</span>
              </label>
            );
          })}
        </div>
      </fieldset>

      <div className="xf-grid">
        <Field label="Primary market">
          <select
            className="form-select"
            value={draft.targetCountryCode}
            onChange={(e) => setDraft((d) => ({ ...d, targetCountryCode: e.target.value }))}
            disabled={draft.selectedCountries.length === 0}
          >
            {draft.selectedCountries.map((code) => (
              <option key={code} value={code}>
                {COUNTRIES_DATA[code]?.name ?? code}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Expansion timeline">
          <select className="form-select" value={draft.profile.timeline} onChange={(e) => setProfile({ timeline: e.target.value })}>
            {TIMELINES.map((t) => (
              <option key={t.value} value={t.value}>
                {t.label}
              </option>
            ))}
          </select>
        </Field>
      </div>

      <fieldset className="xf-set">
        <legend className="xf-label">Objectives</legend>
        <div className="xf-chips">
          {OBJECTIVES.map((o) => {
            const on = draft.objectives.includes(o);
            return (
              <button key={o} type="button" className={`xf-chip${on ? ' is-on' : ''}`} aria-pressed={on} onClick={() => toggleObjective(o)}>
                {on && <Check size={13} aria-hidden />} {o}
              </button>
            );
          })}
        </div>
      </fieldset>
    </div>
  );
};

const WorkforceStep: React.FC<StepProps> = ({ draft, setDraft, setProfile }) => {
  const market = draft.targetCountryCode || 'SG';
  const benchmark = (role: RoleCategory, exp: Experience) => {
    const bm = LabourService.getRoleBenchmark(market, role).monthlySalaryUSD;
    const tier = exp === 'Entry' ? bm.entry : exp === 'Senior' ? bm.senior : bm.mid;
    return Math.round((tier.min + tier.max) / 2);
  };
  const [role, setRole] = useState<RoleCategory>('Software / IT');
  const [count, setCount] = useState(3);
  const [exp, setExp] = useState<Experience>('Mid');
  const [salary, setSalary] = useState(() => benchmark('Software / IT', 'Mid'));
  const [pref, setPref] = useState<Preference>('Either');
  const [mode, setMode] = useState<WorkMode>('Hybrid');
  const [language, setLanguage] = useState('English');
  const [qualification, setQualification] = useState('');

  const add = () => {
    const item: RoleRequirement = {
      id: `wf-${Date.now()}`,
      role,
      count: Math.max(1, count),
      experience: exp,
      salaryExpectationMonthlyUSD: Math.max(0, salary),
      preference: pref,
      workMode: mode,
      languageRequirement: language.trim() || 'English',
      qualification: qualification.trim() || undefined,
      languages: ['English'],
    };
    setDraft((d) => ({ ...d, workforce: [...d.workforce, item] }));
    setQualification('');
  };
  const remove = (id: string) => setDraft((d) => ({ ...d, workforce: d.workforce.filter((w) => w.id !== id) }));
  const total = draft.workforce.reduce((n, w) => n + w.count, 0);

  return (
    <div className="xf-stack">
      {draft.workforce.length > 0 ? (
        <div className="ds-table-wrap">
          <table className="ds-table">
            <caption className="xf-caption">
              {total} staff in {draft.workforce.length} {draft.workforce.length === 1 ? 'role' : 'roles'}
            </caption>
            <thead>
              <tr>
                <th>Role</th>
                <th className="ds-num">Staff</th>
                <th>Level</th>
                <th className="ds-num">Salary / mo (USD)</th>
                <th>Hiring</th>
                <th>Work mode</th>
                <th aria-label="Actions" />
              </tr>
            </thead>
            <tbody>
              {draft.workforce.map((w) => (
                <tr key={w.id}>
                  <td className="ds-row-label">
                    {w.role}
                    {(w.qualification || w.languageRequirement) && (
                      <span className="ds-row-meta">{[w.languageRequirement, w.qualification].filter(Boolean).join(' · ')}</span>
                    )}
                  </td>
                  <td className="ds-num">{w.count}</td>
                  <td>{w.experience}</td>
                  <td className="ds-num">{w.salaryExpectationMonthlyUSD.toLocaleString()}</td>
                  <td>{w.preference}</td>
                  <td>{w.workMode}</td>
                  <td>
                    <IconAction label={`Remove ${w.role}`} icon={<Trash2 size={15} aria-hidden />} onClick={() => remove(w.id)} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="xf-lead">No roles yet. Add the roles you plan to hire in the new market.</p>
      )}

      <fieldset className="xf-set">
        <legend className="xf-label">Add a role</legend>
        <div className="xf-grid xf-grid--4">
          <Field label="Role">
            <select
              className="form-select"
              value={role}
              onChange={(e) => {
                const r = e.target.value as RoleCategory;
                setRole(r);
                setSalary(benchmark(r, exp));
              }}
            >
              {ROLE_CATEGORIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Headcount">
            <input className="form-input" type="number" min={1} max={500} value={count} onChange={(e) => setCount(parseInt(e.target.value) || 1)} />
          </Field>
          <Field label="Level">
            <select
              className="form-select"
              value={exp}
              onChange={(e) => {
                const x = e.target.value as Experience;
                setExp(x);
                setSalary(benchmark(role, x));
              }}
            >
              <option value="Entry">Entry (0–2 yrs)</option>
              <option value="Mid">Mid (3–6 yrs)</option>
              <option value="Senior">Senior (7+ yrs)</option>
            </select>
          </Field>
          <Field label="Salary / month (USD)" hint={`Benchmark for ${COUNTRIES_DATA[market]?.name ?? market}`}>
            <input className="form-input" type="number" min={0} step={250} value={salary} onChange={(e) => setSalary(parseInt(e.target.value) || 0)} />
          </Field>
          <Field label="Hiring">
            <select className="form-select" value={pref} onChange={(e) => setPref(e.target.value as Preference)}>
              <option value="Local employee">Local hire</option>
              <option value="Foreign employee">Foreign hire (work pass)</option>
              <option value="Either">Either</option>
            </select>
          </Field>
          <Field label="Work mode">
            <select className="form-select" value={mode} onChange={(e) => setMode(e.target.value as WorkMode)}>
              <option value="On-site">On-site</option>
              <option value="Hybrid">Hybrid</option>
              <option value="Remote">Remote</option>
            </select>
          </Field>
          <Field label="Language">
            <input className="form-input" value={language} onChange={(e) => setLanguage(e.target.value)} />
          </Field>
          <Field label="Qualification" optional>
            <input className="form-input" value={qualification} onChange={(e) => setQualification(e.target.value)} />
          </Field>
        </div>
        <button type="button" className="btn-secondary xf-add" onClick={add}>
          Add role
        </button>
      </fieldset>

      <div className="xf-grid">
        <Field label="Physical goods or inventory">
          <select
            className="form-select"
            value={draft.profile.hasPhysicalProducts ? 'yes' : 'no'}
            onChange={(e) => setProfile({ hasPhysicalProducts: e.target.value === 'yes' })}
          >
            <option value="no">No — digital or services only</option>
            <option value="yes">Yes — needs warehousing, customs or shipping</option>
          </select>
        </Field>
      </div>
    </div>
  );
};

const BudgetStep: React.FC<StepProps> = ({ draft, setDraft, setProfile }) => {
  const p = draft.profile;
  const weights = FactorService.validateWeights(draft.factorWeights);
  const usd = CurrencyService.convert(p.expansionBudgetHomeCurrency || 0, p.homeCurrency, 'USD');

  return (
    <div className="xf-stack">
      <div className="xf-grid">
        <Field label="Home currency">
          <select className="form-select" value={p.homeCurrency} onChange={(e) => setProfile({ homeCurrency: e.target.value as CurrencyCode })}>
            {CURRENCIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </Field>
        <Field
          label={`Initial investment budget (${p.homeCurrency})`}
          hint={p.homeCurrency !== 'USD' && usd > 0 ? `≈ ${CurrencyService.format(usd, 'USD')} at the latest ECB rate` : undefined}
        >
          <input
            className="form-input"
            type="number"
            min={0}
            step={10000}
            value={p.expansionBudgetHomeCurrency || ''}
            onChange={(e) => setProfile({ expansionBudgetHomeCurrency: parseFloat(e.target.value) || 0 })}
          />
        </Field>
        <Field label={`Monthly operating budget (${p.homeCurrency})`} optional>
          <input
            className="form-input"
            type="number"
            min={0}
            step={1000}
            value={p.monthlyOperatingBudgetHomeCurrency ?? ''}
            onChange={(e) => setProfile({ monthlyOperatingBudgetHomeCurrency: num(e.target.value) })}
          />
        </Field>
        <Field label="Financial constraints" optional wide>
          <textarea
            className="form-input xf-textarea"
            rows={2}
            maxLength={500}
            placeholder="e.g. funding tranche released after month 6"
            value={p.financialConstraints ?? ''}
            onChange={(e) => setProfile({ financialConstraints: e.target.value })}
          />
        </Field>
      </div>

      <fieldset className="xf-set">
        <legend className="xf-label">Priorities</legend>
        <p className={`xf-weights-status ${weights.isValid ? 'ds-pos' : 'ds-warn'}`} aria-live="polite">
          {weights.sum}% of 100%
          {!weights.isValid && (
            <button
              type="button"
              className="ds-link"
              onClick={() => setDraft((d) => ({ ...d, factorWeights: FactorService.normalizeWeights(d.factorWeights) }))}
            >
              Balance to 100%
            </button>
          )}
        </p>
        <ul className="xf-weights">
          {FACTOR_CATEGORIES.map((cat) => (
            <li key={cat.key}>
              <label htmlFor={`w-${cat.key}`}>{cat.name}</label>
              <input
                id={`w-${cat.key}`}
                type="range"
                min={0}
                max={60}
                step={5}
                value={draft.factorWeights[cat.key]}
                onChange={(e) =>
                  setDraft((d) => ({ ...d, factorWeights: { ...d.factorWeights, [cat.key]: parseInt(e.target.value) || 0 } }))
                }
              />
              <span className="ds-num">{draft.factorWeights[cat.key]}%</span>
            </li>
          ))}
        </ul>
      </fieldset>
    </div>
  );
};

/* ------------------------------------------------------------- completion -- */

const CompletionState: React.FC<{ result: Completion; onOpenAnalysis: () => void; onEdit: () => void }> = ({
  result,
  onOpenAnalysis,
  onEdit,
}) => {
  const { plan, risk, riskError } = result;
  const target = COUNTRIES_DATA[plan.targetCountryCode]?.name ?? plan.targetCountryCode;
  const staff = plan.workforce.reduce((n, w) => n + w.count, 0);
  return (
    <div className="xf xf--done">
      <p className="xf-count">Expansion inputs</p>
      <h1 className="xf-title">
        <Check size={22} aria-hidden className="ds-pos" /> Submitted
      </h1>
      <dl className="ds-defs xf-summary">
        <div>
          <dt>Company</dt>
          <dd>{plan.profile.name}</dd>
        </div>
        <div>
          <dt>Primary market</dt>
          <dd>
            {target}
            {plan.selectedCountries.length > 1 && ` · ${plan.selectedCountries.length} countries to compare`}
          </dd>
        </div>
        <div>
          <dt>Workforce</dt>
          <dd>
            {staff} staff in {plan.workforce.length} {plan.workforce.length === 1 ? 'role' : 'roles'}
          </dd>
        </div>
        <div>
          <dt>Initial budget</dt>
          <dd>{CurrencyService.format(plan.profile.expansionBudgetHomeCurrency, plan.profile.homeCurrency, true)}</dd>
        </div>
        <div>
          <dt>Risk assessment</dt>
          <dd>
            {risk ? (
              <>
                Generated for {target}: {risk.overall_score ?? '—'} / 100{risk.overall_band ? ` (${risk.overall_band})` : ''}
              </>
            ) : (
              <span className="ds-warn">Not generated: {riskError}. You can run it from Analysis → Risk assessment.</span>
            )}
          </dd>
        </div>
      </dl>
      <div className="xf-nav xf-nav--done">
        <button type="button" className="xf-exit" onClick={onEdit}>
          Edit inputs
        </button>
        <button type="button" className="btn-primary" onClick={onOpenAnalysis}>
          Open analysis <ArrowRight size={14} aria-hidden />
        </button>
      </div>
    </div>
  );
};
