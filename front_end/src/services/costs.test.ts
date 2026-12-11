import { describe, expect, it } from 'vitest';
import { COUNTRIES_DATA } from '../data/countriesData';
import { createBlankPlan } from '../data/planDefaults';
import { SAMPLE_PLAN } from '../test/fixtures';
import { CostCalculatorService } from './costCalculator';
import { CurrencyService } from './currencyService';
import { LabourService } from './labourService';
import { TaxService } from './taxService';

const usd = (amount: number, from: 'SGD' | 'AED') => CurrencyService.convert(amount, from, 'USD');

describe('corporate tax against hand-worked examples', () => {
  it('Singapore: S$300,000 profit leaves S$197,500 taxable after the partial exemption', () => {
    // exempt = 75% x 10,000 + 50% x 190,000 = 102,500 -> 197,500 x 17% = S$33,575
    const r = TaxService.estimateTaxes('SG', usd(300_000, 'SGD'));
    expect(r.estimatedAnnualTaxUSD).toBeCloseTo(usd(33_575, 'SGD'), -1);
    expect(r.effectiveTaxRatePercent).toBeCloseTo(11.2, 1);
  });

  it('UAE: 0% up to AED 375,000, then 9% on the excess', () => {
    expect(TaxService.estimateTaxes('AE', usd(375_000, 'AED')).estimatedAnnualTaxUSD).toBe(0);
    // (1,000,000 - 375,000) x 9% = AED 56,250
    expect(TaxService.estimateTaxes('AE', usd(1_000_000, 'AED')).estimatedAnnualTaxUSD).toBeCloseTo(usd(56_250, 'AED'), -1);
  });

  it('Germany: about 30% combined, and never a tax on a loss', () => {
    expect(TaxService.estimateTaxes('DE', 100_000).estimatedAnnualTaxUSD).toBe(30_000);
    for (const code of ['SG', 'AE', 'DE']) expect(TaxService.estimateTaxes(code, -50_000).estimatedAnnualTaxUSD).toBe(0);
  });
});

describe('first-year cost', () => {
  it.each(['SG', 'AE', 'DE'])('%s equals one-time items + 12 x monthly items + annual items', (code) => {
    const c = CostCalculatorService.calculatePlanCosts(SAMPLE_PLAN, COUNTRIES_DATA[code]);
    const sum = (period: string) => c.items.filter((i) => i.period === period).reduce((t, i) => t + i.amountUSD, 0);
    expect(c.firstYearTotalUSD).toBeCloseTo(sum('one-time') + 12 * sum('monthly') + sum('annual'), 4);
  });

  it('splits the total into waterfall parts that add up (the simulator starts from them)', () => {
    const c = CostCalculatorService.calculatePlanCosts(SAMPLE_PLAN, COUNTRIES_DATA.SG);
    expect(c.waterfall.reduce((t, w) => t + w.amountUSD, 0)).toBeCloseTo(c.firstYearTotalUSD, 4);
  });

  it('stays a number when revenue is missing', () => {
    const plan = createBlankPlan();
    plan.profile.annualRevenueUSD = undefined as unknown as number;
    expect(Number.isFinite(CostCalculatorService.calculatePlanCosts(plan, COUNTRIES_DATA.SG).firstYearTotalUSD)).toBe(true);
  });

  it('charges no Singapore levy for Employment Pass roles', () => {
    const base = SAMPLE_PLAN.workforce[0];
    const role = (name: string) => ({ ...base, role: name, count: 3, preference: 'Foreign employee' }) as typeof base;
    expect(LabourService.countLevyWorkers([role('Software / IT')])).toBe(0);
    expect(LabourService.countLevyWorkers([role('Customer Support')])).toBe(3);
  });

  it('does not call estimates official fees', () => {
    const c = CostCalculatorService.calculatePlanCosts(SAMPLE_PLAN, COUNTRIES_DATA.SG);
    for (const id of ['tax_annual', 'emp_contrib']) {
      expect(c.items.find((i) => i.id === id)).toMatchObject({ isOfficialFee: false, sourceType: 'Model Estimate' });
    }
  });
});
