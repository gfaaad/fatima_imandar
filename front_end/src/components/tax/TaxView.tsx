import React from 'react';
import { usePlan } from '../../context/PlanContext';
import { COUNTRIES_DATA } from '../../data/countriesData';
import { DisclaimerBanner } from '../common/DisclaimerBanner';
import { PageHeader, Section, Metric } from '../ui/primitives';

export const TaxView: React.FC = () => {
  const { selectedCountryCode, activePlan } = usePlan();
  const country = COUNTRIES_DATA[selectedCountryCode] || COUNTRIES_DATA['SG'];

  const wht = country.tax.withholdingTaxDividend;
  const home = activePlan.profile.currentCountry;

  return (
    <div>
      <PageHeader
        title={`Tax & finance — ${country.name}`}
        subtitle="Corporate tax, indirect tax, dividend withholding and startup incentives."
      />

      <DisclaimerBanner countryCode={country.code} />

      <div className="ds-metrics">
        <Metric
          label="Corporate tax"
          value={country.corporateTaxRate}
          unit="%"
          sub={country.code === 'SG' ? 'Partial exemptions available' : country.code === 'AE' ? '0% up to AED 375K' : 'Effective combined rate'}
        />
        <Metric label="VAT / GST" value={country.vatGstRate} unit="%" sub="On local sales" />
        <Metric
          label="Dividend withholding"
          value={wht}
          unit="%"
          tone="gold"
          sub={wht === 0 ? 'No tax on dividends to a foreign parent' : 'Before treaty relief'}
        />
        <Metric label="Tax complexity" value={country.tax.taxComplexity} size="sm" sub="ARGUS assessment" />
      </div>

      <div className="ds-split">
        <Section title={`Impact on ${activePlan.profile.name}`}>
          <p className="ds-body">{country.tax.taxImpactSummary}</p>
          <h3 className="ds-subhead">Exemptions and schemes</h3>
          <ul className="ds-list">
            {country.tax.startupIncentives.map((inc, i) => (
              <li key={i}>{inc}</li>
            ))}
          </ul>
        </Section>

        <Section
          title="Double taxation relief"
          info="Confirm treaty status and current rates with the tax authority's treaty register or a tax adviser."
        >
          <p className="ds-body">
            A double tax agreement between {country.name} and {home}, where one is in force, can reduce withholding
            on dividends, interest and royalties, and lets profits be repatriated without being taxed twice.
          </p>
        </Section>
      </div>
    </div>
  );
};
