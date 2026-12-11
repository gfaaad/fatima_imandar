import React from 'react';
import { usePlan } from '../../context/PlanContext';
import { ScoringEngine } from '../../services/scoringEngine';
import { CostCalculatorService } from '../../services/costCalculator';
import { CurrencyService } from '../../services/currencyService';
import { LabourService } from '../../services/labourService';
import { COUNTRIES_DATA } from '../../data/countriesData';
import { DisclaimerBanner } from '../common/DisclaimerBanner';
import { ExplainScoreModal } from './ExplainScoreModal';
import { IconAction, InfoTip, Metric, PageHeader, Section } from '../ui/primitives';
import { ArrowUpRight, Calculator, SlidersHorizontal } from 'lucide-react';
import './dashboardOverview.css';

/** Official sources indexed for regulatory questions, per country. */
const REGULATORY_SOURCES: Record<string, { authority: string; scope: string }[]> = {
  SG: [
    { authority: 'ACRA', scope: 'Business registration' },
    { authority: 'IRAS', scope: 'Corporate tax' },
    { authority: 'MOM', scope: 'Work passes (EP)' },
    { authority: 'PDPC', scope: 'Data protection' },
  ],
  AE: [
    { authority: 'FTA', scope: 'Corporate tax law' },
    { authority: 'MOEC', scope: 'Commercial licences' },
    { authority: 'MOHRE', scope: 'Labour & visas' },
    { authority: 'Free zones', scope: 'DIFC / DMCC rules' },
  ],
  DE: [
    { authority: 'Handelsregister', scope: 'GmbH register' },
    { authority: 'BZSt', scope: 'Federal tax office' },
    { authority: 'BAMF', scope: 'EU Blue Card (§18g)' },
    { authority: 'BfDI', scope: 'GDPR authority' },
  ],
};

const ROADMAP_PHASES = ['Market validation', 'Business registration', 'Banking & finance', 'Hiring', 'Licensing', 'Operations', 'Launch'];

export const DashboardOverview: React.FC = () => {
  const { activePlan, currency, selectedCountryCode, setSelectedCountryCode, setActiveView, setIsExplainModalOpen } =
    usePlan();

  const rankedScores = ScoringEngine.rankCountries(activePlan);
  const topMatch = rankedScores[0];
  const targetCountryData =
    COUNTRIES_DATA[selectedCountryCode] || COUNTRIES_DATA[topMatch.countryCode] || COUNTRIES_DATA['SG'];
  const costs = CostCalculatorService.calculatePlanCosts(activePlan, targetCountryData);
  const totalEmployees = activePlan.workforce.reduce((s, w) => s + w.count, 0);
  const profile = activePlan.profile;

  const money = (amountUSD: number, compact = false) =>
    CurrencyService.format(CurrencyService.convert(amountUSD, 'USD', currency), currency, compact);

  // Monthly line items are annualised; one-off and annual items are taken as is.
  const item = (id: string, months = 1) => (costs.items.find((i) => i.id === id)?.amountUSD ?? 0) * months;
  const breakdown = [
    { label: 'Registration', amt: item('setup_reg') },
    { label: 'Office lease', amt: item('office_rent', 12) },
    { label: 'Employees', amt: item('emp_payroll', 12) },
    { label: 'Visa / work pass', amt: item('foreign_visa_fee') },
    { label: 'Tax provision', amt: item('tax_annual') },
    { label: 'Insurance', amt: item('emp_insurance', 12) },
    { label: 'Technology', amt: item('office_soft', 12) },
    { label: 'Operations & accounting', amt: item('office_acct', 12) },
  ];

  const factorWeights = activePlan.factorWeights || {
    market: 20,
    cost: 25,
    labour: 25,
    businessEnvironment: 10,
    regulatory: 15,
    risk: 5,
  };
  const priorities = [
    { label: 'Labour availability', pct: factorWeights.labour },
    { label: 'Cost efficiency', pct: factorWeights.cost },
    { label: 'Market potential', pct: factorWeights.market },
    { label: 'Regulation & compliance', pct: factorWeights.regulatory },
    { label: 'Infrastructure & banking', pct: factorWeights.businessEnvironment },
    { label: 'Institutional risk', pct: factorWeights.risk },
  ];

  const explainScore = () => {
    setSelectedCountryCode(topMatch.countryCode);
    setIsExplainModalOpen(true);
  };

  return (
    <div className="ov">
      <PageHeader
        title={profile.name}
        subtitle={[profile.industry, profile.companySize, `${profile.currentCountry} → expansion`, profile.timeline]
          .filter(Boolean)
          .join(' · ')}
        actions={<IconAction label="Explain the readiness score" icon={<Calculator size={17} />} onClick={explainScore} />}
      />

      <DisclaimerBanner countryCode={targetCountryData.code} />

      <div className="ds-metrics ov-summary">
        <Metric
          label="Recommended market"
          value={topMatch.countryName}
          size="sm"
          sub={`Readiness ${topMatch.readinessScore} / 100`}
        />
        <Metric
          label="Budget"
          value={CurrencyService.format(profile.expansionBudgetHomeCurrency, profile.homeCurrency, true)}
          tone="gold"
        />
        <Metric label="Workforce" value={totalEmployees} unit="staff" sub={`${activePlan.workforce.length} roles`} />
        <Metric
          label="Market fit"
          value={topMatch.metrics.marketFit >= 16 ? 'High' : 'Moderate'}
          size="sm"
          sub={`${topMatch.metrics.marketFit} / 20`}
        />
      </div>

      <Section
        id="ov-landscape"
        title="Country landscape"
        info="Readiness combines market, labour, cost, regulatory, risk and infrastructure scores, weighted by your factor priorities. Select a country to update the sections below."
        actions={
          <button type="button" className="btn-secondary btn-sm" onClick={() => setActiveView('comparison')}>
            Compare countries
          </button>
        }
      >
        <div className="ds-table-wrap">
          <table className="ds-table">
            <thead>
              <tr>
                <th>Country</th>
                <th>Region</th>
                <th className="ds-num">Readiness</th>
                <th>Labour fit</th>
                <th className="ds-num">Payroll / mo</th>
                <th className="ds-num">Corporate tax</th>
                <th className="ds-num">First-year cost</th>
              </tr>
            </thead>
            <tbody>
              {rankedScores.map((sc, i) => {
                const c = COUNTRIES_DATA[sc.countryCode];
                const plan = CostCalculatorService.calculatePlanCosts(activePlan, c);
                const payroll = plan.items.find((x) => x.id === 'emp_payroll')?.amountUSD ?? 0;
                const selected = targetCountryData.code === sc.countryCode;
                return (
                  <tr
                    key={sc.countryCode}
                    className={`is-clickable${selected ? ' is-selected' : ''}`}
                    onClick={() => setSelectedCountryCode(sc.countryCode)}
                  >
                    <td>
                      <button
                        type="button"
                        className="ov-country"
                        aria-pressed={selected}
                        onClick={(e) => {
                          e.stopPropagation();
                          setSelectedCountryCode(sc.countryCode);
                        }}
                      >
                        <span aria-hidden>{c.flag}</span> {c.name}
                      </button>
                      {i === 0 && <span className="ov-lead">Recommended</span>}
                    </td>
                    <td className="ds-muted">{c.region}</td>
                    <td className={`ds-num ${i === 0 ? 'ds-strong' : ''}`}>{sc.readinessScore}</td>
                    <td>{sc.metrics.labourFit >= 16 ? 'High' : 'Medium'}</td>
                    <td className="ds-num">{money(payroll, true)}</td>
                    <td className="ds-num">{c.corporateTaxRate}%</td>
                    <td className="ds-num ds-gold">{money(plan.firstYearTotalUSD, true)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Section>

      <Section
        id="ov-cost"
        title={`Expansion cost — ${targetCountryData.name}`}
        actions={
          <IconAction
            label="Open the full cost breakdown"
            icon={<ArrowUpRight size={17} />}
            onClick={() => setActiveView('costs')}
          />
        }
      >
        <div className="ds-metrics">
          <Metric label="Initial setup" value={money(costs.initialSetupUSD, true)} />
          <Metric label="Monthly operating" value={money(costs.monthlyOperatingUSD, true)} unit="/ mo" />
          <Metric label="First-year estimate" value={money(costs.firstYearTotalUSD, true)} tone="gold" />
        </div>

        <h3 className="ds-subhead">Allocation by category (first year)</h3>
        <dl className="ds-kv">
          {breakdown.map((b) => (
            <div key={b.label}>
              <dt>{b.label}</dt>
              <dd>{money(b.amt, true)}</dd>
            </div>
          ))}
        </dl>

        <div className="ds-total">
          <span className="ds-total__label">
            Total first-year expansion cost
            <InfoTip label="How the total is calculated">
              Initial setup + (monthly operating × 12) + statutory tax provision. Category figures above are a
              subset of the line items; the full breakdown is in Costs &amp; tax.
            </InfoTip>
          </span>
          <span className="ds-total__value">{money(costs.firstYearTotalUSD)}</span>
        </div>
      </Section>

      <div className="ov-split">
        <Section
          id="ov-workforce"
          title={`Workforce — ${targetCountryData.name}`}
          actions={
            <IconAction
              label="Open workforce planning"
              icon={<ArrowUpRight size={17} />}
              onClick={() => setActiveView('labour')}
            />
          }
        >
          {activePlan.workforce.length === 0 ? (
            <p className="ds-muted">No roles added yet.</p>
          ) : (
            <div className="ds-table-wrap">
              <table className="ds-table">
                <thead>
                  <tr>
                    <th>Role</th>
                    <th className="ds-num">Staff</th>
                    <th className="ds-num">Salary / mo</th>
                    <th>Availability</th>
                    <th>Hiring</th>
                  </tr>
                </thead>
                <tbody>
                  {activePlan.workforce.map((w) => {
                    const bm = LabourService.getRoleBenchmark(targetCountryData.code, w.role);
                    return (
                      <tr key={w.id}>
                        <td>
                          <span className="ds-row-label">{w.role}</span>
                          <span className="ds-row-meta">{w.preference}</span>
                        </td>
                        <td className="ds-num">{w.count}</td>
                        <td className="ds-num">{money(w.salaryExpectationMonthlyUSD, true)}</td>
                        <td>{bm.talentAvailability}</td>
                        <td className={bm.hiringDifficulty === 'Low' ? 'ds-pos' : 'ds-warn'}>{bm.hiringDifficulty}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </Section>

        <Section
          id="ov-priorities"
          title="Priorities"
          info="Factor weights sum to 100% and set how much each pillar contributes to the readiness score."
          actions={
            <IconAction
              label="Edit factor weights"
              icon={<SlidersHorizontal size={16} />}
              onClick={() => setActiveView('factors')}
            />
          }
        >
          <ul className="ov-bars">
            {priorities.map((f) => (
              <li key={f.label}>
                <span>{f.label}</span>
                <span className="ds-num ds-strong">{f.pct}%</span>
                <span className="ov-bar" aria-hidden>
                  <span style={{ width: `${f.pct}%` }} />
                </span>
              </li>
            ))}
          </ul>
        </Section>
      </div>

      <Section
        id="ov-regulatory"
        title="Regulatory sources"
        info="Official sources indexed for the regulatory assistant. Answers cite the passage they are based on."
        actions={
          <button type="button" className="btn-secondary btn-sm" onClick={() => setActiveView('regulations')}>
            Ask about {targetCountryData.name}
          </button>
        }
      >
        <div className="ds-table-wrap">
          <table className="ds-table">
            <tbody>
              {(['SG', 'AE', 'DE'] as const).map((code) => (
                <tr key={code} className={targetCountryData.code === code ? 'is-selected' : undefined}>
                  <td className="ds-row-label ov-reg-country">
                    {COUNTRIES_DATA[code]?.flag} {COUNTRIES_DATA[code]?.name}
                  </td>
                  <td>
                    <span className="ov-sources">
                      {REGULATORY_SOURCES[code].map((s) => (
                        <span key={s.authority}>
                          <strong>{s.authority}</strong> <span className="ds-muted">{s.scope}</span>
                        </span>
                      ))}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section
        id="ov-roadmap"
        title="Roadmap"
        actions={
          <IconAction
            label="Open the roadmap timeline"
            icon={<ArrowUpRight size={17} />}
            onClick={() => setActiveView('roadmap')}
          />
        }
      >
        <ol className="ov-phases">
          {ROADMAP_PHASES.map((p, i) => (
            <li key={p} className={i === 0 ? 'is-current' : undefined}>
              <span className="ov-phase-n">{i + 1}</span>
              {p}
            </li>
          ))}
        </ol>
      </Section>

      <ExplainScoreModal />
    </div>
  );
};
