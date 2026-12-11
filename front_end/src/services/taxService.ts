import { COUNTRIES_DATA } from '../data/countriesData';
import { CurrencyService } from './currencyService';

const toUSD = (amount: number, from: 'SGD' | 'AED') => CurrencyService.convert(amount, from, 'USD');

export interface TaxEstimateResult {
  countryCode: string;
  headlineCorpTaxRate: number;
  vatGstRate: number;
  effectiveTaxRatePercent: number;
  estimatedAnnualTaxUSD: number;
  qualifyingIncentives: string[];
  exemptionsSummary: string;
  taxSourceNote: string;
}

export class TaxService {
  public static getTaxMetrics(countryCode: string) {
    const data = COUNTRIES_DATA[countryCode] || COUNTRIES_DATA['SG'];
    return data.tax;
  }

  public static estimateTaxes(
    countryCode: string,
    estimatedAnnualProfitUSD: number
  ): TaxEstimateResult {
    const data = COUNTRIES_DATA[countryCode] || COUNTRIES_DATA['SG'];
    const profit = Number.isFinite(estimatedAnnualProfitUSD) ? Math.max(0, estimatedAnnualProfitUSD) : 0;

    let effectiveTaxRate = data.corporateTaxRate;
    let estimatedAnnualTaxUSD = 0;
    let qualifyingIncentives: string[] = [];
    let exemptionsSummary = '';
    const taxSourceNote = `Official statutory tax framework: ${data.tax.taxComplexity} compliance jurisdiction.`;

    if (countryCode === 'SG') {
      // IRAS partial exemption: 75% of the first S$10,000 and 50% of the next S$190,000.
      // The larger start-up exemption needs an individual holding at least 10% of the shares,
      // so a subsidiary wholly owned by the foreign parent does not qualify.
      const firstBand = toUSD(10_000, 'SGD');
      const secondBand = toUSD(190_000, 'SGD');
      const exempt = 0.75 * Math.min(profit, firstBand) + 0.5 * Math.min(Math.max(0, profit - firstBand), secondBand);
      estimatedAnnualTaxUSD = Math.round((profit - exempt) * 0.17);
      effectiveTaxRate = profit > 0 ? Math.round((estimatedAnnualTaxUSD / profit) * 1000) / 10 : 0;

      qualifyingIncentives = [
        'Partial Tax Exemption: 75% off first S$10k, 50% off next S$190k (all companies)',
        'Start-up Tax Exemption: 75% off first S$100k, 50% off next S$100k for 3 years, only if an individual holds at least 10% of the shares',
        'Section 13(8) Foreign-Sourced Income Exemption (0% tax on overseas dividend repatriation)',
        'Enterprise Innovation Scheme (EIS): 400% tax deduction on qualifying R&D expenditure',
      ];
      exemptionsSummary = 'Uses the IRAS partial tax exemption, because a subsidiary wholly owned by a foreign parent does not qualify for the start-up exemption.';
    } else if (countryCode === 'AE') {
      // UAE: 0% up to AED 375,000 (~$102k USD), 9% on excess.
      // 0% on qualifying Free Zone income
      const thresholdUSD = toUSD(375_000, 'AED');
      if (profit <= thresholdUSD) {
        estimatedAnnualTaxUSD = 0;
        effectiveTaxRate = 0;
      } else {
        const taxable = profit - thresholdUSD;
        estimatedAnnualTaxUSD = Math.round(taxable * 0.09);
        effectiveTaxRate =
          Math.round((estimatedAnnualTaxUSD / profit) * 1000) / 10;
      }

      qualifyingIncentives = [
        'Small Business Relief: 0% tax if elected and revenue is up to AED 3,000,000, for tax periods ending by 31 December 2029',
        'Qualifying Free Zone Person (QFZP): 0% corporate tax on foreign and qualifying wholesale transactions',
        '0% Personal Income Tax on founders and employees',
      ];
      exemptionsSummary = 'Profits under AED 375k are completely 0% corporate taxed. Freezone entities with qualifying trade enjoy 0% corporate tax.';
    } else {
      // Germany: ~30% total (15% Corp + 5.5% Solidarität + ~14% Gewerbesteuer)
      estimatedAnnualTaxUSD = Math.round(profit * 0.30);
      effectiveTaxRate = 30.0;
      qualifyingIncentives = [
        'Research Allowance (Forschungszulage): Up to €1,000,000 annual tax credit for R&D personnel',
        'Loss Carryforward (Verlustvortrag): Offset early-year startup setup losses against future taxable profits',
      ];
      exemptionsSummary = 'Combined statutory rate is ~30% (Körperschaftsteuer + Gewerbesteuer). Early-stage operational losses can be carried forward indefinitely.';
    }

    return {
      countryCode,
      headlineCorpTaxRate: data.corporateTaxRate,
      vatGstRate: data.vatGstRate,
      effectiveTaxRatePercent: effectiveTaxRate,
      estimatedAnnualTaxUSD,
      qualifyingIncentives,
      exemptionsSummary,
      taxSourceNote,
    };
  }
}
