import React from 'react';
import { ShieldCheck, Scale, ArrowUpRight } from 'lucide-react';
import { usePlan } from '../../context/PlanContext';

export const GlobalFooter: React.FC = () => {
  const { setActiveView, setSelectedCountryCode } = usePlan();

  const handleCountryNav = (code: string) => {
    setSelectedCountryCode(code);
    setActiveView('comparison');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleViewNav = (viewId: string) => {
    setActiveView(viewId);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  return (
    <footer className="global-footer">
      <div className="footer-top-container">
        {/* Brand & Mission */}
        <div className="footer-col-brand">
          <div className="footer-brand-title">
            ARGUS <span className="footer-brand-ai">AI</span>
          </div>
          <p className="footer-brand-desc">
            Global Expansion Intelligence & Regulatory Advisory System. Combining macroeconomic benchmarking, spatial competitor analysis, and AI-powered regulatory synthesis for international market entry.
          </p>
          <div className="footer-trust-badge">
            <ShieldCheck size={16} color="#10b981" />
            <span>100% Free Public APIs · Zero Mandated API Keys · Institutional Grade</span>
          </div>
        </div>

        {/* Column 1: Core Intelligence Modules */}
        <div className="footer-col">
          <h4 className="footer-col-heading">INTELLIGENCE PLATFORM</h4>
          <ul className="footer-links">
            <li>
              <button type="button" onClick={() => handleViewNav('landing')}>
                Home & Overview
              </button>
            </li>
            <li>
              <button type="button" onClick={() => handleViewNav('overview')}>
                Expansion Analysis
              </button>
            </li>
            <li>
              <button type="button" onClick={() => handleViewNav('comparison')}>
                Side-by-Side Country Comparison
              </button>
            </li>
            <li>
              <button type="button" onClick={() => handleViewNav('competitors')}>
                Competitor & Ecosystem Landscape
              </button>
            </li>
            <li>
              <button type="button" onClick={() => handleViewNav('regulations')}>
                Regulatory Intelligence & RAG
              </button>
            </li>
            <li>
              <button type="button" onClick={() => handleViewNav('costs')}>
                1st-Year Expansion Cost Forecast
              </button>
            </li>
          </ul>
        </div>

        {/* Column 2: Supported Jurisdictions */}
        <div className="footer-col">
          <h4 className="footer-col-heading">EXPANSION DESTINATIONS</h4>
          <ul className="footer-links">
            <li>
              <button type="button" onClick={() => handleCountryNav('SG')}>
                <span>🇸🇬 Singapore (APAC Tech Hub)</span>
              </button>
            </li>
            <li>
              <button type="button" onClick={() => handleCountryNav('AE')}>
                <span>🇦🇪 United Arab Emirates (MENA Gateway)</span>
              </button>
            </li>
            <li>
              <button type="button" onClick={() => handleCountryNav('DE')}>
                <span>🇩🇪 Germany (EU Industrial Core)</span>
              </button>
            </li>
            <li>
              <button type="button" onClick={() => handleViewNav('explorer')}>
                <span>Global Country Explorer</span>
              </button>
            </li>
            <li>
              <button type="button" onClick={() => handleViewNav('roadmap')}>
                <span>Execution Timeline & Milestones</span>
              </button>
            </li>
          </ul>
        </div>

        {/* Column 3: Data Sources & Attribution */}
        <div className="footer-col">
          <h4 className="footer-col-heading">PUBLIC DATA PROVIDERS</h4>
          <ul className="footer-links">
            <li>
              <a href="https://data.worldbank.org/" target="_blank" rel="noopener noreferrer">
                World Bank Indicators API <ArrowUpRight size={12} />
              </a>
            </li>
            <li>
              <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">
                OpenStreetMap Contributors (ODbL) <ArrowUpRight size={12} />
              </a>
            </li>
            <li>
              <a href="https://www.frankfurter.app/" target="_blank" rel="noopener noreferrer">
                European Central Bank (Frankfurter) <ArrowUpRight size={12} />
              </a>
            </li>
            <li>
              <a href="https://www.centralbank.ae/" target="_blank" rel="noopener noreferrer">
                CBUAE Peg Reference (AED / USD) <ArrowUpRight size={12} />
              </a>
            </li>
          </ul>
        </div>
      </div>

      {/* Institutional Legal Disclaimer Banner */}
      <div className="footer-disclaimer-wrapper">
        <div className="footer-disclaimer-content">
          <div className="footer-disclaimer-icon">
            <Scale size={18} />
          </div>
          <p className="footer-disclaimer-text">
            <strong>Institutional Decision-Support Notice:</strong> ARGUS AI provides automated macroeconomic evaluations, spatial competitor estimations, and regulatory document summaries for preliminary planning and strategic assessment. It is not an accredited legal, audit, corporate secretary, or tax filing service. Business decisions should be verified with licensed local counsel and registered tax professionals in each respective jurisdiction.
          </p>
        </div>
      </div>

      {/* Bottom Copyright & Status */}
      <div className="footer-bottom-bar">
        <div className="footer-bottom-container">
          <div className="footer-copyright">
            © {new Date().getFullYear()} ARGUS AI Global Expansion Advisor. All rights reserved.
          </div>
          <div className="footer-status-pill">
            <span className="footer-status-dot" />
            <span>Open Data Network Operational</span>
          </div>
        </div>
      </div>
    </footer>
  );
};
