import React, { useState } from 'react';
import { usePlan } from '../../context/PlanContext';
import { CostCalculatorService } from '../../services/costCalculator';
import { CurrencyService } from '../../services/currencyService';
import { COUNTRIES_DATA } from '../../data/countriesData';
import { DisclaimerBanner } from '../common/DisclaimerBanner';
import type { CostBreakdownItem, CostSourceType } from '../../types';
import { Edit2, Check, X, RotateCcw, Info, ChevronDown, ChevronRight } from 'lucide-react';
import { CountrySwitch, IconAction, InfoTip, Metric, PageHeader } from '../ui/primitives';

export const CostsView: React.FC = () => {
  const {
    activePlan,
    currency,
    selectedCountryCode,
    setSelectedCountryCode,
    setCostOverride,
    resetCostOverrides,
  } = usePlan();

  const country = COUNTRIES_DATA[selectedCountryCode] || COUNTRIES_DATA['SG'];
  const costs = CostCalculatorService.calculatePlanCosts(activePlan, country);

  // Section collapse state
  const [collapsedSections, setCollapsedSections] = useState<Record<string, boolean>>({
    A: false,
    B: false,
    C: false,
    D: false,
    E: false,
  });

  // Inline editing state: { [itemId]: number }
  const [editingItemId, setEditingItemId] = useState<string | null>(null);
  const [editingValue, setEditingValue] = useState<number>(0);

  const toggleSection = (sec: string) => {
    setCollapsedSections((prev) => ({
      ...prev,
      [sec]: !prev[sec],
    }));
  };

  const convertAndFormat = (amountUSD: number, compact: boolean = false) => {
    return CurrencyService.format(
      CurrencyService.convert(amountUSD, 'USD', currency),
      currency,
      compact
    );
  };

  const startEditing = (item: CostBreakdownItem) => {
    // Convert current USD amount to active currency for friendly user editing
    const currentInUserCurrency = Math.round(
      CurrencyService.convert(item.amountUSD, 'USD', currency)
    );
    setEditingItemId(item.id);
    setEditingValue(currentInUserCurrency);
  };

  const saveEditing = (item: CostBreakdownItem) => {
    // Convert user's input back to USD base
    const usdAmount = Math.round(
      CurrencyService.convert(editingValue, currency, 'USD')
    );
    setCostOverride(item.id, usdAmount);
    setEditingItemId(null);
  };

  const cancelEditing = () => {
    setEditingItemId(null);
  };

  const renderSourceBadge = (source: CostSourceType, isOverridden?: boolean) => {
    if (isOverridden || source === 'User Entered') return <span className="ds-src ds-src--user">User entered</span>;
    if (source === 'Official Fee') return <span className="ds-src ds-src--official">Official fee</span>;
    if (source === 'Dataset Estimate') return <span className="ds-src ds-src--dataset">Dataset estimate</span>;
    return <span className="ds-src ds-src--model">Model estimate</span>;
  };

  const renderSectionTable = (sectionCode: 'A' | 'B' | 'C' | 'D' | 'E', sectionTitle: string, subtitle: string) => {
    const sectionItems = costs.items.filter((it) => it.section === sectionCode);
    if (sectionItems.length === 0) return null;

    const isCollapsed = collapsedSections[sectionCode];
    const sectionSubtotal = sectionItems.reduce((sum, it) => {
      if (it.period === 'monthly') return sum + it.amountUSD * 12;
      return sum + it.amountUSD;
    }, 0);
    const bodyId = `cost-section-${sectionCode}`;

    return (
      <section className="ds-section" key={sectionCode}>
        <div className="ds-section-head" style={{ marginBottom: isCollapsed ? 0 : 12 }}>
          <h2 className="ds-section-title">
            <button
              type="button"
              className="ds-collapse"
              aria-expanded={!isCollapsed}
              aria-controls={bodyId}
              onClick={() => toggleSection(sectionCode)}
            >
              {isCollapsed ? <ChevronRight size={16} aria-hidden /> : <ChevronDown size={16} aria-hidden />}
              {sectionTitle}
            </button>
            <InfoTip label={`About ${sectionTitle}`}>{subtitle}</InfoTip>
          </h2>
          <span className="ds-num ds-strong" title={sectionCode === 'B' || sectionCode === 'C' ? 'Annual estimate' : 'Section total'}>
            {convertAndFormat(sectionSubtotal)}
            <span className="ds-faint"> {sectionCode === 'B' || sectionCode === 'C' ? '/ yr' : ''}</span>
          </span>
        </div>

        {!isCollapsed && (
          <div className="ds-table-wrap" id={bodyId}>
            <table className="ds-table">
              <thead>
                <tr>
                  <th style={{ width: '38%' }}>Line item</th>
                  <th>Category</th>
                  <th>Source</th>
                  <th>Cadence</th>
                  <th className="ds-num">Amount ({currency})</th>
                  <th style={{ width: 72 }}>
                    <span className="ds-sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {sectionItems.map((item) => {
                  const isEditingThis = editingItemId === item.id;
                  return (
                    <tr key={item.id} className={item.isUserOverridden ? 'is-selected' : undefined}>
                      <td>
                        <span className="ds-row-label">{item.item}</span>
                        {item.notes && <span className="ds-row-meta">{item.notes}</span>}
                      </td>
                      <td>{item.category}</td>
                      <td>{renderSourceBadge(item.sourceType, item.isUserOverridden)}</td>
                      <td className="ds-muted">{item.period}</td>
                      <td className="ds-num">
                        {isEditingThis ? (
                          <input
                            type="number"
                            className="form-input"
                            aria-label={`Override amount for ${item.item}`}
                            style={{ width: 120, padding: '4px 8px', fontSize: 13, textAlign: 'right' }}
                            value={editingValue}
                            onChange={(e) => setEditingValue(parseFloat(e.target.value) || 0)}
                            onKeyDown={(e) => {
                              if (e.key === 'Enter') saveEditing(item);
                              if (e.key === 'Escape') cancelEditing();
                            }}
                            autoFocus
                          />
                        ) : (
                          <>
                            {convertAndFormat(item.amountUSD)}
                            {item.period === 'monthly' && <span className="ds-faint"> / mo</span>}
                          </>
                        )}
                      </td>
                      <td style={{ whiteSpace: 'nowrap', textAlign: 'right' }}>
                        {isEditingThis ? (
                          <>
                            <IconAction label="Save override" icon={<Check size={15} />} onClick={() => saveEditing(item)} />
                            <IconAction label="Cancel" icon={<X size={15} />} onClick={cancelEditing} />
                          </>
                        ) : (
                          <IconAction
                            label={item.isUserOverridden ? 'Edit override' : 'Override amount'}
                            icon={<Edit2 size={14} />}
                            onClick={() => startEditing(item)}
                          />
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    );
  };

  const fx = CurrencyService.getFxMetadata();
  const totalStaff = activePlan.workforce.reduce((s, w) => s + w.count, 0);

  return (
    <div>
      <PageHeader
        title={`Costs & tax — ${country.name}`}
        actions={
          <CountrySwitch
            label="Target country"
            value={selectedCountryCode}
            onChange={setSelectedCountryCode}
            options={['SG', 'AE', 'DE'].map((code) => ({ code, label: COUNTRIES_DATA[code].name, flag: COUNTRIES_DATA[code].flag }))}
          />
        }
      />

      <DisclaimerBanner countryCode={country.code} />

      <div className="ds-metrics" style={{ marginBottom: 12 }}>
        <Metric label="Initial setup" value={convertAndFormat(costs.initialSetupUSD, true)} />
        <Metric label="Monthly operating" value={convertAndFormat(costs.monthlyOperatingUSD, true)} unit="/ mo" />
        <Metric label="Year 2" value={convertAndFormat(costs.year2EstimateUSD, true)} />
        <Metric label="Year 3" value={convertAndFormat(costs.year3EstimateUSD, true)} />
      </div>

      <div className="ds-total" style={{ marginBottom: 8 }}>
        <span className="ds-total__label">
          First-year total
          <InfoTip label="How the total is calculated">
            First-year total = initial setup + (monthly operating × 12) + corporate tax provision. Salaries
            (${costs.monthlyPayrollUSD.toLocaleString()} USD / month) are counted once, inside monthly operating.
          </InfoTip>
        </span>
        <span className="ds-total__value">{convertAndFormat(costs.firstYearTotalUSD)}</span>
      </div>
      <p className="ds-faint" style={{ margin: '0 0 8px' }}>
        FX {fx.date}: 1 USD = {CurrencyService.convert(1, 'USD', currency).toFixed(3)} {currency} · 1 USD ={' '}
        {CurrencyService.convert(1, 'USD', country.currency as never).toFixed(3)} {country.currency} · {fx.source}
      </p>

      {Object.keys(activePlan.costOverrides || {}).length > 0 && (
        <p className="ds-note" role="status" style={{ marginTop: 16 }}>
          <Info size={15} aria-hidden style={{ flexShrink: 0, marginTop: 2 }} />
          <span>
            Custom overrides are applied; totals, comparisons and the overview use your figures.{' '}
            <button type="button" className="ds-link" onClick={resetCostOverrides}>
              <RotateCcw size={12} aria-hidden /> Reset to benchmarks
            </button>
          </span>
        </p>
      )}

      <section className="ds-section" style={{ marginTop: 28, borderTop: '1px solid var(--ds-rule)', paddingTop: 28 }}>
        <div className="ds-section-head">
          <h2 className="ds-section-title">First-year composition</h2>
        </div>
        <dl className="ds-kv" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))' }}>
          {costs.waterfall.map((w) => {
            const pct = Math.round((w.amountUSD / costs.firstYearTotalUSD) * 100);
            return (
              <div key={w.label} style={{ display: 'block' }}>
                <span style={{ display: 'flex', justifyContent: 'space-between', gap: 12 }}>
                  <dt>{w.label.replace(/\s*\(Section [A-E]\)/, '')}</dt>
                  <dd>
                    {convertAndFormat(w.amountUSD, true)} <span className="ds-faint">{pct}%</span>
                  </dd>
                </span>
                <span className="ds-bar" aria-hidden>
                  <span style={{ width: `${pct}%` }} />
                </span>
              </div>
            );
          })}
        </dl>
      </section>

      {renderSectionTable('A', 'Initial setup', 'Government incorporation, legal drafting, trade licensing and facility security deposits.')}
      {renderSectionTable('B', 'Employees', `Monthly base compensation for ${totalStaff} staff, statutory contributions, recruitment and onboarding.`)}
      {renderSectionTable('C', 'Office & operations', 'Flexi-desk lease, telecom, cloud subscriptions, bookkeeping and marketing.')}
      {renderSectionTable('D', 'Tax & statutory', 'Corporate income tax provision and annual statutory compliance filing fees, kept separate from setup.')}
      {renderSectionTable('E', 'Foreign workers', 'Visa application and issuance fees, residency clearances and statutory foreign-worker levies.')}
    </div>
  );
};
