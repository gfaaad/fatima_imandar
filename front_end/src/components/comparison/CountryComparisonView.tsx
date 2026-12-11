import React, { useEffect, useState, useCallback } from 'react';
import { usePlan } from '../../context/PlanContext';
import { COUNTRIES_DATA } from '../../data/countriesData';
import { ScoringEngine } from '../../services/scoringEngine';
import { CostCalculatorService } from '../../services/costCalculator';
import { CurrencyService } from '../../services/currencyService';
import { ApiError, apiService, type CountryEconomicProfile, type MlPredictionResponse } from '../../services/apiService';
import { Globe, Info, Brain, AlertTriangle, Sparkles } from 'lucide-react';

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
      const res = await apiService.getEconomicComparison(countryCodes);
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
    const teamSize = activePlan.workforce.reduce((a, b) => a + b.count, 0) || activePlan.profile.currentEmployees || 5;
    let timelineMonths = 6;
    if (activePlan.profile.timeline) {
      const match = activePlan.profile.timeline.match(/\d+/);
      if (match) timelineMonths = parseInt(match[0], 10);
    }

    const countryCodes = ['SG', 'AE', 'DE'];
    const revenue = activePlan.profile.annualRevenueUSD;
    const settled = await Promise.allSettled(
      countryCodes.map((code) =>
        apiService.predictMlReadiness({
          country: code,
          industry: activePlan.profile.industry,
          business_model: activePlan.profile.businessModel,
          team_size: teamSize,
          // Not provided → 0 (pre-revenue); the UI states this assumption below.
          annual_revenue: typeof revenue === 'number' && revenue >= 0 ? revenue : 0,
          budget: budgetUSD,
          timeline_months: timelineMonths,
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


  return (
    <div>
      <div style={{ marginBottom: '20px' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '10px' }}>
          <div>
            <h1 style={{ fontSize: '24px', fontWeight: 800, color: 'var(--color-dark-navy)' }}>
              Side-by-Side Country Comparison Engine
            </h1>
            <p style={{ fontSize: '14px', color: 'var(--text-muted)' }}>
              Comprehensive side-by-side metric comparison combining ARGUS expansion model fits with real-world World Bank macroeconomic benchmarks.
            </p>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '6px',
                fontSize: '11px',
                fontWeight: 700,
                padding: '6px 12px',
                backgroundColor: '#eff6ff',
                color: 'var(--color-primary-blue)',
                borderRadius: '6px',
                border: '1px solid #bfdbfe',
              }}
            >
              <Globe size={14} />
              <span>World Bank Indicators Integrated</span>
            </div>

            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '6px',
                fontSize: '11px',
                fontWeight: 700,
                padding: '6px 12px',
                backgroundColor: '#f5f3ff',
                color: '#6d28d9',
                borderRadius: '6px',
                border: '1px solid #ddd6fe',
              }}
            >
              <Brain size={14} />
              <span>ML Surrogate Regressor Active</span>
            </div>
          </div>
        </div>
      </div>

      {/* Methodological Disclosure Alert */}
      <div
        style={{
          padding: '12px 16px',
          borderRadius: '8px',
          backgroundColor: '#f8fafc',
          border: '1px solid #e2e8f0',
          marginBottom: '16px',
          display: 'flex',
          alignItems: 'flex-start',
          gap: '12px',
        }}
      >
        <Sparkles size={18} style={{ color: '#6d28d9', flexShrink: 0, marginTop: '2px' }} />
        <div style={{ fontSize: '12px', color: '#475569', lineHeight: 1.5 }}>
          <strong style={{ color: '#1e293b' }}>Dual Scoring Architecture:</strong> ARGUS computes both an exact{' '}
          <strong>Rule-Based Readiness Score</strong> (derived from statutory parameters and cost formulas) and an{' '}
          <strong>ML-Predicted Surrogate Score</strong> (trained via HistGradientBoostingRegressor on 15 macroeconomic & firmographic attributes). The ML model approximates the deterministic engine to provide continuous sensitivity and fast multi-factor scoring.
        </div>
      </div>

      {economicError && (
        <div
          style={{
            padding: '12px 16px',
            borderRadius: '6px',
            backgroundColor: '#fffbeb',
            border: '1px solid #fde68a',
            color: '#92400e',
            fontSize: '12px',
            marginBottom: '16px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: '12px',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <Info size={16} style={{ flexShrink: 0 }} />
            <span>{economicError}</span>
          </div>
          <button
            onClick={() => loadEconomicComparison()}
            style={{
              padding: '4px 10px',
              fontSize: '11px',
              fontWeight: 700,
              backgroundColor: '#ffffff',
              border: '1px solid #d97706',
              color: '#b45309',
              borderRadius: '4px',
              cursor: 'pointer',
              flexShrink: 0,
            }}
          >
            Retry Live Data
          </button>
        </div>
      )}

      {mlError && (
        <div
          style={{
            padding: '10px 14px',
            borderRadius: '6px',
            backgroundColor: '#fef2f2',
            border: '1px solid #fecaca',
            color: '#991b1b',
            fontSize: '12px',
            marginBottom: '16px',
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
          }}
        >
          <AlertTriangle size={16} />
          <span>{mlError}</span>
        </div>
      )}

      <div className="argus-card" style={{ overflowX: 'auto', backgroundColor: '#FFFFFF', padding: '0px' }}>
        <table className="argus-table">
          <thead>
            <tr>
              <th style={{ minWidth: '190px' }}>Metric / Destination</th>
              {countries.map((c) => {
                const isTop = c.code === topCode;
                return (
                  <th
                    key={c.code}
                    style={{
                      minWidth: '200px',
                      backgroundColor: isTop ? 'rgba(0, 62, 143, 0.08)' : '#F8FAFC',
                      borderBottom: isTop ? '2px solid var(--color-primary-blue)' : '1px solid var(--border-color)',
                    }}
                  >
                    <div className="flex-gap-2" style={{ marginBottom: '4px' }}>
                      <span style={{ fontSize: '20px' }}>{c.flag}</span>
                      <span style={{ fontSize: '15px', color: 'var(--color-dark-navy)', fontWeight: 800 }}>{c.name}</span>
                    </div>
                    {isTop && (
                      <span className="tag-chip" style={{ backgroundColor: 'var(--color-primary-blue)', color: '#ffffff', fontSize: '10px' }}>
                        TOP FIT FOR {activePlan.profile.industry.toUpperCase()}
                      </span>
                    )}
                  </th>
                );
              })}
            </tr>
          </thead>

          <tbody>
            {/* Section: ARGUS Expansion Metrics */}
            <tr style={{ backgroundColor: '#f1f5f9' }}>
              <td colSpan={countries.length + 1} style={{ fontSize: '11px', fontWeight: 800, color: 'var(--color-dark-navy)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
                ARGUS STRATEGIC FIT & READINESS SCORING
              </td>
            </tr>

            {/* 1. Rule-Based Readiness Score Row */}
            <tr>
              <td>
                <div style={{ fontWeight: 800 }}>Rule-Based Readiness Score</div>
                <div style={{ fontSize: '10px', color: 'var(--text-muted)' }}>Deterministic 6-Pillar Formula (Teacher)</div>
              </td>
              {countries.map((c) => {
                const scoreObj = ScoringEngine.calculateCountryScore(activePlan, c);
                return (
                  <td key={c.code}>
                    <span className={`score-badge ${scoreObj.readinessScore >= 80 ? 'score-high' : 'score-medium'}`}>
                      {scoreObj.readinessScore} / 100
                    </span>
                  </td>
                );
              })}
            </tr>

            {/* 2. ML Predicted Readiness Score Row */}
            <tr style={{ backgroundColor: '#faf5ff' }}>
              <td>
                <div style={{ fontWeight: 800, color: '#6d28d9', display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <Brain size={14} />
                  <span>ML Predicted Readiness Score</span>
                </div>
                <div style={{ fontSize: '10px', color: '#7c3aed' }}>
                  Surrogate Regressor (v1.0.0)
                </div>
              </td>
              {countries.map((c) => {
                const pred = mlPredictions[c.code];
                if (isLoadingMl) {
                  return (
                    <td key={c.code} style={{ color: 'var(--text-muted)', fontSize: '12px' }}>
                      Computing ML inference...
                    </td>
                  );
                }
                if (!pred) {
                  return (
                    <td key={c.code} style={{ color: 'var(--text-muted)', fontSize: '12px' }}>
                      Surrogate estimate offline
                    </td>
                  );
                }

                const delta = pred.score_delta;
                const deltaColor = Math.abs(delta) < 2 ? '#16a34a' : delta > 0 ? '#2563eb' : '#d97706';

                return (
                  <td key={c.code}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                      <span
                        style={{
                          fontWeight: 800,
                          fontSize: '14px',
                          color: '#5b21b6',
                          backgroundColor: '#ede9fe',
                          padding: '4px 8px',
                          borderRadius: '6px',
                        }}
                      >
                        {pred.ml_readiness_score.toFixed(1)} / 100
                      </span>
                      <span
                        style={{
                          fontSize: '10px',
                          fontWeight: 700,
                          color: deltaColor,
                          backgroundColor: '#ffffff',
                          padding: '2px 6px',
                          borderRadius: '4px',
                          border: `1px solid ${deltaColor}40`,
                        }}
                        title={`Delta from rule-based score: ${delta > 0 ? '+' : ''}${delta.toFixed(2)} pts`}
                      >
                        Δ {delta > 0 ? '+' : ''}{delta.toFixed(1)} pts
                      </span>
                    </div>

                    {pred.data_quality_warnings && pred.data_quality_warnings.length > 0 && (
                      <div
                        style={{
                          marginTop: '4px',
                          fontSize: '9px',
                          color: '#b45309',
                          display: 'flex',
                          alignItems: 'center',
                          gap: '4px',
                        }}
                        title={pred.data_quality_warnings.join(' ')}
                      >
                        <AlertTriangle size={10} />
                        <span>Quality advisory</span>
                      </div>
                    )}
                  </td>
                );
              })}
            </tr>


            {/* Est 1st Year Cost */}
            <tr>
              <td><strong>Est. 1st Year Cost ({currency})</strong></td>
              {countries.map((c) => {
                const costs = CostCalculatorService.calculatePlanCosts(activePlan, c);
                const formatted = CurrencyService.format(
                  CurrencyService.convert(costs.firstYearTotalUSD, 'USD', currency),
                  currency,
                  true
                );
                return <td key={c.code} className="text-mono" style={{ fontWeight: 700 }}>{formatted}</td>;
              })}
            </tr>

            {/* Corporate Tax Rate */}
            <tr>
              <td><strong>Corporate Tax Rate</strong></td>
              {countries.map((c) => (
                <td key={c.code} style={{ fontWeight: 700, color: c.corporateTaxRate <= 17 ? 'var(--color-primary-blue)' : 'var(--text-primary)' }}>
                  {c.corporateTaxRate}%
                </td>
              ))}
            </tr>

            {/* Foreign Ownership */}
            <tr>
              <td><strong>Foreign Ownership</strong></td>
              {countries.map((c) => (
                <td key={c.code} style={{ fontSize: '12px' }}>{c.foreignOwnership}</td>
              ))}
            </tr>

            {/* Setup Complexity */}
            <tr>
              <td><strong>Business Setup Complexity</strong></td>
              {countries.map((c) => (
                <td key={c.code}>
                  <span className={`tag-chip ${c.businessSetupComplexity === 'Low' ? 'score-high' : ''}`}>
                    {c.businessSetupComplexity}
                  </span>
                </td>
              ))}
            </tr>

            {/* Talent Availability */}
            <tr>
              <td><strong>Talent Availability</strong></td>
              {countries.map((c) => (
                <td key={c.code} style={{ fontWeight: 700 }}>{c.talentAvailability}</td>
              ))}
            </tr>

            {/* Section: World Bank Macroeconomic Indicators */}
            <tr style={{ backgroundColor: '#f1f5f9' }}>
              <td colSpan={countries.length + 1} style={{ fontSize: '11px', fontWeight: 800, color: 'var(--color-primary-blue)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
                REAL WORLD BANK MACROECONOMIC INDICATORS
              </td>
            </tr>

            {/* GDP */}
            <tr>
              <td>
                <strong>Gross Domestic Product (GDP)</strong>
                <div style={{ fontSize: '10px', color: 'var(--text-muted)' }}>NY.GDP.MKTP.CD (Current USD)</div>
              </td>
              {countries.map((c) => {
                const prof = economicData[c.code];
                const item = prof?.indicators?.['gdp'];
                return (
                  <td key={c.code}>
                    {isLoadingEconomic ? (
                      <span style={{ color: 'var(--text-muted)', fontSize: '11px' }}>Loading...</span>
                    ) : (
                      <div>
                        <span className="text-mono" style={{ fontWeight: 800, fontSize: '13px', color: 'var(--color-dark-navy)' }}>
                          {item?.formatted_value || '—'}
                        </span>
                        {item?.year && (
                          <span style={{ fontSize: '10px', color: 'var(--text-muted)', display: 'block' }}>
                            Yr: {item.year}
                          </span>
                        )}
                      </div>
                    )}
                  </td>
                );
              })}
            </tr>

            {/* GDP Per Capita */}
            <tr>
              <td>
                <strong>GDP Per Capita</strong>
                <div style={{ fontSize: '10px', color: 'var(--text-muted)' }}>NY.GDP.PCAP.CD</div>
              </td>
              {countries.map((c) => {
                const prof = economicData[c.code];
                const item = prof?.indicators?.['gdp_per_capita'];
                return (
                  <td key={c.code}>
                    {isLoadingEconomic ? (
                      <span style={{ color: 'var(--text-muted)', fontSize: '11px' }}>Loading...</span>
                    ) : (
                      <div>
                        <span className="text-mono" style={{ fontWeight: 700, fontSize: '13px' }}>
                          {item?.formatted_value || '—'}
                        </span>
                        {item?.year && (
                          <span style={{ fontSize: '10px', color: 'var(--text-muted)', display: 'block' }}>
                            Yr: {item.year}
                          </span>
                        )}
                      </div>
                    )}
                  </td>
                );
              })}
            </tr>

            {/* Population */}
            <tr>
              <td>
                <strong>Total Population</strong>
                <div style={{ fontSize: '10px', color: 'var(--text-muted)' }}>SP.POP.TOTL</div>
              </td>
              {countries.map((c) => {
                const prof = economicData[c.code];
                const item = prof?.indicators?.['population'];
                return (
                  <td key={c.code}>
                    {isLoadingEconomic ? (
                      <span style={{ color: 'var(--text-muted)', fontSize: '11px' }}>Loading...</span>
                    ) : (
                      <div>
                        <span style={{ fontWeight: 700, fontSize: '13px' }}>
                          {item?.formatted_value || '—'}
                        </span>
                        {item?.year && (
                          <span style={{ fontSize: '10px', color: 'var(--text-muted)', display: 'block' }}>
                            Yr: {item.year}
                          </span>
                        )}
                      </div>
                    )}
                  </td>
                );
              })}
            </tr>

            {/* Population Growth */}
            <tr>
              <td>
                <strong>Population Growth Rate</strong>
                <div style={{ fontSize: '10px', color: 'var(--text-muted)' }}>SP.POP.GROW (Annual %)</div>
              </td>
              {countries.map((c) => {
                const prof = economicData[c.code];
                const item = prof?.indicators?.['population_growth'];
                return (
                  <td key={c.code}>
                    {isLoadingEconomic ? (
                      <span style={{ color: 'var(--text-muted)', fontSize: '11px' }}>Loading...</span>
                    ) : (
                      <span style={{ fontWeight: 600, fontSize: '12px' }}>
                        {item?.formatted_value || '—'}
                      </span>
                    )}
                  </td>
                );
              })}
            </tr>

            {/* Inflation */}
            <tr>
              <td>
                <strong>Inflation Rate (CPI %)</strong>
                <div style={{ fontSize: '10px', color: 'var(--text-muted)' }}>FP.CPI.TOTL.ZG</div>
              </td>
              {countries.map((c) => {
                const prof = economicData[c.code];
                const item = prof?.indicators?.['inflation'];
                return (
                  <td key={c.code}>
                    {isLoadingEconomic ? (
                      <span style={{ color: 'var(--text-muted)', fontSize: '11px' }}>Loading...</span>
                    ) : (
                      <span style={{ fontWeight: 600, fontSize: '12px' }}>
                        {item?.formatted_value || '—'}
                      </span>
                    )}
                  </td>
                );
              })}
            </tr>

            {/* Section: Legal & Regulatory Framework */}
            <tr style={{ backgroundColor: '#f1f5f9' }}>
              <td colSpan={countries.length + 1} style={{ fontSize: '11px', fontWeight: 800, color: 'var(--color-dark-navy)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
                REGULATORY & PRIVACY FRAMEWORK
              </td>
            </tr>

            {/* Banking Setup Ease */}
            <tr>
              <td><strong>Banking Account Setup</strong></td>
              {countries.map((c) => (
                <td key={c.code}>{c.bankingEase}</td>
              ))}
            </tr>

            {/* Data Protection Law */}
            <tr>
              <td><strong>Data Privacy Regulation</strong></td>
              {countries.map((c) => (
                <td key={c.code} style={{ fontSize: '12px' }}>{c.dataPrivacy.lawName}</td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>

      {/* Attribution Footer */}
      <div style={{ marginTop: '12px', fontSize: '11px', color: 'var(--text-muted)', display: 'flex', alignItems: 'center', gap: '6px' }}>
        <Info size={13} />
        <span>
          Macroeconomic indicators sourced dynamically from the <strong>World Bank Development Indicators API</strong>.
          Values reflect latest official reported census years. All exchange rates normalized via European Central Bank reference benchmarks.
        </span>
      </div>
    </div>
  );
};
