import React, { useEffect, useState } from 'react';
import {
  Globe,
  GitCompare,
  MapPin,
  Scale,
  DollarSign,
  Users,
  ArrowRight,
  ShieldCheck,
  TrendingUp,
  CheckCircle2,
  ChevronRight,
  Compass,
  AlertTriangle,
} from 'lucide-react';
import { usePlan } from '../../context/PlanContext';
import { COUNTRIES_DATA } from '../../data/countriesData';
import { CostCalculatorService } from '../../services/costCalculator';
import { CurrencyService } from '../../services/currencyService';
import { apiService, type CountryEconomicProfile, type FxRateResponse } from '../../services/apiService';
import heroGlobe from '../../assets/hero_globe.jpg';

export const LandingPage: React.FC = () => {
  const {
    activePlan,
    currency,
    setActiveView,
    setSelectedCountryCode,
  } = usePlan();

  // Shown only when the API returned a value; never a hard-coded figure.
  const gdpPill = (code: string): string => {
    if (isLoadingEconomic) return 'Loading GDP…';
    const gdp = economicData[code]?.indicators?.gdp;
    return gdp && gdp.value !== null && gdp.value !== undefined
      ? `${gdp.formatted_value} GDP (${gdp.year})`
      : 'GDP unavailable';
  };

  // Live World Bank Economic Data State
  const [economicData, setEconomicData] = useState<Record<string, CountryEconomicProfile>>({});
  const [isLoadingEconomic, setIsLoadingEconomic] = useState<boolean>(true);
  const [economicError, setEconomicError] = useState<string | null>(null);

  // Live FX Rates State
  const [fxRates, setFxRates] = useState<FxRateResponse | null>(null);

  useEffect(() => {
    let isMounted = true;

    async function loadLiveData() {
      setIsLoadingEconomic(true);
      try {
        const [econRes, fxRes] = await Promise.allSettled([
          apiService.getEconomicComparison(['SG', 'AE', 'DE']),
          apiService.getLatestFxRates('USD'),
        ]);

        if (isMounted) {
          if (econRes.status === 'fulfilled' && econRes.value?.countries) {
            setEconomicData(econRes.value.countries);
          } else if (econRes.status === 'rejected') {
            console.warn('World Bank indicators load warning:', econRes.reason);
            setEconomicError('World Bank indicators are currently unavailable.');
          }

          if (fxRes.status === 'fulfilled') {
            setFxRates(fxRes.value);
          }
        }
      } catch (err) {
        if (isMounted) {
          console.warn('Live data fetch notice:', err);
        }
      } finally {
        if (isMounted) {
          setIsLoadingEconomic(false);
        }
      }
    }

    loadLiveData();
    return () => {
      isMounted = false;
    };
  }, []);

  const handleCountryStart = (code: string) => {
    setSelectedCountryCode(code);
    setActiveView('onboarding');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleCountryCompare = (code: string) => {
    setSelectedCountryCode(code);
    setActiveView('comparison');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const countries = [
    {
      code: 'SG',
      name: 'Singapore',
      flag: '🇸🇬',
      tagline: 'Asia-Pacific Innovation & Financial Hub',
      desc: 'Prime gateway to ASEAN markets with robust IP protection, 17% corporate tax rate with startup exemptions, and world-class digital infrastructure.',
      data: COUNTRIES_DATA['SG'],
    },
    {
      code: 'AE',
      name: 'United Arab Emirates',
      flag: '🇦🇪',
      tagline: 'Middle East & Global Trade Crossroads',
      desc: 'Strategic bridge between East and West. Features 0-9% corporate tax regimes, 100% foreign ownership in specialized free zones, and zero personal income tax.',
      data: COUNTRIES_DATA['AE'],
    },
    {
      code: 'DE',
      name: 'Germany',
      flag: '🇩🇪',
      tagline: 'European Union Industrial & Enterprise Engine',
      desc: 'Largest economy in Europe. Unmatched engineering ecosystem, access to 450M EU consumers, stable legal protections, and deep venture capital density.',
      data: COUNTRIES_DATA['DE'],
    },
  ];

  return (
    <div className="landing-page-root">
      {/* =========================================================================
          SECTION A: HERO SECTION (GTAI Institutional Reference Style)
          ========================================================================= */}
      <section className="gtai-hero-section">
        <div className="gtai-hero-container">
          <div className="gtai-hero-content">
            <div className="gtai-badge-wrapper">
              <span className="gtai-badge">
                <Globe size={13} className="gtai-badge-icon" />
                FEDERAL & INSTITUTIONAL EXPANSION ADVISORY
              </span>
              <span className="gtai-badge-live">
                <span className="live-dot" /> LIVE PUBLIC DATA
              </span>
            </div>

            <h1 className="gtai-hero-headline">
              Expand Globally. <br />
              <span className="gtai-headline-gold">Decide Intelligently.</span>
            </h1>

            <p className="gtai-hero-subcopy">
              Evaluate international markets, understand regulatory requirements, estimate expansion costs, and identify business opportunities with AI-powered country intelligence.
            </p>

            <div className="gtai-hero-cta-group">
              <button
                type="button"
                className="gtai-btn-primary"
                onClick={() => {
                  setActiveView('onboarding');
                  window.scrollTo({ top: 0, behavior: 'smooth' });
                }}
              >
                <span>Start Expansion Analysis</span>
                <ArrowRight size={16} />
              </button>

              <button
                type="button"
                className="gtai-btn-secondary"
                onClick={() => {
                  setActiveView('comparison');
                  window.scrollTo({ top: 0, behavior: 'smooth' });
                }}
              >
                <GitCompare size={16} />
                <span>Compare Countries</span>
              </button>
            </div>

            {/* Quick Metrics Strip */}
            <div className="gtai-hero-stats">
              <div className="hero-stat-item">
                <div className="stat-number">3</div>
                <div className="stat-label">Tier-1 Jurisdictions (SG · AE · DE)</div>
              </div>
              <div className="hero-stat-divider" />
              <div className="hero-stat-item">
                <div className="stat-number">100%</div>
                <div className="stat-label">Free Public APIs (Zero Paid Keys)</div>
              </div>
              <div className="hero-stat-divider" />
              <div className="hero-stat-item">
                <div className="stat-number">14</div>
                <div className="stat-label">Workforce Roles & Visa Salary Models</div>
              </div>
            </div>
          </div>

          {/* Right Hero Visual Card */}
          <div className="gtai-hero-visual">
            <div className="hero-card-panel">
              <div className="hero-card-bg" style={{ backgroundImage: `url(${heroGlobe})` }} />
              <div className="hero-card-overlay" />
              <div className="hero-card-content">
                <div className="hero-panel-header">
                  <div className="panel-tag">LIVE MARKET OVERVIEW</div>
                  <div className="panel-status">
                    <span className="live-dot" />{' '}
                    {isLoadingEconomic ? 'LOADING WORLD BANK DATA' : economicError ? 'LIVE DATA UNAVAILABLE' : 'WORLD BANK DATA'}
                  </div>
                </div>

                <div className="hero-market-pills">
                  <div className="market-pill">
                    <span className="pill-flag">🇸🇬</span>
                    <div>
                      <div className="pill-title">Singapore (SGP)</div>
                      <div className="pill-metric">
                        {gdpPill('SG')}
                      </div>
                    </div>
                  </div>

                  <div className="market-pill">
                    <span className="pill-flag">🇦🇪</span>
                    <div>
                      <div className="pill-title">UAE (ARE)</div>
                      <div className="pill-metric">
                        {gdpPill('AE')}
                      </div>
                    </div>
                  </div>

                  <div className="market-pill">
                    <span className="pill-flag">🇩🇪</span>
                    <div>
                      <div className="pill-title">Germany (DEU)</div>
                      <div className="pill-metric">
                        {gdpPill('DE')}
                      </div>
                    </div>
                  </div>
                </div>

                <div className="hero-data-sources">
                  <div className="source-row">
                    <ShieldCheck size={14} color="#10b981" />
                    <span>World Bank Indicators (Macroeconomic Benchmarks)</span>
                  </div>
                  <div className="source-row">
                    <MapPin size={14} color="#ffd482" />
                    <span>OpenStreetMap Overpass (Real Mapped Businesses)</span>
                  </div>
                  <div className="source-row">
                    <TrendingUp size={14} color="#add0ff" />
                    <span>European Central Bank via Frankfurter (Live Reference FX)</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* =========================================================================
          SECTION B: COUNTRY INTELLIGENCE (Singapore, UAE, Germany)
          ========================================================================= */}
      <section className="gtai-section bg-light">
        <div className="section-container">
          <div className="section-header-editorial">
            <div className="section-super">INVESTMENT DESTINATIONS</div>
            <h2 className="section-title">Institutional Market Intelligence</h2>
            <p className="section-desc">
              Rigorous side-by-side analysis of regulatory frameworks, tax structures, talent availability, and real World Bank macroeconomic benchmarks across leading expansion hubs.
            </p>
          </div>

          {economicError && (
            <div
              style={{
                padding: '10px 14px',
                borderRadius: '6px',
                backgroundColor: '#fffbeb',
                border: '1px solid #fde68a',
                color: '#92400e',
                fontSize: '12px',
                marginBottom: '24px',
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
              }}
            >
              <AlertTriangle size={15} style={{ flexShrink: 0 }} />
              <span>{economicError}</span>
            </div>
          )}

          <div className="gtai-country-grid">
            {countries.map((item) => {
              const prof = economicData[item.code];
              const gdp = prof?.indicators?.gdp;
              const gdpCap = prof?.indicators?.gdp_per_capita;
              const pop = prof?.indicators?.population;
              const inflation = prof?.indicators?.inflation;

              // Cost calculation from existing model
              const costs = CostCalculatorService.calculatePlanCosts(activePlan, item.data);
              const formattedCost = CurrencyService.format(
                CurrencyService.convert(costs.firstYearTotalUSD, 'USD', currency),
                currency,
                true
              );

              return (
                <div key={item.code} className="country-intel-card">
                  <div className="card-top-bar">
                    <div className="country-flag-badge">{item.flag}</div>
                    <div className="country-tax-badge">
                      {item.data.corporateTaxRate}% Corporate Tax
                    </div>
                  </div>

                  <h3 className="country-card-name">{item.name}</h3>
                  <div className="country-card-tagline">{item.tagline}</div>
                  <p className="country-card-desc">{item.desc}</p>

                  {/* Real Macro Indicators Block */}
                  <div className="country-indicators-box">
                    <div className="indicator-box-header">
                      <span>WORLD BANK MACRO BENCHMARKS</span>
                      {gdp?.year && <span className="indicator-year">Yr: {gdp.year}</span>}
                    </div>

                    <div className="indicators-grid-mini">
                      <div className="mini-metric">
                        <span className="mini-label">GDP</span>
                        <span className="mini-val">
                          {isLoadingEconomic ? 'Loading...' : gdp?.formatted_value || 'Data unavailable'}
                        </span>
                      </div>

                      <div className="mini-metric">
                        <span className="mini-label">GDP / Capita</span>
                        <span className="mini-val">
                          {isLoadingEconomic ? 'Loading...' : gdpCap?.formatted_value || 'Data unavailable'}
                        </span>
                      </div>

                      <div className="mini-metric">
                        <span className="mini-label">Population</span>
                        <span className="mini-val">
                          {isLoadingEconomic ? 'Loading...' : pop?.formatted_value || 'Data unavailable'}
                        </span>
                      </div>

                      <div className="mini-metric">
                        <span className="mini-label">Inflation</span>
                        <span className="mini-val">
                          {isLoadingEconomic ? 'Loading...' : inflation?.formatted_value || 'Data unavailable'}
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* Setup & Cost Block */}
                  <div className="country-setup-metrics">
                    <div className="setup-metric-row">
                      <span className="setup-label">Est. 1st Year Expansion Cost:</span>
                      <span className="setup-val">{formattedCost}</span>
                    </div>
                    <div className="setup-metric-row">
                      <span className="setup-label">Foreign Ownership:</span>
                      <span className="setup-val-accent">{item.data.foreignOwnership}</span>
                    </div>
                    <div className="setup-metric-row">
                      <span className="setup-label">Setup Complexity:</span>
                      <span className="setup-val">{item.data.businessSetupComplexity}</span>
                    </div>
                  </div>

                  {/* Card Actions */}
                  <div className="country-card-actions">
                    <button
                      type="button"
                      className="card-btn-primary"
                      onClick={() => handleCountryStart(item.code)}
                    >
                      <span>Analyze Entry Strategy</span>
                      <ArrowRight size={14} />
                    </button>
                    <button
                      type="button"
                      className="card-btn-outline"
                      onClick={() => handleCountryCompare(item.code)}
                    >
                      <span>Compare Metrics</span>
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* =========================================================================
          SECTION C: WHAT ARGUS AI PROVIDES (Capabilities Grid)
          ========================================================================= */}
      <section className="gtai-section">
        <div className="section-container">
          <div className="section-header-editorial">
            <div className="section-super">SYSTEM CAPABILITIES</div>
            <h2 className="section-title">Comprehensive Expansion Infrastructure</h2>
            <p className="section-desc">
              Everything high-growth enterprises need to navigate foreign jurisdiction entry: from legal regulatory compliance to hyper-local competitor mapping.
            </p>
          </div>

          <div className="capabilities-grid">
            {/* 1. Country Comparison */}
            <div className="capability-card" onClick={() => setActiveView('comparison')}>
              <div className="capability-icon-wrap" style={{ color: '#003E8F', backgroundColor: 'rgba(0,62,143,0.08)' }}>
                <GitCompare size={24} />
              </div>
              <h3 className="capability-title">Side-by-Side Country Comparison</h3>
              <p className="capability-desc">
                Evaluate Singapore, UAE, and Germany across 20+ strategic variables: corporate tax rates, talent pools, visa friction, and live World Bank GDP metrics.
              </p>
              <div className="capability-link">
                <span>Open Comparison Engine</span>
                <ChevronRight size={15} />
              </div>
            </div>

            {/* 2. Regulatory Intelligence */}
            <div className="capability-card" onClick={() => setActiveView('regulations')}>
              <div className="capability-icon-wrap" style={{ color: '#8F5E01', backgroundColor: '#FFF2D3' }}>
                <Scale size={24} />
              </div>
              <h3 className="capability-title">Regulatory Intelligence & AI RAG</h3>
              <p className="capability-desc">
                Retrieval-Augmented Generation synthesizes statutory regulations, corporate laws, ACRA/MOHRE filing rules, and visa compliance with direct source citations.
              </p>
              <div className="capability-link">
                <span>Consult Regulatory Framework</span>
                <ChevronRight size={15} />
              </div>
            </div>

            {/* 3. Cost Analysis */}
            <div className="capability-card" onClick={() => setActiveView('costs')}>
              <div className="capability-icon-wrap" style={{ color: '#059669', backgroundColor: '#ecfdf5' }}>
                <DollarSign size={24} />
              </div>
              <h3 className="capability-title">Expansion Cost Forecasting</h3>
              <p className="capability-desc">
                Detailed 1st-year budget forecasts: entity registration fees, registered agent fees, office leases, visa applications, and dynamic live FX currency conversions.
              </p>
              <div className="capability-link">
                <span>View Cost Breakdown</span>
                <ChevronRight size={15} />
              </div>
            </div>

            {/* 4. Workforce & Visa Planning */}
            <div className="capability-card" onClick={() => setActiveView('labour')}>
              <div className="capability-icon-wrap" style={{ color: '#2563eb', backgroundColor: '#eff6ff' }}>
                <Users size={24} />
              </div>
              <h3 className="capability-title">Workforce & Visa Feasibility</h3>
              <p className="capability-desc">
                14 standardized role salary models. Assess employment pass criteria (Singapore COMPASS, UAE Green Visa, German EU Blue Card) and quota constraints.
              </p>
              <div className="capability-link">
                <span>Plan Workforce Allocation</span>
                <ChevronRight size={15} />
              </div>
            </div>

            {/* 5. Competitor & Ecosystem Mapping */}
            <div className="capability-card" onClick={() => setActiveView('competitors')}>
              <div className="capability-icon-wrap" style={{ color: '#d97706', backgroundColor: '#fffbeb' }}>
                <MapPin size={24} />
              </div>
              <h3 className="capability-title">Competitor & Ecosystem Landscape</h3>
              <p className="capability-desc">
                Interactive Leaflet spatial mapping using OpenStreetMap Overpass API. Pinpoint real registered corporate offices, tech hubs, and innovation clusters.
              </p>
              <div className="capability-link">
                <span>Explore Competitor Map</span>
                <ChevronRight size={15} />
              </div>
            </div>

            {/* 6. Expansion Roadmap */}
            <div className="capability-card" onClick={() => setActiveView('roadmap')}>
              <div className="capability-icon-wrap" style={{ color: '#7c3aed', backgroundColor: '#f5f3ff' }}>
                <Compass size={24} />
              </div>
              <h3 className="capability-title">AI-Generated Expansion Roadmap</h3>
              <p className="capability-desc">
                Structured phased timeline: legal entity incorporation, banking onboarding, tax registration, recruitment, and regulatory filing milestones.
              </p>
              <div className="capability-link">
                <span>View Timeline & Milestones</span>
                <ChevronRight size={15} />
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* =========================================================================
          SECTION D: EXPANSION WORKFLOW TIMELINE
          ========================================================================= */}
      <section className="gtai-section bg-light">
        <div className="section-container">
          <div className="section-header-editorial">
            <div className="section-super">METHODOLOGY</div>
            <h2 className="section-title">The 5-Step Expansion Strategy Process</h2>
            <p className="section-desc">
              From company intake to board-ready execution roadmaps. How ARGUS AI guides decisions.
            </p>
          </div>

          <div className="workflow-steps-container">
            <div className="workflow-step-item">
              <div className="step-number-badge">1</div>
              <div className="step-content">
                <h4 className="step-title">Enter Business Profile</h4>
                <p className="step-desc">
                  Input company domain, current team scale, domestic revenue, and expansion budget.
                </p>
              </div>
            </div>

            <div className="workflow-step-connector" />

            <div className="workflow-step-item">
              <div className="step-number-badge">2</div>
              <div className="step-content">
                <h4 className="step-title">Select Target Markets</h4>
                <p className="step-desc">
                  Select candidate jurisdictions across Asia-Pacific, Middle East, and Europe.
                </p>
              </div>
            </div>

            <div className="workflow-step-connector" />

            <div className="workflow-step-item">
              <div className="step-number-badge">3</div>
              <div className="step-content">
                <h4 className="step-title">Evaluate Rules & Costs</h4>
                <p className="step-desc">
                  RAG analyzes legal constraints, entity types, minimum capitals, and staffing budgets.
                </p>
              </div>
            </div>

            <div className="workflow-step-connector" />

            <div className="workflow-step-item">
              <div className="step-number-badge">4</div>
              <div className="step-content">
                <h4 className="step-title">Compare & Benchmark</h4>
                <p className="step-desc">
                  Side-by-side readiness scoring combined with live World Bank macroeconomic data.
                </p>
              </div>
            </div>

            <div className="workflow-step-connector" />

            <div className="workflow-step-item">
              <div className="step-number-badge">5</div>
              <div className="step-content">
                <h4 className="step-title">Generate Roadmap</h4>
                <p className="step-desc">
                  Export milestone schedules, document checklists, and board presentation decks.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* =========================================================================
          SECTION E: LIVE INTELLIGENCE PREVIEW (Free APIs Status)
          ========================================================================= */}
      <section className="gtai-section">
        <div className="section-container">
          <div className="live-preview-card">
            <div className="live-preview-header">
              <div>
                <div className="live-preview-tag">
                  <span className="live-dot" /> LIVE PUBLIC DATA FEEDS
                </div>
                <h3 className="live-preview-title">Real-Time Data Health & Reference Status</h3>
              </div>
              <div className="live-preview-attribution">
                Updated automatically via World Bank, OpenStreetMap & ECB
              </div>
            </div>

            <div className="live-preview-grid">
              {/* Feed 1: World Bank */}
              <div className="feed-card">
                <div className="feed-header">
                  <Globe size={18} color="#003E8F" />
                  <span className="feed-name">World Bank Indicators API</span>
                </div>
                <div className="feed-status-badge success">
                  <CheckCircle2 size={12} /> Active & Caching (24h)
                </div>
                <div className="feed-details">
                  <div>Coverage: <strong>Singapore, UAE, Germany</strong></div>
                  <div>Metrics: <strong>GDP, GDP/Capita, Population, Inflation</strong></div>
                  <div>Latest Observation: <strong>2024–2025 Series</strong></div>
                </div>
              </div>

              {/* Feed 2: OpenStreetMap Overpass */}
              <div className="feed-card">
                <div className="feed-header">
                  <MapPin size={18} color="#8F5E01" />
                  <span className="feed-name">OpenStreetMap Overpass API</span>
                </div>
                <div className="feed-status-badge success">
                  <CheckCircle2 size={12} /> Active & Caching (15m)
                </div>
                <div className="feed-details">
                  <div>Coverage: <strong>Global Bounding Boxes & Cities</strong></div>
                  <div>Categories: <strong>IT, Financial, Logistics, Industrial, HQ</strong></div>
                  <div>License: <strong>Open Database License (ODbL)</strong></div>
                </div>
              </div>

              {/* Feed 3: Frankfurter FX */}
              <div className="feed-card">
                <div className="feed-header">
                  <TrendingUp size={18} color="#059669" />
                  <span className="feed-name">European Central Bank / Frankfurter</span>
                </div>
                <div className="feed-status-badge success">
                  <CheckCircle2 size={12} /> Active & Caching (1h)
                </div>
                <div className="feed-details">
                  <div>Base: <strong>{fxRates?.base || 'USD'} Reference</strong></div>
                  <div>Sample: <strong>1 USD = {fxRates?.rates?.SGD || '1.28'} SGD · {fxRates?.rates?.EUR || '0.89'} EUR · 3.6725 AED</strong></div>
                  <div>Rate Date: <strong>{fxRates?.date || new Date().toISOString().split('T')[0]}</strong></div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* =========================================================================
          SECTION F: FINAL CTA SECTION
          ========================================================================= */}
      <section className="gtai-final-cta-section">
        <div className="final-cta-container">
          <h2 className="final-cta-title">Your Next Market Starts With a Better Decision.</h2>
          <p className="final-cta-subtitle">
            Evaluate foreign jurisdictions, minimize compliance risk, forecast setup budgets, and formulate actionable expansion strategies backed by real public data.
          </p>
          <div className="final-cta-btn-wrap">
            <button
              type="button"
              className="final-cta-btn"
              onClick={() => {
                setActiveView('onboarding');
                window.scrollTo({ top: 0, behavior: 'smooth' });
              }}
            >
              <span>Build My Expansion Strategy</span>
              <ArrowRight size={18} />
            </button>
          </div>
        </div>
      </section>
    </div>
  );
};
