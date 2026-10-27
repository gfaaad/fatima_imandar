import React, { useState } from 'react';
import {
  Compass,
  GitCompare,
  DollarSign,
  Scale,
  MapPin,
  FolderOpen,
  Sparkles,
  ShieldCheck,
  Menu,
  X,
  ChevronDown,
  Building2,
  Users,
  Sliders,
  TrendingUp,
  FileText,
  User,
  SlidersHorizontal,
  Home,
} from 'lucide-react';
import { usePlan } from '../../context/PlanContext';
import type { CurrencyCode } from '../../types';
import { SUPPORTED_CURRENCIES } from '../../data/countriesData';

export const GlobalNavbar: React.FC = () => {
  const {
    activeView,
    setActiveView,
    currency,
    setCurrency,
    activePlan,
    setIsAssistantOpen,
    setIsSourcesOpen,
    setIsSavedPlansOpen,
  } = usePlan();

  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [toolsDropdownOpen, setToolsDropdownOpen] = useState(false);

  const mainNavItems = [
    { id: 'landing', label: 'Home', icon: Home },
    { id: 'overview', label: 'Expansion Analysis', icon: Compass },
    { id: 'comparison', label: 'Country Comparison', icon: GitCompare },
    { id: 'competitors', label: 'Competitor Landscape', icon: MapPin },
    { id: 'regulations', label: 'Regulatory Intelligence', icon: Scale },
    { id: 'costs', label: 'Cost Analysis', icon: DollarSign },
  ];

  const secondaryNavItems = [
    { id: 'labour', label: 'Workforce & Visa Feasibility', icon: Users },
    { id: 'tax', label: 'Tax & Corporate Structuring', icon: Building2 },
    { id: 'factors', label: 'Strategic Factor Weighting', icon: SlidersHorizontal },
    { id: 'market', label: 'Market & Macro Intelligence', icon: TrendingUp },
    { id: 'simulator', label: 'Scenario Simulator', icon: Sliders },
    { id: 'roadmap', label: 'Expansion Roadmap', icon: MapPin },
    { id: 'reports', label: 'Executive Reports', icon: FileText },
  ];

  const handleNavClick = (viewId: string) => {
    setActiveView(viewId);
    setMobileMenuOpen(false);
    setToolsDropdownOpen(false);
  };

  const isSecondaryActive = secondaryNavItems.some((item) => item.id === activeView);

  return (
    <header className="global-navbar">
      {/* Top Banner / Attribution strip for institutional trust */}
      <div className="navbar-top-strip">
        <div className="navbar-strip-content">
          <div className="flex-gap-2">
            <span className="live-pulse-dot" />
            <span className="strip-text">
              Institutional Decision Support · Free Real Public APIs: <strong>OpenStreetMap</strong> (Businesses) · <strong>World Bank</strong> (Macro) · <strong>European Central Bank</strong> (FX)
            </span>
          </div>
          <div className="strip-right">
            <button
              type="button"
              className="strip-btn"
              onClick={() => setIsSourcesOpen(true)}
              title="Verified Data Sources & Methodology"
            >
              <ShieldCheck size={12} color="#10b981" />
              <span>Data Sources & Trust</span>
            </button>
            <span className="strip-divider">|</span>
            <span className="strip-text">Active Plan: <strong>{activePlan.name}</strong></span>
          </div>
        </div>
      </div>

      {/* Main Horizontal Navbar */}
      <div className="navbar-main">
        <div className="navbar-container">
          {/* Left: Brand Identity */}
          <div className="navbar-brand" onClick={() => handleNavClick('landing')} style={{ cursor: 'pointer' }}>
            <div className="brand-crest">
              <span className="brand-crest-letter">A</span>
              <span className="brand-crest-accent" />
            </div>
            <div className="brand-text">
              <div className="brand-title">
                ARGUS <span className="brand-ai">AI</span>
              </div>
              <div className="brand-tagline">Global Expansion Intelligence</div>
            </div>
          </div>

          {/* Center: Desktop Navigation Links */}
          <nav className="navbar-links" aria-label="Main Navigation">
            {mainNavItems.map((item) => {
              const Icon = item.icon;
              const isActive = activeView === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  className={`nav-link-btn ${isActive ? 'active' : ''}`}
                  onClick={() => handleNavClick(item.id)}
                >
                  <Icon size={15} className="nav-link-icon" />
                  <span>{item.label}</span>
                  {isActive && <span className="nav-active-indicator" />}
                </button>
              );
            })}

            {/* More Analysis Tools Dropdown */}
            <div className="nav-dropdown-wrapper">
              <button
                type="button"
                className={`nav-link-btn ${isSecondaryActive ? 'active' : ''}`}
                onClick={() => setToolsDropdownOpen(!toolsDropdownOpen)}
              >
                <span>Modules</span>
                <ChevronDown size={14} style={{ transform: toolsDropdownOpen ? 'rotate(180deg)' : 'none', transition: 'transform 0.2s' }} />
                {isSecondaryActive && <span className="nav-active-indicator" />}
              </button>

              {toolsDropdownOpen && (
                <div className="nav-dropdown-menu">
                  <div className="dropdown-section-header">SPECIALIZED EXPANSION MODULES</div>
                  {secondaryNavItems.map((item) => {
                    const Icon = item.icon;
                    const isActive = activeView === item.id;
                    return (
                      <button
                        key={item.id}
                        type="button"
                        className={`dropdown-item ${isActive ? 'active' : ''}`}
                        onClick={() => handleNavClick(item.id)}
                      >
                        <Icon size={14} className="dropdown-icon" />
                        <span>{item.label}</span>
                      </button>
                    );
                  })}
                </div>
              )}
            </div>

            {/* Saved Plans trigger */}
            <button
              type="button"
              className="nav-link-btn"
              onClick={() => setIsSavedPlansOpen(true)}
            >
              <FolderOpen size={15} className="nav-link-icon" />
              <span>Saved Plans</span>
            </button>
          </nav>

          {/* Right: Actions, Currency, Advisor, User */}
          <div className="navbar-actions">
            {/* Currency Selector */}
            <div className="nav-currency-selector">
              <select
                value={currency}
                onChange={(e) => setCurrency(e.target.value as CurrencyCode)}
                className="currency-select"
                aria-label="Select Planning Currency"
              >
                {Object.values(SUPPORTED_CURRENCIES).map((c) => (
                  <option key={c.code} value={c.code}>
                    {c.symbol} {c.code}
                  </option>
                ))}
              </select>
            </div>

            {/* AI Advisor Assistant Button */}
            <button
              type="button"
              className="btn-advisor"
              onClick={() => setIsAssistantOpen(true)}
              title="Open ARGUS AI Regulatory Assistant"
            >
              <Sparkles size={14} />
              <span className="btn-advisor-text">AI Advisor</span>
            </button>

            {/* User Profile Emblem */}
            <div className="nav-profile-emblem" title="Signed in as Administrator">
              <User size={15} />
            </div>

            {/* Mobile Hamburger Menu Toggle */}
            <button
              type="button"
              className="mobile-hamburger-btn"
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              aria-label="Toggle Navigation Menu"
            >
              {mobileMenuOpen ? <X size={22} /> : <Menu size={22} />}
            </button>
          </div>
        </div>
      </div>

      {/* Mobile Drawer Menu */}
      {mobileMenuOpen && (
        <div className="mobile-nav-drawer">
          <div className="mobile-nav-section">
            <div className="mobile-section-title">PRIMARY NAVIGATION</div>
            {mainNavItems.map((item) => {
              const Icon = item.icon;
              const isActive = activeView === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  className={`mobile-nav-item ${isActive ? 'active' : ''}`}
                  onClick={() => handleNavClick(item.id)}
                >
                  <Icon size={16} />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </div>

          <div className="mobile-nav-section">
            <div className="mobile-section-title">EXPANSION MODULES</div>
            {secondaryNavItems.map((item) => {
              const Icon = item.icon;
              const isActive = activeView === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  className={`mobile-nav-item ${isActive ? 'active' : ''}`}
                  onClick={() => handleNavClick(item.id)}
                >
                  <Icon size={16} />
                  <span>{item.label}</span>
                </button>
              );
            })}
            <button
              type="button"
              className="mobile-nav-item"
              onClick={() => {
                setIsSavedPlansOpen(true);
                setMobileMenuOpen(false);
              }}
            >
              <FolderOpen size={16} />
              <span>Saved Plans</span>
            </button>
          </div>

          <div className="mobile-nav-footer">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '12px', fontWeight: 600, color: 'var(--text-muted)' }}>Currency</span>
              <select
                value={currency}
                onChange={(e) => setCurrency(e.target.value as CurrencyCode)}
                className="currency-select"
              >
                {Object.values(SUPPORTED_CURRENCIES).map((c) => (
                  <option key={c.code} value={c.code}>
                    {c.symbol} {c.code} ({c.name})
                  </option>
                ))}
              </select>
            </div>
            <button
              type="button"
              className="btn-primary"
              style={{ width: '100%', marginTop: '12px', display: 'flex', justifyContent: 'center', alignItems: 'center', gap: '8px' }}
              onClick={() => {
                setIsAssistantOpen(true);
                setMobileMenuOpen(false);
              }}
            >
              <Sparkles size={16} />
              <span>Open AI Advisor</span>
            </button>
          </div>
        </div>
      )}
    </header>
  );
};
