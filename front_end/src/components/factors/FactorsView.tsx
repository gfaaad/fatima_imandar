import React, { useState } from 'react';
import { usePlan } from '../../context/PlanContext';
import { FactorService, FACTOR_CATEGORIES } from '../../services/factorService';
import { ScoringEngine } from '../../services/scoringEngine';
import { COUNTRIES_DATA } from '../../data/countriesData';
import type { FactorPriority, FactorWeights } from '../../types';
import { Check, AlertTriangle, RotateCcw } from 'lucide-react';
import { InfoTip, PageHeader, Section } from '../ui/primitives';
import './factors.css';

export const FactorsView: React.FC = () => {
  const { activePlan, updateFactorWeights } = usePlan();

  const [weights, setWeights] = useState<FactorWeights>(
    activePlan.factorWeights || {
      market: 20,
      cost: 25,
      labour: 25,
      businessEnvironment: 10,
      regulatory: 15,
      risk: 5,
    }
  );

  const [savedSuccess, setSavedSuccess] = useState(false);

  const validation = FactorService.validateWeights(weights);

  // Compute live scores with the current preview weights
  const tempPlan = {
    ...activePlan,
    factorWeights: weights,
  };
  const liveScores = ScoringEngine.rankCountries(tempPlan);

  const handleSliderChange = (key: keyof FactorWeights, val: number) => {
    setWeights((prev) => ({
      ...prev,
      [key]: val,
    }));
    setSavedSuccess(false);
  };

  const handlePrioritySelect = (key: keyof FactorWeights, priority: FactorPriority) => {
    const weightVal = FactorService.priorityToWeight(priority);
    setWeights((prev) => ({
      ...prev,
      [key]: weightVal,
    }));
    setSavedSuccess(false);
  };

  const handleAutoBalance = () => {
    const normalized = FactorService.normalizeWeights(weights);
    setWeights(normalized);
    setSavedSuccess(false);
  };

  const handleSave = () => {
    if (!validation.isValid) {
      alert('Please balance weights to 100% before saving, or use the "Auto-Balance to 100%" button.');
      return;
    }
    updateFactorWeights(weights);
    setSavedSuccess(true);
    setTimeout(() => setSavedSuccess(false), 3000);
  };

  return (
    <div>
      <PageHeader
        title="Factor weights"
        subtitle={`How much each pillar counts toward ${activePlan.profile.name}'s readiness scores.`}
        actions={
          <>
            <button type="button" className="btn-secondary btn-sm" onClick={handleAutoBalance}>
              <RotateCcw size={14} aria-hidden /> Balance to 100%
            </button>
            <button type="button" className="btn-primary btn-sm" onClick={handleSave} style={{ marginLeft: 6 }}>
              <Check size={14} aria-hidden /> {savedSuccess ? 'Saved' : 'Save weights'}
            </button>
          </>
        }
      />

      <p className={`fw-status ${validation.isValid ? 'ds-pos' : 'ds-neg'}`} role="status">
        {validation.isValid ? <Check size={15} aria-hidden /> : <AlertTriangle size={15} aria-hidden />}
        <span>{validation.message}</span>
        <span className="ds-num ds-strong" style={{ marginLeft: 'auto' }}>
          {validation.sum}% <span className="ds-faint">/ 100%</span>
        </span>
      </p>

      <Section id="fw-impact" title="Live impact on readiness">
        <div className="ds-table-wrap">
          <table className="ds-table">
            <thead>
              <tr>
                <th>Country</th>
                <th className="ds-num">Readiness</th>
                <th className="ds-num">Market</th>
                <th className="ds-num">Labour</th>
                <th className="ds-num">Cost</th>
              </tr>
            </thead>
            <tbody>
              {liveScores.map((score, index) => (
                <tr key={score.countryCode} className={index === 0 ? 'is-selected' : undefined}>
                  <td>
                    <span className="ds-row-label">
                      {COUNTRIES_DATA[score.countryCode]?.flag} {score.countryName}
                    </span>
                    {index === 0 && <span className="ds-lead-tag" style={{ marginLeft: 8 }}>Top match</span>}
                  </td>
                  <td className={`ds-num ${index === 0 ? 'ds-strong' : ''}`}>{score.readinessScore}</td>
                  <td className="ds-num">{score.metrics.marketFit} <span className="ds-faint">/ 20</span></td>
                  <td className="ds-num">{score.metrics.labourFit} <span className="ds-faint">/ 20</span></td>
                  <td className="ds-num">{score.metrics.costFit} <span className="ds-faint">/ 20</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section id="fw-factors" title="Pillars">
        <ul className="fw-list">
          {FACTOR_CATEGORIES.map((cat) => {
            const currentVal = weights[cat.key];
            const level: FactorPriority = currentVal >= 25 ? 'High' : currentVal >= 12 ? 'Medium' : 'Low';
            return (
              <li key={cat.key} className="fw-row">
                <div className="fw-name">
                  <span className="ds-row-label">
                    {cat.name}
                    <InfoTip label={`What ${cat.name} covers`}>
                      <p style={{ margin: '0 0 8px' }}>{cat.description}</p>
                      <dl className="ds-defs">
                        {cat.subFactors.map((sub) => (
                          <div key={sub.id}>
                            <dt>{sub.name}</dt>
                            <dd>{sub.description}</dd>
                          </div>
                        ))}
                      </dl>
                    </InfoTip>
                  </span>
                </div>
                <div className="ds-seg fw-seg" role="radiogroup" aria-label={`${cat.name} priority`}>
                  {(['High', 'Medium', 'Low'] as FactorPriority[]).map((p) => (
                    <button
                      key={p}
                      type="button"
                      role="radio"
                      aria-checked={level === p}
                      className={`ds-seg__btn${level === p ? ' is-on' : ''}`}
                      onClick={() => handlePrioritySelect(cat.key, p)}
                    >
                      {p}
                    </button>
                  ))}
                </div>
                <input
                  className="fw-slider"
                  type="range"
                  min="0"
                  max="60"
                  step="5"
                  value={currentVal}
                  aria-label={`${cat.name} weight`}
                  onChange={(e) => handleSliderChange(cat.key, parseInt(e.target.value) || 0)}
                />
                <span className="fw-val ds-num">{currentVal}%</span>
              </li>
            );
          })}
        </ul>
      </Section>
    </div>
  );
};
