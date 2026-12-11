import type { CurrencyCode, CurrencyRate } from '../types';
import { SUPPORTED_CURRENCIES } from '../data/countriesData';
import { ApiService, type FxRateResponse } from './apiService';

// Mutable working cache initialized from verified baseline currencies
let currentRates: Record<string, CurrencyRate> = { ...SUPPORTED_CURRENCIES };
let fxMetadata = {
  date: '2026-10-14',
  source: 'Central Bank Reference Benchmarks',
  disclaimer: 'Reference exchange rates for planning purposes; not a guaranteed financial execution rate.',
  isLive: false,
};

export class CurrencyService {
  public static getRates(): Record<string, CurrencyRate> {
    return currentRates;
  }

  public static getRate(code: CurrencyCode): CurrencyRate {
    return currentRates[code] || currentRates['USD'];
  }

  public static getFxMetadata() {
    return fxMetadata;
  }

  /**
   * Updates rate table with live rates from backend / Frankfurter ECB API.
   */
  public static updateRatesFromApi(fxData: FxRateResponse) {
    if (!fxData || !fxData.rates) return;

    // We can standardize rates relative to USD base
    // If base was USD, rates are directly rateToUSD = rate, rateFromUSD = 1 / rate
    // If base was INR, rates are relative to INR
    const base = fxData.base.toUpperCase();
    const rates = fxData.rates;

    const usdRateInBase = rates['USD'] || (base === 'USD' ? 1.0 : undefined);

    if (usdRateInBase && usdRateInBase > 0) {
      Object.entries(rates).forEach(([currCode, rateInBase]) => {
        const rateToUSD = rateInBase / usdRateInBase;
        const rateFromUSD = rateToUSD > 0 ? 1.0 / rateToUSD : 0;

        const existing = currentRates[currCode];
        if (existing) {
          currentRates[currCode] = {
            ...existing,
            rateToUSD,
            rateFromUSD,
            lastUpdated: `${fxData.date} (Live ECB Reference)`,
            source: fxData.source,
          };
        }
      });
    }

    fxMetadata = {
      date: fxData.date,
      source: fxData.source,
      disclaimer: fxData.disclaimer,
      isLive: true,
    };
  }

  /**
   * Synchronize exchange rates with the backend API.
   */
  public static async syncLiveRates(): Promise<boolean> {
    try {
      const fxData = await ApiService.getLatestFxRates('USD');
      if (fxData && fxData.rates) {
        this.updateRatesFromApi(fxData);
        return true;
      }
    } catch (err) {
      // Fallback silently to baseline benchmarks
      console.warn('CurrencyService: unable to fetch live FX rates, using reference benchmarks:', err);
    }
    return false;
  }

  /**
   * Convert amount from source currency to target currency via USD base
   */
  public static convert(amount: number, from: CurrencyCode, to: CurrencyCode): number {
    if (from === to) return amount;
    const fromRate = this.getRate(from);
    const toRate = this.getRate(to);

    // Convert from source to USD
    const amountInUSD = amount * fromRate.rateFromUSD;
    // Convert from USD to target
    const result = amountInUSD * toRate.rateToUSD;
    return result;
  }

  /**
   * Format currency nicely with symbol
   */
  public static format(
    amount: number,
    code: CurrencyCode,
    compact: boolean = false
  ): string {
    const rate = this.getRate(code);
    const symbol = rate.symbol;

    if (compact) {
      if (code === 'INR') {
        if (amount >= 10000000) return `${symbol}${(amount / 10000000).toFixed(2)} Cr`;
        if (amount >= 100000) return `${symbol}${(amount / 100000).toFixed(1)} L`;
      }
      if (amount >= 1000000) return `${symbol}${(amount / 1000000).toFixed(2)}M`;
      if (amount >= 1000) return `${symbol}${(amount / 1000).toFixed(1)}K`;
    }

    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: code === 'INR' ? 'INR' : code,
      currencyDisplay: 'narrowSymbol',
      maximumFractionDigits: 0,
    }).format(amount);
  }
}

