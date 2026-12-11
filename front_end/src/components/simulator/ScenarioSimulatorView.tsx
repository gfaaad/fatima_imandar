import React, { useMemo, useState } from 'react';
import { usePlan } from '../../context/PlanContext';
import { COUNTRIES_DATA } from '../../data/countriesData';
import { CostCalculatorService } from '../../services/costCalculator';
import { ApiService, type SimulationLine, type SimulationResponse } from '../../services/apiService';
import { ErrorNote, PlanRequired } from '../common/PlanRequired';
import { fmtMoney } from '../../utils/format';
import { Plus, Trash2 } from 'lucide-react';
import { CountrySwitch, PageHeader, Section, Metric, IconAction, InfoTip } from '../ui/primitives';
import './simulator.css';

/** Seed ranges from the cost model: low −10 %, high +30 % (asymmetric — overruns are likelier than savings). */
function defaultLines(costs: ReturnType<typeof CostCalculatorService.calculatePlanCosts>): SimulationLine[] {
  // The waterfall splits the first-year total without overlap; section A's own total also
  // contains the one-time hiring and visa costs that are part of sections B and E.
  return costs.waterfall
    .filter((w) => w.amountUSD > 0)
    .map(({ label, amountUSD: v }) => ({ name: label.replace(/ \(Section [A-E]\)$/, ''), v }))
    .map(({ name, v }) => ({ name, low: Math.round(v * 0.9), most_likely: Math.round(v), high: Math.round(v * 1.3), fx_exposed: true }));
}

/** Remounts per country, so one country's lines and result never show under another's name. */
export const ScenarioSimulatorView: React.FC = () => {
  const { selectedCountryCode } = usePlan();
  return <Simulator key={selectedCountryCode} />;
};

const Simulator: React.FC = () => {
  const { activePlan, selectedCountryCode, setSelectedCountryCode } = usePlan();
  const country = COUNTRIES_DATA[selectedCountryCode];
  const seeded = useMemo(
    () => (country ? defaultLines(CostCalculatorService.calculatePlanCosts(activePlan, country)) : []),
    [activePlan, country]
  );
  const [lines, setLines] = useState<SimulationLine[] | null>(null);
  const rows = lines ?? seeded;
  const [iterations, setIterations] = useState(10000);
  const [seed, setSeed] = useState<string>('42');
  const [fxOverride, setFxOverride] = useState<string>('');
  const [budget, setBudget] = useState<string>(() => {
    const planned = Math.round(activePlan.profile.expansionBudgetUSD || 0);
    return planned > 0 ? String(planned) : '';
  });
  const [result, setResult] = useState<SimulationResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const edit = (i: number, key: keyof SimulationLine, value: string) => {
    const next = rows.map((r, j) => (j === i ? { ...r, [key]: key === 'name' ? value : Number(value) } : r));
    setLines(next);
  };

  const run = async (planId: string) => {
    setBusy(true);
    setError(null);
    try {
      setResult(
        await ApiService.runSimulation(planId, {
          country_code: selectedCountryCode,
          currency: 'USD',
          lines: rows,
          iterations,
          seed: seed === '' ? undefined : Number(seed),
          fx_volatility_pct: fxOverride === '' ? undefined : Number(fxOverride),
          budget: budget === '' ? undefined : Number(budget),
        })
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const maxCount = result ? Math.max(...result.results.histogram.map((h) => h.count), 1) : 1;

  return (
    <div>
      <PageHeader
        title={`Cost simulation — ${country?.name ?? selectedCountryCode}`}
        subtitle={
          <>
            Monte Carlo range for first-year cost, in USD.
            <InfoTip label="Method">
              <p>
                Each line is drawn from a triangular distribution. FX-exposed lines get a currency shock sized by
                measured ECB volatility unless you override it. Starting ranges are the cost model's estimate −10% /
                +30%: replace them with your own quotes.
              </p>
            </InfoTip>
          </>
        }
        actions={
          <CountrySwitch
            value={selectedCountryCode}
            onChange={setSelectedCountryCode}
            options={['SG', 'AE', 'DE'].map((code) => ({ code, label: COUNTRIES_DATA[code].name, flag: COUNTRIES_DATA[code].flag }))}
          />
        }
      />
      <PlanRequired>
        {(planId) => (
          <>
            <Section
              title="Cost lines"
              actions={
                <button
                  type="button"
                  className="ds-link"
                  onClick={() => setLines([...rows, { name: 'New line', low: 0, most_likely: 0, high: 0, fx_exposed: true }])}
                >
                  <Plus size={14} aria-hidden style={{ verticalAlign: -2 }} /> Add line
                </button>
              }
            >
              <div className="ds-table-wrap">
                <table className="ds-table sim-table">
                  <thead>
                    <tr>
                      <th>Cost line</th>
                      <th className="ds-num">Low</th>
                      <th className="ds-num">Most likely</th>
                      <th className="ds-num">High</th>
                      <th>FX exposed</th>
                      <th aria-label="Actions" />
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((r, i) => (
                      <tr key={i}>
                        <td>
                          <input className="form-input" aria-label="Line name" value={r.name} onChange={(e) => edit(i, 'name', e.target.value)} />
                        </td>
                        {(['low', 'most_likely', 'high'] as const).map((k) => (
                          <td key={k}>
                            <input
                              className="form-input ds-num"
                              aria-label={`${r.name} ${k.replace('_', ' ')}`}
                              type="number"
                              min={0}
                              value={r[k]}
                              onChange={(e) => edit(i, k, e.target.value)}
                            />
                          </td>
                        ))}
                        <td>
                          <input
                            type="checkbox"
                            aria-label={`${r.name} FX exposed`}
                            checked={r.fx_exposed !== false}
                            onChange={(e) => setLines(rows.map((x, j) => (j === i ? { ...x, fx_exposed: e.target.checked } : x)))}
                          />
                        </td>
                        <td>
                          <IconAction
                            label={`Remove ${r.name}`}
                            icon={<Trash2 size={15} aria-hidden />}
                            onClick={() => setLines(rows.filter((_, j) => j !== i))}
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="sim-params">
                <label className="sim-field">
                  <span>Iterations</span>
                  <input className="form-input" type="number" min={100} max={100000} value={iterations} onChange={(e) => setIterations(Number(e.target.value))} />
                </label>
                <label className="sim-field">
                  <span>Seed <span className="ds-faint">(same seed, same result)</span></span>
                  <input className="form-input" type="number" min={0} value={seed} onChange={(e) => setSeed(e.target.value)} />
                </label>
                <label className="sim-field">
                  <span>FX volatility % <span className="ds-faint">(blank = measured)</span></span>
                  <input className="form-input" type="number" min={0} max={100} value={fxOverride} onChange={(e) => setFxOverride(e.target.value)} />
                </label>
                <label className="sim-field">
                  <span>Budget USD <span className="ds-faint">(optional)</span></span>
                  <input className="form-input" type="number" min={0} value={budget} onChange={(e) => setBudget(e.target.value)} />
                </label>
                <button className="btn-primary" disabled={busy || rows.length === 0} onClick={() => run(planId)}>
                  {busy ? 'Simulating…' : 'Run simulation'}
                </button>
              </div>
            </Section>

            <ErrorNote error={error} />

            {result && (
              <Section title="Result">
                <div className="ds-metrics">
                  <Metric label="P10 (optimistic)" value={fmtMoney(result.results.p10)} />
                  <Metric label="P50 (median)" value={fmtMoney(result.results.p50)} tone="gold" />
                  <Metric label="P90 (conservative)" value={fmtMoney(result.results.p90)} />
                  {result.results.probability_within_budget != null && (
                    <Metric label="Within budget" value={(result.results.probability_within_budget * 100).toFixed(1)} unit="%" />
                  )}
                </div>
                <div className="sim-hist" role="img" aria-label="Distribution of simulated totals">
                  {result.results.histogram.map((h, i) => (
                    <span
                      key={i}
                      data-tip={`${fmtMoney(h.from)} – ${fmtMoney(h.to)}: ${h.count}`}
                      style={{ height: `${(h.count / maxCount) * 100}%` }}
                    />
                  ))}
                </div>
                {result.results.sensitivity && (
                  <p className="ds-body">
                    Biggest drivers of uncertainty:{' '}
                    {result.results.sensitivity
                      .slice(0, 3)
                      .map((s) => `${s.name} (${(s.share_of_variance * 100).toFixed(0)}% of variance)`)
                      .join(', ')}
                  </p>
                )}
                <p className="ds-faint">
                  Seed {result.seed} · {result.results.iterations.toLocaleString()} iterations · FX σ{' '}
                  {result.assumptions.fx_volatility_pct}% ({result.assumptions.fx_volatility_source}) ·{' '}
                  {result.persisted ? 'saved to plan history' : 'not stored (no workspace)'}
                </p>
              </Section>
            )}
          </>
        )}
      </PlanRequired>
    </div>
  );
};
