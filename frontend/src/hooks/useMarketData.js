/**
 * useMarketData — custom hook for fetching historical + forecast data for a commodity.
 * Encapsulates loading, error, and data state; re-fetches on commodity or language change.
 */
import { useState, useEffect, useCallback } from 'react';
import { dataService, forecastService } from '../services/api';

// Simple global client-side cache to persist fetched commodity data across tab switches
const clientCache = {};

export function useMarketData(commodity = 'pp', language = 'vi') {
  const [historicalData, setHistoricalData] = useState([]);
  const [forecastData, setForecastData] = useState([]);
  const [forecastReasoning, setForecastReasoning] = useState('');
  const [accuracyData, setAccuracyData] = useState(null);
  const [scenariosData, setScenariosData] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchData = useCallback(async (forceRefresh = false) => {
    if (!commodity || commodity === 'overview') return;
    
    const cacheKey = `${commodity}:${language}`;
    if (!forceRefresh && clientCache[cacheKey]) {
      const cached = clientCache[cacheKey];
      setHistoricalData(cached.historicalData);
      setForecastData(cached.forecastData);
      setForecastReasoning(cached.forecastReasoning);
      setAccuracyData(cached.accuracyData ?? null);
      setScenariosData(cached.scenariosData ?? null);
      setIsLoading(false);
      setError(null);
      return;
    }

    setIsLoading(true);
    setError(null);
    try {
      const [hist, forecastRes] = await Promise.all([
        dataService.getHistoricalPrices(commodity),
        forecastService.getForecast(commodity, language),
      ]);

      const r = forecastRes.reasoning;
      const reasoningObj = r || '';

      // Fetch accuracy data (commodity-independent, fetch once)
      let acc;
      try {
        acc = await forecastService.getAccuracy();
      } catch (_e) {
        // accuracy is non-critical, ignore errors
        acc = null;
      }

      // Cache the result client-side
      clientCache[cacheKey] = {
        historicalData: hist,
        forecastData: forecastRes.forecast,
        forecastReasoning: reasoningObj,
        accuracyData: acc ?? null,
        scenariosData: forecastRes.scenarios ?? null,
      };

      setHistoricalData(hist);
      setForecastData(forecastRes.forecast);
      setForecastReasoning(reasoningObj);
      setAccuracyData(acc ?? null);
      setScenariosData(forecastRes.scenarios ?? null);
    } catch (err) {
      setError(err?.response?.data?.detail || 'Không thể tải dữ liệu dự báo.');
    } finally {
      setIsLoading(false);
    }
  }, [commodity, language]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  /** Derive summary stats from the latest historical row */
  const getStats = useCallback(() => {
    if (!historicalData.length) {
      return { currentPrice: 0, change7d: 0, change7dPct: 0, signalRaw: 'Neutral' };
    }
    const priceKey = commodity === 'pp' ? 'price_pp' : commodity === 'pe' ? 'price_pe' : 'price_pvc';
    const latest = historicalData[historicalData.length - 1];
    const currentPrice = latest[priceKey] ?? 0;
    
    const index7d = Math.max(0, historicalData.length - 8);
    const row7d = historicalData[index7d];
    const price7d = row7d[priceKey] ?? currentPrice;
    
    const index30d = Math.max(0, historicalData.length - 31);
    const row30d = historicalData[index30d];
    const price30d = row30d[priceKey] ?? currentPrice;

    // Brent
    const currentBrent = latest.price_brent ?? 0;
    const brent7d = row7d.price_brent ?? currentBrent;
    
    // Freight
    const currentFreight = latest.freight_index ?? 0;
    const freight7d = row7d.freight_index ?? currentFreight;

    // Percent changes
    const m_7d = price7d !== 0 ? ((currentPrice - price7d) / price7d) * 100 : 0;
    const m_30d = price30d !== 0 ? ((currentPrice - price30d) / price30d) * 100 : 0;
    const b_7d = brent7d !== 0 ? ((currentBrent - brent7d) / brent7d) * 100 : 0;
    const f_7d = freight7d !== 0 ? ((currentFreight - freight7d) / freight7d) * 100 : 0;

    const change7d = currentPrice - price7d;
    const change7dPct = m_7d;

    // Weights (momentum short/medium, oil trend, freight trend)
    let w_m7, w_m30, w_b7, w_f7;
    if (commodity === 'pp') {
      [w_m7, w_m30, w_b7, w_f7] = [0.4, 0.2, 0.3, 0.1];
    } else if (commodity === 'pe') {
      [w_m7, w_m30, w_b7, w_f7] = [0.4, 0.2, 0.35, 0.05];
    } else { // pvc
      [w_m7, w_m30, w_b7, w_f7] = [0.3, 0.2, 0.15, 0.35];
    }

    let forecastChangePct = null;
    let targetPrice = null;
    if (forecastData && forecastData.length >= 2) {
      const first = forecastData[0]?.base;
      const last = forecastData[forecastData.length - 1]?.base;
      if (first && last) {
        forecastChangePct = ((last - first) / first) * 100;
        targetPrice = last;
      }
    }

    let signalRaw = 'Neutral';
    if (forecastChangePct != null) {
      signalRaw = forecastChangePct > 1.0
        ? 'Bullish'
        : forecastChangePct < -1.0
          ? 'Bearish'
          : 'Neutral';
    } else {
      const score = w_m7 * m_7d + w_m30 * m_30d + w_b7 * b_7d + w_f7 * f_7d;
      signalRaw = score > 0.5 ? 'Bullish' : score < -0.5 ? 'Bearish' : 'Neutral';
    }

    return {
      currentPrice,
      change7d,
      change7dPct,
      signalRaw,
      latestBrent: latest.price_brent,
      latestFreight: latest.freight_index,
      forecastChangePct,
      targetPrice,
    };
  }, [historicalData, commodity, forecastData]);

  return {
    historicalData,
    forecastData,
    forecastReasoning,
    accuracyData,
    scenariosData,
    isLoading,
    error,
    refetch: fetchData,
    getStats,
  };
}
