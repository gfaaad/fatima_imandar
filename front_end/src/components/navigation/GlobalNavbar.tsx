import React, { useCallback, useEffect, useId, useMemo, useRef, useState } from 'react';
import './navbar.css';
import {
  ArrowRight,
  ChevronDown,
  DollarSign,
  GitCompare,
  MapPin,
  Menu,
  Scale,
  Search,
  Sparkles,
  TrendingUp,
  Users,
  X,
} from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import { usePlan } from '../../context/PlanContext';
import type { CurrencyCode } from '../../types';
import { COUNTRIES_DATA, SUPPORTED_CURRENCIES } from '../../data/countriesData';
import { FORM_STEPS, FORM_STEP_COUNT, onboardingStatus } from '../../workflow/onboarding';
import { isPersistedId } from '../../services/apiService';
import { UserMenu } from './UserMenu';

type MenuId = 'analysis' | 'pages' | 'search';

interface Destination {
  label: string;
  /** View id, or an action for modal destinations. */
  view?: string;
  action?: 'savedPlans' | 'sources';
  icon?: LucideIcon;
  hint?: string;
}

const ANALYSIS_MODULES: Destination[] = [
  { label: 'Country comparison', view: 'comparison', icon: GitCompare },
  { label: 'Market intelligence', view: 'market', icon: TrendingUp },
  { label: 'Competitor landscape', view: 'competitors', icon: MapPin },
  { label: 'Regulatory intelligence', view: 'regulations', icon: Scale },
  { label: 'Workforce & visas', view: 'labour', icon: Users },
  { label: 'Costs', view: 'costs', icon: DollarSign },
];

const PLAN_LINKS: Destination[] = [
  { label: 'Expansion overview', view: 'overview' },
  { label: 'Risk assessment', view: 'risk' },
  { label: 'Cost simulation', view: 'simulator' },
  { label: 'Document intelligence', view: 'documents' },
  { label: 'Expansion roadmap', view: 'roadmap' },
  { label: 'Reports', view: 'reports' },
];

const PAGE_LINKS: Destination[] = [
  { label: 'Expansion inputs', view: 'onboarding' },
  { label: 'Saved plans', action: 'savedPlans' },
  { label: 'Factor weights', view: 'factors' },
  { label: 'Tax & finance', view: 'tax' },
  { label: 'Data sources & methodology', action: 'sources' },
];

const TOP_LINKS: Destination[] = [
  { label: 'Home', view: 'landing' },
  { label: 'Overview', view: 'overview' },
];
const TOP_LINKS_AFTER: Destination[] = [
  { label: 'Competitors', view: 'competitors' },
  { label: 'Regulations', view: 'regulations' },
];

const ALL_DESTINATIONS: Destination[] = [
  ...TOP_LINKS,
  ...ANALYSIS_MODULES,
  ...PLAN_LINKS,
  ...PAGE_LINKS,
].filter((d, i, arr) => arr.findIndex((x) => x.label === d.label) === i);

/** Focusable items inside a panel, for arrow-key movement. */
function focusables(root: HTMLElement | null): HTMLElement[] {
  if (!root) return [];
  return Array.from(root.querySelectorAll<HTMLElement>('a[href], button:not([disabled]), input'));
}

function moveFocus(root: HTMLElement | null, delta: number) {
  const items = focusables(root);
  if (!items.length) return;
  const idx = items.indexOf(document.activeElement as HTMLElement);
  const next = idx === -1 ? (delta > 0 ? 0 : items.length - 1) : (idx + delta + items.length) % items.length;
  items[next].focus();
}

const canHover = () => typeof window !== 'undefined' && !!window.matchMedia?.('(hover: hover) and (pointer: fine)').matches;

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

  const [openMenu, setOpenMenu] = useState<MenuId | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [mobileSection, setMobileSection] = useState<'analysis' | 'pages' | null>('analysis');
  const [query, setQuery] = useState('');

  const headerRef = useRef<HTMLElement>(null);
  const triggerRefs = useRef<Partial<Record<MenuId, HTMLButtonElement | null>>>({});
  const panelRefs = useRef<Partial<Record<MenuId, HTMLDivElement | null>>>({});
  const hoverTimer = useRef<number | undefined>(undefined);
  const hoverOpenedAt = useRef(0);
  const searchInputRef = useRef<HTMLInputElement>(null);
  const mobileDrawerRef = useRef<HTMLDivElement>(null);
  const hamburgerRef = useRef<HTMLButtonElement>(null);
  const uid = useId();
  const panelId = (m: MenuId) => `${uid}-${m}-panel`;

  const close = useCallback((returnFocusTo?: MenuId) => {
    window.clearTimeout(hoverTimer.current);
    setOpenMenu(null);
    if (returnFocusTo) triggerRefs.current[returnFocusTo]?.focus();
  }, []);

  // Click outside closes any open dropdown.
  useEffect(() => {
    if (!openMenu) return;
    const onDown = (e: MouseEvent | TouchEvent) => {
      if (headerRef.current && !headerRef.current.contains(e.target as Node)) close();
    };
    document.addEventListener('mousedown', onDown);
    document.addEventListener('touchstart', onDown, { passive: true });
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('touchstart', onDown);
    };
  }, [openMenu, close]);

  // Escape closes the open dropdown (focus returns to its trigger) or the mobile drawer.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
      if (openMenu) close(openMenu);
      else if (mobileOpen) {
        setMobileOpen(false);
        hamburgerRef.current?.focus();
      }
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [openMenu, mobileOpen, close]);

  // Navigating anywhere closes menus.
  useEffect(() => {
    setOpenMenu(null);
    setMobileOpen(false);
  }, [activeView]);

  // Mobile drawer: lock page scroll, focus the first item, close if the viewport grows to desktop.
  useEffect(() => {
    if (!mobileOpen) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    // Drawer starts at the navbar's actual bottom edge (banners above it can shift it down).
    const bottom = headerRef.current?.getBoundingClientRect().bottom;
    if (bottom) headerRef.current?.style.setProperty('--anav-drawer-top', `${Math.round(bottom)}px`);
    focusables(mobileDrawerRef.current)[0]?.focus();
    const mq = typeof window.matchMedia === 'function' ? window.matchMedia('(min-width: 1025px)') : null;
    const onChange = () => mq?.matches && setMobileOpen(false);
    mq?.addEventListener?.('change', onChange);
    return () => {
      document.body.style.overflow = prev;
      mq?.removeEventListener?.('change', onChange);
    };
  }, [mobileOpen]);

  useEffect(() => {
    if (openMenu === 'search') {
      setQuery('');
      window.setTimeout(() => searchInputRef.current?.focus(), 0);
    }
  }, [openMenu]);

  const go = (d: Destination) => {
    if (d.action === 'savedPlans') setIsSavedPlansOpen(true);
    else if (d.action === 'sources') setIsSourcesOpen(true);
    else if (d.view) {
      setActiveView(d.view);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
    setOpenMenu(null);
    setMobileOpen(false);
  };

  // Desktop hover intent: open on enter, close shortly after leaving (so the pointer can cross the gap).
  const hoverEnter = (m: MenuId) => {
    if (!canHover()) return;
    window.clearTimeout(hoverTimer.current);
    setOpenMenu((cur) => {
      if (cur !== m) hoverOpenedAt.current = Date.now();
      return m;
    });
  };
  const hoverLeave = () => {
    if (!canHover()) return;
    window.clearTimeout(hoverTimer.current);
    hoverTimer.current = window.setTimeout(() => setOpenMenu((cur) => (cur === 'search' ? cur : null)), 180);
  };

  const toggle = (m: MenuId) => {
    // A click right after hover-open must not close the menu. Read the latest state inside the
    // updater: the click handler's closure can predate the hover's re-render.
    setOpenMenu((cur) => {
      if (cur === m && Date.now() - hoverOpenedAt.current < 400) return cur;
      return cur === m ? null : m;
    });
  };

  const onTriggerKey = (m: MenuId) => (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowDown' || e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      setOpenMenu(m);
      window.setTimeout(() => focusables(panelRefs.current[m] ?? null)[0]?.focus(), 0);
    }
  };

  const onPanelKey = (m: MenuId) => (e: React.KeyboardEvent) => {
    const root = panelRefs.current[m] ?? null;
    if (e.key === 'ArrowDown') { e.preventDefault(); moveFocus(root, 1); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); moveFocus(root, -1); }
    else if (e.key === 'Home') { e.preventDefault(); focusables(root)[0]?.focus(); }
    else if (e.key === 'End') { e.preventDefault(); focusables(root).at(-1)?.focus(); }
  };

  // Tabbing out of a dropdown closes it.
  const onPanelBlur = (m: MenuId) => (e: React.FocusEvent) => {
    const next = e.relatedTarget as Node | null;
    const wrapper = panelRefs.current[m]?.parentElement;
    if (next && wrapper && !wrapper.contains(next)) setOpenMenu((cur) => (cur === m ? null : cur));
  };

  const isActive = (d: Destination) => !!d.view && d.view === activeView;
  const analysisActive = [...ANALYSIS_MODULES, ...PLAN_LINKS].some(isActive);
  const pagesActive = PAGE_LINKS.some(isActive);

  // Featured card: the user's real active plan and where its expansion form stands.
  const form = onboardingStatus(activePlan, isPersistedId(activePlan.id));
  const doneCount = form.completedSteps;
  const formCta = form.completed
    ? 'Edit expansion inputs'
    : doneCount === 0
      ? 'Start expansion'
      : `Continue: ${FORM_STEPS[form.step - 1].label}`;
  const targetName = COUNTRIES_DATA[activePlan.targetCountryCode]?.name ?? (activePlan.targetCountryCode || 'not chosen');

  const results = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q ? ALL_DESTINATIONS.filter((d) => d.label.toLowerCase().includes(q)) : ALL_DESTINATIONS.slice(0, 8);
  }, [query]);

  const caret = (m: MenuId) => (
    <ChevronDown size={14} aria-hidden className={`anav-caret ${openMenu === m ? 'is-open' : ''}`} />
  );

  return (
    <header className="anav" ref={headerRef}>
      <div className="anav-bar">
        <button type="button" className="anav-brand" onClick={() => go({ label: 'Home', view: 'landing' })} aria-label="ARGUS AI home">
          <span className="anav-crest" aria-hidden>A</span>
          <span className="anav-brand-text">
            <span className="anav-brand-title">ARGUS <span className="anav-brand-ai">AI</span></span>
            <span className="anav-brand-tag">Global expansion intelligence</span>
          </span>
        </button>

        <nav className="anav-links" aria-label="Main">
          <ul>
            {TOP_LINKS.map((d) => (
              <li key={d.label}>
                <button type="button" className={`anav-link ${isActive(d) ? 'is-active' : ''}`}
                  aria-current={isActive(d) ? 'page' : undefined} onClick={() => go(d)}>
                  {d.label}
                </button>
              </li>
            ))}

            <li className="anav-item-mega" onMouseEnter={() => hoverEnter('analysis')} onMouseLeave={hoverLeave}>
              <button type="button" ref={(el) => { triggerRefs.current.analysis = el; }}
                className={`anav-link ${analysisActive || openMenu === 'analysis' ? 'is-active' : ''}`}
                aria-expanded={openMenu === 'analysis'} aria-controls={panelId('analysis')}
                onClick={() => toggle('analysis')} onKeyDown={onTriggerKey('analysis')}>
                Analysis {caret('analysis')}
              </button>
              {openMenu === 'analysis' && (
                <div id={panelId('analysis')} className="anav-mega" ref={(el) => { panelRefs.current.analysis = el; }}
                  onKeyDown={onPanelKey('analysis')} onBlur={onPanelBlur('analysis')}>
                  <div className="anav-mega-inner">
                    <div>
                      <div className="anav-eyebrow" id={`${uid}-mod`}>Analysis modules</div>
                      <ul className="anav-icon-list" aria-labelledby={`${uid}-mod`}>
                        {ANALYSIS_MODULES.map((d) => {
                          const Icon = d.icon!;
                          return (
                            <li key={d.label}>
                              <button type="button" className={`anav-icon-link ${isActive(d) ? 'is-active' : ''}`}
                                aria-current={isActive(d) ? 'page' : undefined} onClick={() => go(d)}>
                                <span className="anav-icon-tile" aria-hidden><Icon size={15} /></span>
                                {d.label}
                              </button>
                            </li>
                          );
                        })}
                      </ul>
                    </div>
                    <div>
                      <div className="anav-eyebrow" id={`${uid}-plan`}>Plan &amp; decide</div>
                      <ul className="anav-text-list" aria-labelledby={`${uid}-plan`}>
                        {PLAN_LINKS.map((d) => (
                          <li key={d.label}>
                            <button type="button" className={`anav-text-link ${isActive(d) ? 'is-active' : ''}`}
                              aria-current={isActive(d) ? 'page' : undefined} onClick={() => go(d)}>
                              {d.label}
                            </button>
                          </li>
                        ))}
                      </ul>
                    </div>
                    <div className="anav-feature">
                      <div className="anav-feature-body">
                        <div className="anav-eyebrow anav-eyebrow--light">Your active plan</div>
                        <div className="anav-feature-title">{activePlan.name || 'New expansion plan'}</div>
                        <div className="anav-feature-meta">
                          Target: {targetName} · {form.completed ? 'inputs complete' : `${doneCount} of ${FORM_STEP_COUNT} input steps done`}
                        </div>
                        <div className="anav-progress" role="progressbar" aria-label="Expansion inputs progress"
                          aria-valuemin={0} aria-valuemax={FORM_STEP_COUNT} aria-valuenow={doneCount}>
                          <span style={{ width: `${(doneCount / FORM_STEP_COUNT) * 100}%` }} />
                        </div>
                        <button type="button" className="anav-feature-cta" onClick={() => go({ label: 'Expansion inputs', view: 'onboarding' })}>
                          {formCta} <ArrowRight size={14} aria-hidden />
                        </button>
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </li>

            {TOP_LINKS_AFTER.map((d) => (
              <li key={d.label}>
                <button type="button" className={`anav-link ${isActive(d) ? 'is-active' : ''}`}
                  aria-current={isActive(d) ? 'page' : undefined} onClick={() => go(d)}>
                  {d.label}
                </button>
              </li>
            ))}

            <li className="anav-item-drop" onMouseEnter={() => hoverEnter('pages')} onMouseLeave={hoverLeave}>
              <button type="button" ref={(el) => { triggerRefs.current.pages = el; }}
                className={`anav-link ${pagesActive || openMenu === 'pages' ? 'is-active' : ''}`}
                aria-expanded={openMenu === 'pages'} aria-controls={panelId('pages')}
                onClick={() => toggle('pages')} onKeyDown={onTriggerKey('pages')}>
                Pages {caret('pages')}
              </button>
              {openMenu === 'pages' && (
                <div id={panelId('pages')} className="anav-drop" ref={(el) => { panelRefs.current.pages = el; }}
                  onKeyDown={onPanelKey('pages')} onBlur={onPanelBlur('pages')}>
                  <div className="anav-eyebrow" id={`${uid}-pages`}>Pages</div>
                  <ul className="anav-text-list" aria-labelledby={`${uid}-pages`}>
                    {PAGE_LINKS.map((d) => (
                      <li key={d.label}>
                        <button type="button" className={`anav-text-link ${isActive(d) ? 'is-active' : ''}`}
                          aria-current={isActive(d) ? 'page' : undefined} onClick={() => go(d)}>
                          {d.label}
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </li>
          </ul>
        </nav>

        <div className="anav-actions">
          <div className="anav-search-wrap">
            <button type="button" className="anav-icon-btn" aria-label="Search modules"
              ref={(el) => { triggerRefs.current.search = el; }}
              aria-expanded={openMenu === 'search'} aria-controls={panelId('search')}
              onClick={() => setOpenMenu((cur) => (cur === 'search' ? null : 'search'))}>
              <Search size={18} />
            </button>
            {openMenu === 'search' && (
              <div id={panelId('search')} className="anav-drop anav-search" ref={(el) => { panelRefs.current.search = el; }}
                onKeyDown={onPanelKey('search')} onBlur={onPanelBlur('search')}>
                <label className="anav-eyebrow" htmlFor={`${uid}-q`}>Go to</label>
                <input id={`${uid}-q`} ref={searchInputRef} className="anav-search-input" placeholder="Search modules and pages"
                  value={query} onChange={(e) => setQuery(e.target.value)} autoComplete="off"
                  onKeyDown={(e) => { if (e.key === 'Enter' && results[0]) { e.preventDefault(); go(results[0]); } }} />
                <ul className="anav-text-list" aria-label="Results">
                  {results.length === 0 && <li className="anav-empty">No matching module.</li>}
                  {results.map((d) => (
                    <li key={d.label}>
                      <button type="button" className="anav-text-link" onClick={() => go(d)}>{d.label}</button>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          <select value={currency} onChange={(e) => setCurrency(e.target.value as CurrencyCode)}
            className="anav-currency" aria-label="Planning currency">
            {Object.values(SUPPORTED_CURRENCIES).map((c) => (
              <option key={c.code} value={c.code}>{c.symbol} {c.code}</option>
            ))}
          </select>

          <button type="button" className="anav-cta" onClick={() => setIsAssistantOpen(true)}>
            <Sparkles size={14} aria-hidden /> <span>AI Advisor</span>
          </button>

          <UserMenu />

          <button type="button" ref={hamburgerRef} className="anav-hamburger" aria-label={mobileOpen ? 'Close menu' : 'Open menu'}
            aria-expanded={mobileOpen} aria-controls={`${uid}-drawer`} onClick={() => setMobileOpen((o) => !o)}>
            {mobileOpen ? <X size={22} /> : <Menu size={22} />}
          </button>
        </div>
      </div>

      {mobileOpen && (
        <>
          <div className="anav-scrim" onClick={() => setMobileOpen(false)} aria-hidden />
          <div id={`${uid}-drawer`} className="anav-drawer" ref={mobileDrawerRef} role="dialog" aria-modal="true" aria-label="Navigation"
            onKeyDown={(e) => {
              if (e.key !== 'Tab') return;
              const items = focusables(mobileDrawerRef.current);
              if (!items.length) return;
              const first = items[0], last = items[items.length - 1];
              if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
              else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
            }}>
            {[...TOP_LINKS, ...TOP_LINKS_AFTER].map((d) => (
              <button key={d.label} type="button" className={`anav-m-link ${isActive(d) ? 'is-active' : ''}`}
                aria-current={isActive(d) ? 'page' : undefined} onClick={() => go(d)}>{d.label}</button>
            ))}
            {([['analysis', 'Analysis', [...ANALYSIS_MODULES, ...PLAN_LINKS]], ['pages', 'Pages', PAGE_LINKS]] as const).map(([id, label, items]) => (
              <div key={id} className="anav-m-section">
                <button type="button" className="anav-m-link anav-m-toggle" aria-expanded={mobileSection === id}
                  aria-controls={`${uid}-m-${id}`} onClick={() => setMobileSection((s) => (s === id ? null : id))}>
                  {label} {<ChevronDown size={16} aria-hidden className={`anav-caret ${mobileSection === id ? 'is-open' : ''}`} />}
                </button>
                {mobileSection === id && (
                  <div id={`${uid}-m-${id}`} className="anav-m-sub">
                    {items.map((d) => (
                      <button key={d.label} type="button" className={`anav-m-sublink ${isActive(d) ? 'is-active' : ''}`}
                        aria-current={isActive(d) ? 'page' : undefined} onClick={() => go(d)}>{d.label}</button>
                    ))}
                  </div>
                )}
              </div>
            ))}
            <div className="anav-m-footer">
              <label className="anav-m-currency">
                Currency
                <select value={currency} onChange={(e) => setCurrency(e.target.value as CurrencyCode)} className="anav-currency">
                  {Object.values(SUPPORTED_CURRENCIES).map((c) => (
                    <option key={c.code} value={c.code}>{c.symbol} {c.code} ({c.name})</option>
                  ))}
                </select>
              </label>
              <button type="button" className="anav-cta anav-cta--block" onClick={() => { setIsAssistantOpen(true); setMobileOpen(false); }}>
                <Sparkles size={16} aria-hidden /> AI Advisor
              </button>
            </div>
          </div>
        </>
      )}
    </header>
  );
};
