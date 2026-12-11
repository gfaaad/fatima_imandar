import React from 'react';
import { Info } from 'lucide-react';

/** Page title with optional subtitle and right-aligned actions. */
export const PageHeader: React.FC<{
  title: React.ReactNode;
  subtitle?: React.ReactNode;
  actions?: React.ReactNode;
}> = ({ title, subtitle, actions }) => (
  <header className="ds-page-head">
    <div>
      <h1 className="ds-page-title">{title}</h1>
      {subtitle && <div className="ds-page-sub">{subtitle}</div>}
    </div>
    {actions && <div className="ds-actions">{actions}</div>}
  </header>
);

/** Flat content section: a heading and its content, separated by a hairline. */
export const Section: React.FC<{
  title: React.ReactNode;
  info?: React.ReactNode;
  actions?: React.ReactNode;
  children: React.ReactNode;
  id?: string;
}> = ({ title, info, actions, children, id }) => (
  <section className="ds-section" aria-labelledby={id}>
    <div className="ds-section-head">
      <h2 className="ds-section-title" id={id}>
        {title}
        {info && <InfoTip>{info}</InfoTip>}
      </h2>
      {actions && <div className="ds-actions">{actions}</div>}
    </div>
    {children}
  </section>
);

/** A metric shown as a metric: small label, prominent value. */
export const Metric: React.FC<{
  label: React.ReactNode;
  value: React.ReactNode;
  unit?: React.ReactNode;
  sub?: React.ReactNode;
  tone?: 'default' | 'gold';
  /** Smaller value for text (names) rather than numbers. */
  size?: 'md' | 'sm';
}> = ({ label, value, unit, sub, tone = 'default', size = 'md' }) => (
  <div className="ds-metric">
    <span className="ds-metric__label">{label}</span>
    <span
      className={`ds-metric__value${tone === 'gold' ? ' ds-metric__value--gold' : ''}${size === 'sm' ? ' ds-metric__value--sm' : ''}`}
    >
      {value}
      {unit && <span className="ds-metric__unit">{unit}</span>}
    </span>
    {sub && <span className="ds-metric__sub">{sub}</span>}
  </div>
);

/** Compact icon-only action with a tooltip and an accessible name. */
export const IconAction: React.FC<
  { label: string; icon: React.ReactNode } & Omit<React.ButtonHTMLAttributes<HTMLButtonElement>, 'children'>
> = ({ label, icon, type = 'button', ...rest }) => (
  <button type={type} className="ds-icon-btn" aria-label={label} data-tip={label} {...rest}>
    {icon}
  </button>
);

/** Methodology / provenance behind an info icon. Click or keyboard to open. */
export const InfoTip: React.FC<{ children: React.ReactNode; label?: string; align?: 'start' | 'end' }> = ({
  children,
  label = 'About this',
  align = 'start',
}) => (
  <details className={`ds-info${align === 'end' ? ' ds-info--end' : ''}`}>
    <summary aria-label={label} title={label}>
      <Info size={15} aria-hidden />
    </summary>
    <div className="ds-info__body">{children}</div>
  </details>
);

/** Segmented control for switching the country a view analyses. */
export const CountrySwitch: React.FC<{
  value: string;
  onChange: (code: string) => void;
  options: { code: string; label: string; flag?: string }[];
  label?: string;
}> = ({ value, onChange, options, label = 'Country' }) => (
  <div className="ds-seg" role="radiogroup" aria-label={label}>
    {options.map((o) => (
      <button
        key={o.code}
        type="button"
        role="radio"
        aria-checked={value === o.code}
        className={`ds-seg__btn${value === o.code ? ' is-on' : ''}`}
        onClick={() => onChange(o.code)}
      >
        {o.flag && <span aria-hidden>{o.flag}</span>} {o.label}
      </button>
    ))}
  </div>
);
