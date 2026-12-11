import React, { useMemo, useState } from 'react';
import { usePlan } from '../../context/PlanContext';
import { COUNTRIES_DATA } from '../../data/countriesData';
import { CostCalculatorService } from '../../services/costCalculator';
import { ApiService, type SimulationLine, type SimulationResponse } from '../../services/apiService';
import { ErrorNote, PlanRequired } from '../common/PlanRequired';
import { fmtMoney } from '../../utils/format';

/** Seed ranges from the cost model: low −10 %, high +30 % (asymmetric — overruns are likelier than savings). */
function defaultLines(costs: ReturnType<typeof CostCalculatorService.calculatePlanCosts>): SimulationLine[] {
  const base: [string, number][] = [
    ['Initial setup (one-time)', costs.sectionATotalUSD],
    ['Section B (annual)', costs.sectionBTotalUSD],
    ['Section C (annual)', costs.sectionCTotalUSD],
    ['Section D (annual)', costs.sectionDTotalUSD],
    ['Section E (annual)', costs.sectionETotalUSD],
  ];
  return base
    .filter(([, v]) => v > 0)
    .map(([name, v]) => ({ name, low: Math.round(v * 0.9), most_likely: Math.round(v), high: Math.round(v * 1.3), fx_exposed: true }));
}

export const ScenarioSimulatorView: React.FC = () => {
  const { activePlan, selectedCountryCode } = usePlan();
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
  const [budget, setBudget] = useState<string>('');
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
  const input = { width: '100%', padding: 6, fontSize: 13 } as const;

  return (
    <div>
      <h1 style={{ fontSize: 24, fontWeight: 800 }}>Monte Carlo cost simulation</h1>
      <p style={{ fontSize: 14, color: 'var(--text-muted)', marginBottom: 16 }}>
        First-year cost for <strong>{selectedCountryCode}</strong> (USD). Each line is drawn from a triangular distribution;
        FX-exposed lines get a currency shock sized by measured ECB volatility unless you override it. Starting ranges are
        the cost model's estimate −10 % / +30 %: replace them with your own quotes.
      </p>
      <PlanRequired>
        {(planId) => (
          <>
            <div className="argus-card" style={{ marginBottom: 16, overflowX: 'auto' }}>
              <table style={{ width: '100%', fontSize: 13, borderCollapse: 'collapse' }}>
                <thead>
                  <tr style={{ textAlign: 'left' }}>
                    <th>Cost line</th><th>Low</th><th>Most likely</th><th>High</th><th>FX exposed</th><th />
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r, i) => (
                    <tr key={i}>
                      <td><input aria-label="Line name" style={input} value={r.name} onChange={(e) => edit(i, 'name', e.target.value)} /></td>
                      {(['low', 'most_likely', 'high'] as const).map((k) => (
                        <td key={k}><input aria-label={k} type="number" min={0} style={input} value={r[k]} onChange={(e) => edit(i, k, e.target.value)} /></td>
                      ))}
                      <td style={{ textAlign: 'center' }}>
                        <input type="checkbox" aria-label="FX exposed" checked={r.fx_exposed !== false}
                          onChange={(e) => setLines(rows.map((x, j) => (j === i ? { ...x, fx_exposed: e.target.checked } : x)))} />
                      </td>
                      <td><button className="btn-secondary" onClick={() => setLines(rows.filter((_, j) => j !== i))}>Remove</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <button className="btn-secondary" style={{ marginTop: 8 }}
                onClick={() => setLines([...rows, { name: 'New line', low: 0, most_likely: 0, high: 0, fx_exposed: true }])}>
                Add line
              </button>
              <div className="grid-3" style={{ marginTop: 12, gap: 12 }}>
                <label style={{ fontSize: 12 }}>Iterations
                  <input type="number" min={100} max={100000} style={input} value={iterations} onChange={(e) => setIterations(Number(e.target.value))} /></label>
                <label style={{ fontSize: 12 }}>Seed (same seed → same result)
                  <input type="number" min={0} style={input} value={seed} onChange={(e) => setSeed(e.target.value)} /></label>
                <label style={{ fontSize: 12 }}>FX volatility % (blank = measured)
                  <input type="number" min={0} max={100} style={input} value={fxOverride} onChange={(e) => setFxOverride(e.target.value)} /></label>
                <label style={{ fontSize: 12 }}>Budget USD (optional)
                  <input type="number" min={0} style={input} value={budget} onChange={(e) => setBudget(e.target.value)} /></label>
              </div>
              <button className="btn-primary" style={{ marginTop: 12 }} disabled={busy || rows.length === 0} onClick={() => run(planId)}>
                {busy ? 'Simulating…' : 'Run simulation'}
              </button>
            </div>
            <ErrorNote error={error} />
            {result && (
              <div className="argus-card">
                <div className="grid-3" style={{ marginBottom: 12 }}>
                  {(['p10', 'p50', 'p90'] as const).map((k) => (
                    <div key={k}>
                      <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>{k.toUpperCase()}</div>
                      <div style={{ fontSize: 22, fontWeight: 800 }}>{fmtMoney(result.results[k])}</div>
                    </div>
                  ))}
                </div>
                {result.results.probability_within_budget != null && (
                  <p style={{ fontSize: 13 }}>Probability of staying within budget: <strong>{(result.results.probability_within_budget * 100).toFixed(1)} %</strong></p>
                )}
                <div aria-label="Distribution of simulated totals" style={{ display: 'flex', alignItems: 'flex-end', gap: 2, height: 120, margin: '12px 0' }}>
                  {result.results.histogram.map((h, i) => (
                    <div key={i} title={`${fmtMoney(h.from)} – ${fmtMoney(h.to)}: ${h.count}`}
                      style={{ flex: 1, height: `${(h.count / maxCount) * 100}%`, background: 'var(--accent-blue)', opacity: 0.75 }} />
                  ))}
                </div>
                {result.results.sensitivity && (
                  <p style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                    Biggest drivers of uncertainty: {result.results.sensitivity.slice(0, 3).map((s) => `${s.name} (${(s.share_of_variance * 100).toFixed(0)} % of variance)`).join(', ')}
                  </p>
                )}
                <p style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                  Seed {result.seed} · {result.results.iterations.toLocaleString()} iterations · FX σ {result.assumptions.fx_volatility_pct}% ({result.assumptions.fx_volatility_source}) ·{' '}
                  {result.persisted ? 'saved to plan history' : 'not stored (no workspace)'}
                </p>
              </div>
            )}
          </>
        )}
      </PlanRequired>
    </div>
  );
};
