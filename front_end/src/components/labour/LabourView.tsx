import React from 'react';
import { usePlan } from '../../context/PlanContext';
import { COUNTRIES_DATA } from '../../data/countriesData';
import { LabourService } from '../../services/labourService';
import { CurrencyService } from '../../services/currencyService';
import { AlertCircle } from 'lucide-react';
import { CountrySwitch, Metric, PageHeader, Section } from '../ui/primitives';

export const LabourView: React.FC = () => {
  const { activePlan, selectedCountryCode, currency, setSelectedCountryCode } = usePlan();
  const country = COUNTRIES_DATA[selectedCountryCode] || COUNTRIES_DATA['SG'];
  const labourSummary = LabourService.assessWorkforceFeasibility(country.code, activePlan.workforce);

  const convertAndFormat = (amountUSD: number) => {
    return CurrencyService.format(
      CurrencyService.convert(amountUSD, 'USD', currency),
      currency
    );
  };

  const FOUNDER_PATHWAYS: Record<string, { title: string; text: string }[]> = {
    SG: [
      { title: 'EntrePass (Singapore founder visa)', text: 'Requires VC backing, proprietary IP registered with IPOS, or incubation with Enterprise Singapore partners.' },
      { title: 'Employment Pass (EP) via Pte Ltd incorporation', text: 'Self-sponsored EP for company founders with S$5,000/mo minimum qualifying salary and 40 COMPASS points.' },
    ],
    AE: [
      { title: '10-year Golden Visa (founders & tech leaders)', text: 'Granted to tech startup founders and senior executives without needing a corporate sponsor.' },
      { title: '5-year Green Visa / free zone residency', text: 'Immediate 2 or 3-year investor/employee visa linked to a free zone trade licence.' },
    ],
    DE: [
      { title: 'EU Blue Card (§ 18g AufenthG) & managing director permit', text: 'Fast-track work residency for managing directors and STEM/IT professionals earning €41,041+ gross annual salary.' },
    ],
  };
  const QUOTA_RULES: Record<string, string> = {
    SG: 'Singapore enforces service-sector dependency ratios: S Pass foreign headcount cannot exceed 10% of the total workforce. EP candidates are evaluated under the four-criterion COMPASS points grid.',
    AE: 'UAE free zone establishments are exempt from domestic workforce quotas, enabling 100% expatriate recruitment with 5-day electronic visas.',
    DE: 'Germany permits frictionless hiring from the 27 EU member states. Non-EU talent uses the Skilled Immigration Act (Fachkräfteeinwanderungsgesetz) with recognised university degrees.',
  };
  const ADVISORY: Record<string, string> = {
    SG: 'Hire at least 2 local resident staff early to establish your CPF contributions baseline for S Pass sponsorship.',
    AE: 'Arrange health insurance immediately upon visa issuance to prevent MOHRE fines.',
    DE: 'Account for 20% employer social security on top of gross contractual salaries.',
  };
  const contributionsBasis =
    country.code === 'SG' ? 'CPF (~17% capped)' : country.code === 'AE' ? 'Gratuity / pension (~8%)' : 'Social security (~20%)';

  return (
    <div>
      <PageHeader
        title={`Workforce — ${country.name}`}
        actions={
          <CountrySwitch
            label="Target country"
            value={selectedCountryCode}
            onChange={setSelectedCountryCode}
            options={['SG', 'AE', 'DE'].map((code) => ({ code, label: COUNTRIES_DATA[code].name, flag: COUNTRIES_DATA[code].flag }))}
          />
        }
      />

      <div className="ds-metrics" style={{ marginBottom: 36 }}>
        <Metric
          label="Planned workforce"
          value={labourSummary.totalEmployees}
          unit="staff"
          sub={`${labourSummary.totalLocalDesired} local · ${labourSummary.totalForeignDesired} foreign`}
        />
        <Metric label="Base payroll" value={convertAndFormat(labourSummary.monthlyBaseSalaryUSD)} unit="/ mo" />
        <Metric label="Employer contributions" value={convertAndFormat(labourSummary.monthlyEmployerContributionsUSD)} unit="/ mo" sub={contributionsBasis} />
        <Metric label="Total labour cost" value={convertAndFormat(labourSummary.totalMonthlyLabourUSD)} unit="/ mo" tone="gold" />
      </div>

      <Section
        id="labour-roles"
        title="Roles and local benchmarks"
        actions={<span className="ds-muted" style={{ fontSize: 13 }}>Labour fit: <span className="ds-strong">{labourSummary.overallLabourFeasibility}</span></span>}
      >
        <div className="ds-table-wrap">
          <table className="ds-table">
            <thead>
              <tr>
                <th>Role</th>
                <th className="ds-num">Staff</th>
                <th className="ds-num">Benchmark / mo</th>
                <th className="ds-num">Planned / mo</th>
                <th>Pass / visa</th>
                <th>Hiring</th>
                <th className="ds-num">Subtotal / mo</th>
              </tr>
            </thead>
            <tbody>
              {labourSummary.roleAssessments.map((ra) => {
                const bm = LabourService.getRoleBenchmark(country.code, ra.role);
                return (
                  <tr key={ra.roleId}>
                    <td>
                      <span className="ds-row-label">{ra.role}</span>
                      <span className="ds-row-meta">
                        {ra.experience} · {ra.preference}
                      </span>
                      <span className="ds-row-meta" style={{ color: bm.talentAvailability === 'High' ? 'var(--ds-pos)' : 'var(--ds-warn)' }}>
                        {ra.availabilityHeadline}
                      </span>
                    </td>
                    <td className="ds-num">{ra.count}</td>
                    <td className="ds-num" style={{ whiteSpace: 'nowrap' }}>
                      {convertAndFormat(bm.monthlySalaryUSD.mid.min)} – {convertAndFormat(bm.monthlySalaryUSD.mid.max)}
                    </td>
                    <td className="ds-num">{convertAndFormat(ra.monthlyAvgSalaryUSD)}</td>
                    <td>
                      {bm.recommendedPassType}
                      <span className="ds-row-meta">{ra.foreignFeasibilityHeadline}</span>
                      <span className="ds-row-meta" title={bm.visaNotes}>{bm.visaNotes}</span>
                    </td>
                    <td className={bm.hiringDifficulty === 'Low' ? 'ds-pos' : 'ds-warn'} style={{ whiteSpace: 'nowrap' }}>
                      {bm.hiringDifficulty}
                      <span className="ds-row-meta">{bm.hiringDifficulty === 'Low' ? '2–4' : '4–8'} weeks</span>
                    </td>
                    <td className="ds-num">{convertAndFormat(ra.subtotalMonthlyUSD)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Section>

      <div className="ds-split">
        <Section id="labour-founder" title="Founder relocation pathways">
          <dl className="ds-defs">
            {(FOUNDER_PATHWAYS[country.code] ?? []).map((f) => (
              <div key={f.title}>
                <dt>{f.title}</dt>
                <dd>{f.text}</dd>
              </div>
            ))}
          </dl>
        </Section>
        <Section id="labour-quota" title="Foreign worker rules">
          <p className="ds-body">{QUOTA_RULES[country.code]}</p>
          {ADVISORY[country.code] && (
            <p className="ds-note" style={{ marginTop: 12 }}>
              <AlertCircle size={15} aria-hidden style={{ flexShrink: 0, marginTop: 2 }} />
              <span>{ADVISORY[country.code]}</span>
            </p>
          )}
        </Section>
      </div>
    </div>
  );
};
