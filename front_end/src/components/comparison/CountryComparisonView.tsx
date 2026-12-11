import React, { useEffect, useState, useCallback } from 'react';
import { usePlan } from '../../context/PlanContext';
import { COUNTRIES_DATA } from '../../data/countriesData';
import { ScoringEngine } from '../../services/scoringEngine';
import { CostCalculatorService } from '../../services/costCalculator';
import { CurrencyService } from '../../services/currencyService';
import { LabourService } from '../../services/labourService';
import { ApiError, ApiService, type CountryEconomicProfile, type MlPredictionResponse } from '../../services/apiService';
import { Info, AlertTriangle } from 'lucide-react';
import { InfoTip, PageHeader } from '../ui/primitives';
import './countryComparison.css';

export const CountryComparisonView: React.FC = () => {
  const { activePlan, currency } = usePlan();
  const countries = Object.values(COUNTRIES_DATA);

  const rankedScores = ScoringEngine.rankCountries(activePlan);
  const topCode = rankedScores[0]?.countryCode || 'SG';

  // World Bank Macroeconomic Profiles state
  const [economicData, setEconomicData] = useState<Record<string, CountryEconomicProfile>>({});
  const [isLoadingEconomic, setIsLoadingEconomic] = useState<boolean>(true);
  const [economicError, setEconomicError] = useState<string | null>(null);

  // Machine Learning Readiness Prediction state
  const [mlPredictions, setMlPredictions] = useState<Record<string, MlPredictionResponse>>({});
  const [isLoadingMl, setIsLoadingMl] = useState<boolean>(false);
  const [mlError, setMlError] = useState<string | null>(null);

  const loadEconomicComparison = useCallback(async () => {
    setIsLoadingEconomic(true);
    setEconomicError(null);
    try {
      const countryCodes = ['SG', 'AE', 'DE'];
      const res = await ApiService.getEconomicComparison(countryCodes);
      if (res && res.countries) {
        setEconomicData(res.countries);
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err);
      console.warn('Unable to load World Bank economic indicators:', err);
      setEconomicError(`World Bank indicators could not be loaded: ${msg}`);
    } finally {
      setIsLoadingEconomic(false);
    }
  }, []);

  const loadMlPredictions = useCallback(async () => {
    setIsLoadingMl(true);
    setMlError(null);
    const budgetUSD = CurrencyService.convert(
      activePlan.profile.expansionBudgetHomeCurrency,
      activePlan.profile.homeCurrency,
      'USD'
    );
    const teamSize = activePlan.profile.currentEmployees || 1;
    const planned = LabourService.assessWorkforceFeasibility('SG', activePlan.workforce);
    const modes = activePlan.workforce.reduce<Record<string, number>>((acc, w) => {
      if (w.workMode) acc[w.workMode] = (acc[w.workMode] ?? 0) + w.count;
      return acc;
    }, {});
    const workMode = Object.keys(modes).sort((a, b) => modes[b] - modes[a])[0];
    let timelineMonths = 6;
    if (activePlan.profile.timeline) {
      const match = activePlan.profile.timeline.match(/\d+/);
      if (match) timelineMonths = parseInt(match[0], 10);
    }

    const countryCodes = ['SG', 'AE', 'DE'];
    const revenue = activePlan.profile.annualRevenueUSD;
    const settled = await Promise.allSettled(
      countryCodes.map((code) =>
        ApiService.predictMlReadiness({
          country: code,
          industry: activePlan.profile.industry,
          business_model: activePlan.profile.businessModel,
          team_size: teamSize,
          // Not provided → 0 (pre-revenue); the UI states this assumption below.
          annual_revenue: typeof revenue === 'number' && revenue >= 0 ? revenue : 0,
          budget: budgetUSD,
          timeline_months: timelineMonths,
          ...(activePlan.workforce.length > 0 && {
            total_foreign_workers: planned.totalForeignDesired,
            total_local_workers: planned.totalLocalDesired,
          }),
          company_size: activePlan.profile.companySize || undefined,
          work_mode: workMode,
          strategic_goals: activePlan.objectives?.[0] || 'market_expansion',
          weights: activePlan.factorWeights as unknown as Record<string, number>,
        }),
      ),
    );

    const results: Record<string, MlPredictionResponse> = {};
    const failures: string[] = [];
    settled.forEach((r, i) => {
      if (r.status === 'fulfilled') {
        results[countryCodes[i]] = r.value;
      } else {
        const reason = r.reason instanceof ApiError ? r.reason.detail : r.reason instanceof Error ? r.reason.message : String(r.reason);
        failures.push(`${countryCodes[i]}: ${reason}`);
      }
    });
    setMlPredictions(results);
    const notes: string[] = [];
    if (failures.length) {
      notes.push(`ML estimate unavailable for ${failures.join('; ')}. Rule-based scores are shown for those countries.`);
    }
    if (!(typeof revenue === 'number' && revenue >= 0)) {
      notes.push('Annual revenue is not set in the company profile, so the ML estimate assumes 0 (pre-revenue).');
    }
    setMlError(notes.length ? notes.join(' ') : null);
    setIsLoadingMl(false);
  }, [activePlan]);

  useEffect(() => {
    loadEconomicComparison();
    loadMlPredictions();
  }, [loadEconomicComparison, loadMlPredictions]);


  const firstYear = (c: (typeof countries)[number]) =>
    CurrencyService.format(
      CurrencyService.convert(CostCalculatorService.calculatePlanCosts(activePlan, c).firstYearTotalUSD, 'USD', currency),
      currency,
      true,
    );

  /** A World Bank indicator cell: value, with the reporting year as metadata. */
  const indicator = (code: string, key: string) => {
    if (isLoadingEconomic) return <span className="ds-faint">Loading…</span>;
    const item = economicData[code]?.indicators?.[key];
    return (
      <>
        <span className="ds-num">{item?.formatted_value || '—'}</span>
        {item?.year && <span className="ds-row-meta">{item.year}</span>}
      </>
    );
  };

  const cols = countries.length + 1;
  const group = (label: string) => (
    <tr className="ds-group">
      <td colSpan={cols}>{label}</td>
    </tr>
  );
  const row = (label: React.ReactNode, meta: React.ReactNode, cell: (c: (typeof countries)[number]) => React.ReactNode) => (
    <tr>
      <td>
        <span className="ds-row-label">{label}</span>
        {meta && <span className="ds-row-meta">{meta}</span>}
      </td>
      {countries.map((c) => (
        <td key={c.code} className={c.code === topCode ? 'is-lead' : undefined}>
          {cell(c)}
        </td>
      ))}
    </tr>
  );
  const topRule = Math.max(...countries.map((c) => ScoringEngine.calculateCountryScore(activePlan, c).readinessScore));

  return (
    <div>
      <PageHeader
        title="Country comparison"
        actions={
          <InfoTip label="About the scores" align="end">
            <strong>Rule-based readiness</strong> is the deterministic six-pillar score computed from statutory
            parameters and cost formulas. <strong>ML estimate</strong> comes from a surrogate model trained on 1,440
            synthetic company profiles that were scored by a simplified version of those rules. It approximates the
            rules; it has not been validated against real expansion outcomes. Δ is its difference from the rule-based
            score. Macroeconomic indicators come live from the World Bank Development Indicators API (latest reported year);
            currency conversion uses ECB reference rates.
          </InfoTip>
        }
      />

      {economicError && (
        <p className="ds-note" role="status">
          <Info size={15} aria-hidden style={{ flexShrink: 0, marginTop: 2 }} />
          <span>
            {economicError}{' '}
            <button type="button" className="ds-link" onClick={() => loadEconomicComparison()}>
              Retry
            </button>
          </span>
        </p>
      )}
      {mlError && (
        <p className="ds-note" role="status">
          <AlertTriangle size={15} aria-hidden style={{ flexShrink: 0, marginTop: 2 }} />
          <span>{mlError}</span>
        </p>
      )}

      <div className="ds-table-wrap">
        <table className="ds-table cmp-table">
          <thead>
            <tr>
              <th style={{ minWidth: 200 }}>Metric</th>
              {countries.map((c) => (
                <th key={c.code} className={c.code === topCode ? 'is-lead' : undefined} style={{ minWidth: 180 }}>
                  <span className="cmp-country">
                    <span aria-hidden>{c.flag}</span> {c.name}
                  </span>
                  {c.code === topCode && <span className="ds-lead-tag">Best fit for {activePlan.profile.industry}</span>}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {group('ARGUS strategic fit & readiness')}
            {row('Readiness score', 'Rule-based, six pillars', (c) => {
              const score = ScoringEngine.calculateCountryScore(activePlan, c).readinessScore;
              return (
                <span className={`ds-num cmp-score${score === topRule ? ' is-top' : ''}`}>
                  {score} <span className="ds-faint">/ 100</span>
                </span>
              );
            })}
            {row('ML estimate', 'Surrogate regressor v1.0.0', (c) => {
              if (isLoadingMl) return <span className="ds-faint">Computing…</span>;
              const pred = mlPredictions[c.code];
              if (!pred) return <span className="ds-faint">Unavailable</span>;
              // Compare with the score shown in the row above, so the two numbers always add up.
              const d = pred.ml_readiness_score - ScoringEngine.calculateCountryScore(activePlan, c).readinessScore;
              const tone = Math.abs(d) < 2 ? 'ds-pos' : d > 0 ? 'ds-muted' : 'ds-warn';
              return (
                <>
                  <span className="ds-num">{pred.ml_readiness_score.toFixed(1)}</span>{' '}
                  <span className={`ds-num cmp-delta ${tone}`} title={`Difference from rule-based score: ${d > 0 ? '+' : ''}${d.toFixed(2)} pts`}>
                    Δ {d > 0 ? '+' : ''}
                    {d.toFixed(1)}
                  </span>
                  {pred.data_quality_warnings && pred.data_quality_warnings.length > 0 && (
                    <span className="ds-row-meta ds-warn" title={pred.data_quality_warnings.join(' ')}>
                      Data quality advisory
                    </span>
                  )}
                </>
              );
            })}

            {group('Financial & tax environment')}
            {row(`First-year cost (${currency})`, 'Setup + 12 months', (c) => <span className="ds-num ds-gold">{firstYear(c)}</span>)}
            {row('Corporate tax rate', null, (c) => <span className="ds-num">{c.corporateTaxRate}%</span>)}
            {row('Banking account setup', null, (c) => c.bankingEase)}

            {group('Labour & workforce')}
            {row('Talent availability', null, (c) => c.talentAvailability)}

            {group('Regulatory environment')}
            {row('Foreign ownership', null, (c) => <span className="cmp-text">{c.foreignOwnership}</span>)}
            {row('Business setup complexity', null, (c) => (
              <span className={c.businessSetupComplexity === 'Low' ? 'ds-pos' : c.businessSetupComplexity === 'High' ? 'ds-warn' : undefined}>
                {c.businessSetupComplexity}
              </span>
            ))}
            {row('Data privacy regulation', null, (c) => <span className="cmp-text">{c.dataPrivacy.lawName}</span>)}

            {group('Real-world macroeconomic indicators')}
            {row('GDP', 'Current USD · NY.GDP.MKTP.CD', (c) => indicator(c.code, 'gdp'))}
            {row('GDP per capita', 'NY.GDP.PCAP.CD', (c) => indicator(c.code, 'gdp_per_capita'))}
            {row('Population', 'SP.POP.TOTL', (c) => indicator(c.code, 'population'))}
            {row('Population growth', 'Annual % · SP.POP.GROW', (c) => indicator(c.code, 'population_growth'))}
            {row('Inflation (CPI)', 'Annual % · FP.CPI.TOTL.ZG', (c) => indicator(c.code, 'inflation'))}
          </tbody>
        </table>
      </div>
      <p className="ds-faint" style={{ marginTop: 12 }}>Source: World Bank Development Indicators; ARGUS scoring engine.</p>
    </div>
  );
};
