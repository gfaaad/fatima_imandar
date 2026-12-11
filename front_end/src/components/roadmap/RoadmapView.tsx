import React from 'react';
import { usePlan } from '../../context/PlanContext';
import { COUNTRIES_DATA } from '../../data/countriesData';
import { Check } from 'lucide-react';
import { PageHeader, Section, Metric } from '../ui/primitives';
import './roadmap.css';

export const RoadmapView: React.FC = () => {
  const { activePlan, selectedCountryCode, toggleChecklistItem } = usePlan();
  const country = COUNTRIES_DATA[selectedCountryCode] || COUNTRIES_DATA['SG'];

  const checklistItems = [
    { id: 'chk-1', stepNumber: 1, label: 'Market sizing, competitor benchmarking & local TAM/SAM validation', phase: 'Step 1: Market Validation' },
    { id: 'chk-2', stepNumber: 1, label: 'Determine company corporate entity structure (Pte Ltd / FZ-LLC / GmbH)', phase: 'Step 1: Market Validation' },
    { id: 'chk-3', stepNumber: 2, label: country.code === 'SG' ? 'Reserve company name with ACRA BizFile+' : country.code === 'AE' ? 'Reserve trade name with DED / Free Zone authority' : 'Reserve trade name with Handelsregister', phase: 'Step 2: Business Registration' },
    { id: 'chk-4', stepNumber: 2, label: 'Appoint local resident director / company secretary / legal agent', phase: 'Step 2: Business Registration' },
    { id: 'chk-5', stepNumber: 2, label: 'Complete incorporation filing & obtain Certificate of Incorporation', phase: 'Step 2: Business Registration' },
    { id: 'chk-6', stepNumber: 3, label: 'Open multi-currency corporate bank account (DBS / Wio / Deutsche Bank / Aspire)', phase: 'Step 3: Banking & Finance' },
    { id: 'chk-7', stepNumber: 3, label: 'Register for national Corporate Tax ID & GST/VAT identification number', phase: 'Step 3: Banking & Finance' },
    { id: 'chk-8', stepNumber: 4, label: country.code === 'SG' ? 'Submit EP / COMPASS work pass applications on MOM portal' : 'Process local residence visas & MOHRE labor registration', phase: 'Step 4: Hiring' },
    { id: 'chk-9', stepNumber: 4, label: 'Set up statutory payroll & mandatory pension contribution system (CPF / GPSSA / Pension)', phase: 'Step 4: Hiring' },
    { id: 'chk-10', stepNumber: 5, label: country.code === 'SG' ? 'Appoint Data Protection Officer (DPO) under PDPA' : 'Appoint Data Protection Officer under GDPR / UAE Data Law', phase: 'Step 5: Licensing & Compliance' },
    { id: 'chk-11', stepNumber: 5, label: 'Obtain sector-specific operating licenses (FinTech/MAS, Health, E-commerce)', phase: 'Step 5: Licensing & Compliance' },
    { id: 'chk-12', stepNumber: 6, label: 'Secure physical or flex-office commercial lease agreement', phase: 'Step 6: Operations' },
    { id: 'chk-13', stepNumber: 6, label: 'Procure mandatory commercial insurance & statutory workplace coverage', phase: 'Step 6: Operations' },
    { id: 'chk-14', stepNumber: 7, label: 'Final end-to-end operational dry run & customer transaction audit', phase: 'Step 7: Launch' },
    { id: 'chk-15', stepNumber: 7, label: 'Official commercial market launch & public PR campaign', phase: 'Step 7: Launch' },
  ];

  const completedIds = activePlan.completedChecklistIds || [];
  const completedCount = completedIds.length;
  const progressPct = Math.round((completedCount / checklistItems.length) * 100);

  // 7-step timeline requested by user
  const steps = [
    {
      number: 1,
      title: 'Market Validation',
      duration: 'Weeks 1–2',
      authority: 'Internal & Market Intelligence',
      desc: 'TAM/SAM validation, competitor mapping, target customer research, and corporate structure evaluation.',
    },
    {
      number: 2,
      title: 'Business Registration',
      duration: 'Weeks 2–4',
      authority: country.code === 'SG' ? 'ACRA Singapore (BizFile+)' : country.code === 'AE' ? 'DET / DED / Free Zone Authority' : 'Commercial Register (Handelsregister)',
      desc: 'Company name reservation, constitution filing, resident director appointment, and official registration.',
    },
    {
      number: 3,
      title: 'Banking & Finance',
      duration: 'Weeks 4–6',
      authority: country.code === 'SG' ? 'MAS / Tier-1 Banks' : country.code === 'AE' ? 'CBUAE / Wio / Emirates NBD' : 'BaFin / Bundesbank / Tier-1 Bank',
      desc: 'Corporate business account opening, initial capital deposit, tax ID, and VAT/GST registration.',
    },
    {
      number: 4,
      title: 'Hiring',
      duration: 'Weeks 6–8',
      authority: country.code === 'SG' ? 'Ministry of Manpower (MOM)' : country.code === 'AE' ? 'MOHRE & ICP' : 'Federal Employment Agency (Arbeitsagentur)',
      desc: 'Job listings, work pass sponsorship (COMPASS / Green Visa / EU Blue Card), payroll and mandatory pension registration.',
    },
    {
      number: 5,
      title: 'Licensing & Compliance',
      duration: 'Weeks 8–10',
      authority: country.code === 'SG' ? 'PDPC & Industry Regulators' : country.code === 'AE' ? 'Federal Data Office & Sector Regulators' : 'BfDI & Sector Supervisory Bodies',
      desc: 'Data privacy framework implementation (PDPA/GDPR), DPO appointment, and industry license acquisition.',
    },
    {
      number: 6,
      title: 'Operations',
      duration: 'Weeks 10–12',
      authority: 'Commercial Landlord / Insurer',
      desc: 'Office lease execution, IT infrastructure deployment, legal supplier agreements, and corporate insurance.',
    },
    {
      number: 7,
      title: 'Launch',
      duration: 'Week 12+',
      authority: 'Market Operations & Go-to-Market',
      desc: 'First commercial transactions, localized marketing campaigns, support operations, and go-to-market execution.',
    },
  ];

  const phasesDone = steps.filter((s) => {
    const tasks = checklistItems.filter((i) => i.stepNumber === s.number);
    return tasks.length > 0 && tasks.every((i) => completedIds.includes(i.id));
  }).length;

  return (
    <div>
      <PageHeader
        title={`Roadmap — ${country.name}`}
        subtitle="Seven-phase execution plan with the milestones each phase requires."
      />

      <div className="ds-metrics">
        <Metric label="Milestones complete" value={`${completedCount} / ${checklistItems.length}`} />
        <Metric
          label="Readiness"
          value={progressPct}
          unit="%"
          tone="gold"
          sub={
            <span className="ds-bar" role="progressbar" aria-label="Milestones complete" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progressPct}>
              <span style={{ width: `${progressPct}%` }} />
            </span>
          }
        />
        <Metric label="Phases complete" value={`${phasesDone} / ${steps.length}`} />
        <Metric label="Indicative timeline" value="12" unit="weeks" />
      </div>

      <Section
        title="Execution plan"
        info="Tick a milestone once it is done. Progress is saved with the plan; a phase is complete when all of its milestones are."
      >
        <ol className="rm-phases">
          {steps.map((s) => {
            const stepTasks = checklistItems.filter((i) => i.stepNumber === s.number);
            const stepDone = stepTasks.length > 0 && stepTasks.every((i) => completedIds.includes(i.id));
            return (
              <li key={s.number} className={`rm-phase${stepDone ? ' is-done' : ''}`}>
                <span className="rm-marker" aria-hidden>
                  {stepDone ? <Check size={14} /> : s.number}
                </span>
                <div className="rm-body">
                  <div className="rm-head">
                    <h3 className="rm-title">
                      {s.title}
                      {stepDone && <span className="ds-sr-only"> (complete)</span>}
                    </h3>
                    <span className="ds-faint ds-num">{s.duration}</span>
                  </div>
                  <p className="ds-faint rm-desc">
                    {s.desc} <span className="rm-auth">Authority: {s.authority}</span>
                  </p>
                  <ul className="rm-tasks">
                    {stepTasks.map((item) => {
                      const checked = completedIds.includes(item.id);
                      return (
                        <li key={item.id}>
                          <label className={`rm-task${checked ? ' is-checked' : ''}`}>
                            <input
                              type="checkbox"
                              checked={checked}
                              onChange={() => toggleChecklistItem(item.id)}
                            />
                            <span>{item.label}</span>
                          </label>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              </li>
            );
          })}
        </ol>
      </Section>
    </div>
  );
};
