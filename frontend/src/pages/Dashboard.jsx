/**
 * Dashboard.jsx — Market Forecasting Dashboard
 *
 * Architecture:
 *  - Uses custom hooks: useMarketData, useMarketEvents for data fetching
 *  - Uses shared components: ReasoningPanel, EventCard, LoadingSkeleton
 *  - Tab state drives commodity selection and data refetch
 *  - Tabs: Overview (all commodities) | PP | PE | PVC
 */
import React, { useState, useEffect, useRef } from 'react';
import Highcharts from 'highcharts';
import HighchartsReact from 'highcharts-react-official';
import addHighchartsMore from 'highcharts/highcharts-more';
import {
  TrendingUp, TrendingDown, Activity, Info, Sparkles,
  RefreshCw, MessageCircle, Send, Bot
} from 'lucide-react';

import { chatService, dataService } from '../services/api';
import { useMarketData } from '../hooks/useMarketData';
import { useMarketEvents } from '../hooks/useMarketEvents';
import SuggestedQuestions from '../components/SuggestedQuestions';
import ReasoningPanel from '../components/ReasoningPanel';
import ScenarioAnalysisPanel from '../components/ScenarioAnalysisPanel';
import { renderMarkdownToHtml } from '../utils/markdown';
import EventCard from '../components/EventCard';
import { StatCardSkeleton, ChartSkeleton } from '../components/LoadingSkeleton';

if (typeof addHighchartsMore === 'function') {
  addHighchartsMore(Highcharts);
} else if (addHighchartsMore && typeof addHighchartsMore.default === 'function') {
  addHighchartsMore.default(Highcharts);
}

const ActualHighchartsReact = (typeof HighchartsReact === 'object' && HighchartsReact !== null)
  ? (HighchartsReact.default || HighchartsReact.HighchartsReact || HighchartsReact)
  : HighchartsReact;

// ─────────────────────────────────────────────
// Tab configuration
// ─────────────────────────────────────────────
const TABS = [
  { key: 'pp',       labelVi: 'Nhựa PP (Polypropylene)',   labelEn: 'PP Resin' },
];

// ─────────────────────────────────────────────
// i18n strings
// ─────────────────────────────────────────────
const TRANSLATIONS = {
  vi: {
    title: 'Bảng Theo Dõi Dự Báo Thị Trường',
    subtitle: 'Dự báo giá thời gian thực kết hợp xu hướng lịch sử và các biến vĩ mô.',
    current_price: 'Giá Giao Ngay',
    per_ton: '/ tấn',
    vs_7d: 'so với 7 ngày trước',
    ai_signal: 'Tín Hiệu AI',
    signal_Bullish: 'Tăng Giá',
    signal_Bearish: 'Giảm Giá',
    signal_Neutral: 'Đi ngang',
    signal_desc: 'Dự báo xu hướng 30 ngày tới dựa trên mô hình AI TimesFM kết hợp phân tích động lượng.',
    macro_benchmarks: 'Chỉ Số Vĩ Mô',
    brent_crude: 'Dầu thô Brent',
    freight_index: 'Cước vận tải',
    macro_desc: 'Dữ liệu thực tế mới nhất',
    forecast_outlook: 'Dự Báo Giá (30 Ngày)',
    hist: 'Giá lịch sử',
    base: 'Dự báo cơ sở',
    bull: 'Bull +10% Brent',
    bear: 'Bear -10% Brent',
    quick_chat_title: 'Hỏi Nhanh về Dữ Liệu',
    quick_chat_placeholder: 'Hỏi về giá PP, PE, xu hướng thị trường...',
    loading: 'Đang tải...',
    error: 'Không thể tải dữ liệu. Backend có đang chạy không?',
    vs_7d_ago: 'vs 7 ngày trước',
    events_title: 'Sự kiện định tính ảnh hưởng nổi bật',
    recent_events: 'Các sự kiện ảnh hưởng gần đây',
    updated: 'Cập nhật',
  },
  en: {
    title: 'Market Forecasting Dashboard',
    subtitle: 'Real-time price forecasting combining historical trends and macroeconomic variables.',
    current_price: 'Current Spot Price',
    per_ton: '/ ton',
    vs_7d: 'vs 7 days ago',
    ai_signal: 'AI Signal',
    signal_Bullish: 'Bullish',
    signal_Bearish: 'Bearish',
    signal_Neutral: 'Neutral',
    signal_desc: '30-day price trend forecast based on TimesFM AI model and time-series momentum.',
    macro_benchmarks: 'Macro Benchmarks',
    brent_crude: 'Brent Crude',
    freight_index: 'Freight Index',
    macro_desc: 'Latest actual economic indicators',
    forecast_outlook: 'Price Forecast (30-Day)',
    hist: 'Historical Price',
    base: 'Base Forecast',
    bull: 'Bull +10% Brent',
    bear: 'Bear -10% Brent',
    quick_chat_title: 'Quick Data Q&A',
    quick_chat_placeholder: 'Ask about PP, PE prices, market trends...',
    loading: 'Loading...',
    error: 'Unable to load data. Is the backend running?',
    vs_7d_ago: 'vs 7 days ago',
    events_title: 'Key Qualitative Factors Affecting Prices',
    recent_events: 'Recent Impacting Events',
    updated: 'Updated',
  },
};

// ─────────────────────────────────────────────
// Chart options builder (pure function)
// ─────────────────────────────────────────────
function buildChartOption(historicalData, forecastData, commodity, t) {
  if (!historicalData.length || !forecastData.length) return {};

  // Limit history to last 60 days to balance the 30-day forecast
  const recentHistory = historicalData.slice(-60);

  const priceKey = commodity === 'pp' ? 'price_pp' : commodity === 'pe' ? 'price_pe' : 'price_pvc';
  const histDates = recentHistory.map((d) => d.date);
  const foreDates = forecastData.map((d) => d.date);
  const allDates = [...histDates, ...foreDates];
  const histPrices = recentHistory.map((d) => d[priceKey] ?? null);
  const emptyHist = Array(recentHistory.length - 1).fill(null);
  const lastHistPrice = histPrices[histPrices.length - 1] ?? null;
  const baseForecast = [lastHistPrice, ...forecastData.map((d) => d.base ?? null)];
  const bullForecast = [lastHistPrice, ...forecastData.map((d) => d.bull ?? null)];
  const bearForecast = [lastHistPrice, ...forecastData.map((d) => d.bear ?? null)];

  return {
    chart: {
      type: 'line',
      zoomType: 'x',
      backgroundColor: 'transparent',
      style: {
        fontFamily: 'Inter, sans-serif',
      },
      panning: true,
      panKey: 'shift',
    },
    title: {
      text: null,
    },
    credits: {
      enabled: false,
    },
    xAxis: {
      categories: allDates.map(dateStr => {
        const d = new Date(dateStr);
        return d.toLocaleDateString('en-US', { day: '2-digit', month: 'short' });
      }),
      lineColor: '#cbd5e1',
      tickColor: '#cbd5e1',
      labels: {
        style: { color: '#64748b', fontSize: '10px' },
      },
      plotBands: [{
        from: recentHistory.length - 1,
        to: allDates.length - 1,
        color: 'rgba(168, 85, 247, 0.03)',
        label: {
          text: 'Dự báo 30 ngày',
          style: { color: '#a855f7', fontSize: '10px', opacity: 0.7 },
          align: 'center',
          verticalAlign: 'top',
          y: 16,
        }
      }],
    },
    yAxis: {
      title: {
        text: null,
      },
      gridLineColor: '#f1f5f9',
      labels: {
        format: '${value:.0f}',
        style: { color: '#64748b', fontSize: '10px' },
      },
      opposite: false,
    },
    tooltip: {
      shared: true,
      crosshairs: {
        width: 1,
        color: '#cbd5e1',
        dashStyle: 'Solid',
      },
      useHTML: true,
      backgroundColor: 'rgba(255, 255, 255, 0.98)',
      borderWidth: 1,
      borderColor: '#e2e8f0',
      borderRadius: 12,
      shadow: {
        color: 'rgba(0, 0, 0, 0.05)',
        offsetX: 0,
        offsetY: 4,
        opacity: 0.1,
        blur: 12,
      },
      style: {
        color: '#1f2937',
        fontSize: '11px',
      },
      formatter: function () {
        const xVal = this.x;
        let categoryName = xVal;
        if (this.points && this.points[0] && this.points[0].series && this.points[0].series.xAxis && this.points[0].series.xAxis.categories) {
          categoryName = this.points[0].series.xAxis.categories[xVal] || xVal;
        } else if (allDates && allDates[xVal]) {
          const d = new Date(allDates[xVal]);
          categoryName = d.toLocaleDateString('en-US', { day: '2-digit', month: 'short' });
        }
        let s = `<div style="font-weight:700;font-size:12px;margin-bottom:6px;color:#1e293b">${categoryName}</div>`;
        this.points.forEach(function (point) {
          if (point.y !== null && point.series.name !== 'Confidence Interval') {
            s += `<div style="display:flex;gap:12px;font-size:11px;align-items:center;margin:3px 0;">
              <span style="background:${point.color};width:8px;height:8px;border-radius:50%;display:inline-block;"></span>
              <span style="color:#64748b">${point.series.name}:</span>
              <span style="font-weight:700;margin-left:auto;color:#0f172a">$${point.y.toFixed(2)}</span>
            </div>`;
          }
        });
        return s;
      },
    },
    legend: {
      itemStyle: { color: '#64748b', fontSize: '11px', fontWeight: 'normal' },
      bottom: 0,
      margin: 15,
    },
    plotOptions: {
      series: {
        lineWidth: 3,
        marker: {
          enabled: false,
          states: {
            hover: {
              enabled: true,
              radius: 5,
            },
          },
        },
        states: {
          hover: {
            lineWidthPlus: 0.5,
          },
        },
      },
    },
    series: [
      {
        name: t.hist,
        data: histPrices,
        color: '#3b82f6',
        zIndex: 5,
        marker: {
          enabled: false,
        },
      },
      {
        name: t.base,
        data: [...emptyHist, ...baseForecast],
        color: '#a855f7',
        zIndex: 4,
        dataLabels: {
          enabled: true,
          formatter: function() {
            if (this.point.index === this.series.data.length - 1 && this.y !== null) {
              return `<span style="color:#a855f7;font-size:10px;font-weight:600">$${this.y.toFixed(0)}</span>`;
            }
            return null;
          },
          useHTML: true,
          align: 'left',
          x: 4,
          y: 0,
        },
      },
      {
        name: t.bull,
        data: [...emptyHist, ...bullForecast],
        color: '#22c55e',
        dashStyle: 'Dash',
        lineWidth: 1.5,
        zIndex: 3,
        dataLabels: {
          enabled: true,
          formatter: function() {
            if (this.point.index === this.series.data.length - 1 && this.y !== null) {
              return `<span style="color:#22c55e;font-size:10px;font-weight:600">$${this.y.toFixed(0)}</span>`;
            }
            return null;
          },
          useHTML: true,
          align: 'left',
          x: 4,
          y: 0,
        },
      },
      {
        name: t.bear,
        data: [...emptyHist, ...bearForecast],
        color: '#ef4444',
        dashStyle: 'Dash',
        lineWidth: 1.5,
        zIndex: 2,
        dataLabels: {
          enabled: true,
          formatter: function() {
            if (this.point.index === this.series.data.length - 1 && this.y !== null) {
              return `<span style="color:#ef4444;font-size:10px;font-weight:600">$${this.y.toFixed(0)}</span>`;
            }
            return null;
          },
          useHTML: true,
          align: 'left',
          x: 4,
          y: 0,
        },
      },
      {
        name: 'Confidence Interval',
        type: 'arearange',
        data: [
          ...emptyHist,
          [lastHistPrice, lastHistPrice],
          ...forecastData.map((d) => [d.bear ?? null, d.bull ?? null]),
        ],
        color: '#8b5cf6',
        fillColor: 'rgba(139, 92, 246, 0.05)',
        lineWidth: 0,
        linkedTo: ':previous',
        zIndex: 1,
        enableMouseTracking: false,
      },
    ],
  };
}

// ─────────────────────────────────────────────
// Dashboard component
// ─────────────────────────────────────────────
export default function Dashboard({ theme, language = 'vi' }) {
  const t = TRANSLATIONS[language] || TRANSLATIONS.vi;

  const [activeTab, setActiveTab]   = useState('pp');
  const commodity = 'pp'; // commodity used for data fetch

  // Overview data (prices summary for all 3 commodities)
  const [overviewData, setOverviewData] = useState(null);
  const [overviewLoading, setOverviewLoading] = useState(true);

  // Per-commodity data via custom hook
  const {
    historicalData, forecastData, forecastReasoning, accuracyData, scenariosData,
    isLoading: dataLoading, error, getStats,
  } = useMarketData(activeTab !== 'overview' ? activeTab : null, language);

  // Events via custom hook (scoped to current tab)
  const { events: marketEvents } = useMarketEvents(activeTab, 3);

  // Fetch overview on mount
  useEffect(() => {
    setOverviewLoading(true);
    dataService.getOverview()
      .then(setOverviewData)
      .catch(console.error)
      .finally(() => setOverviewLoading(false));
  }, []);

  // Chat state
  const [chatInput, setChatInput]     = useState('');
  const [chatMessages, setChatMessages] = useState([]);
  const [isChatLoading, setIsChatLoading] = useState(false);
  const chatEndRef = useRef(null);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatMessages]);

  // Reset chat messages and input when switching tabs
  useEffect(() => {
    setChatMessages([]);
    setChatInput('');
  }, [activeTab]);

  const handleSendChat = async () => {
    const msg = chatInput.trim();
    if (!msg || isChatLoading) return;
    setChatMessages((prev) => [...prev, { role: 'user', text: msg }]);
    setChatInput('');
    setIsChatLoading(true);
    try {
      const res = await chatService.sendQuery(
        msg,
        chatMessages.map((m) => ({ role: m.role, content: m.text })),
        activeTab
      );
      setChatMessages((prev) => [
        ...prev,
        { role: 'assistant', text: res.reply || res.response || '', sources: res.sources || [] },
      ]);
    } catch {
      setChatMessages((prev) => [
        ...prev,
        { role: 'assistant', text: t.error },
      ]);
    } finally {
      setIsChatLoading(false);
    }
  };

  const stats = activeTab !== 'overview' ? getStats() : null;
  const chartOption = activeTab !== 'overview'
    ? buildChartOption(historicalData, forecastData, activeTab, t)
    : {};

  if (error) {
    return (
      <div className="flex items-center justify-center h-64 text-rose-500 font-medium gap-2">
        <Info className="h-5 w-5" />
        {error}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* ── Page header + Tabs ─────────────────────────────── */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold font-display text-gray-900 my-0 flex items-center gap-2">
            {t.title}
            <Activity className="h-6 w-6 text-blue-500 animate-pulse" />
          </h1>
          <p className="text-gray-500 text-sm mt-1">{t.subtitle}</p>
        </div>
        <div className="flex bg-gray-100 p-1 rounded-xl w-fit border border-gray-200 flex-wrap gap-0.5">
          {TABS.map((tab) => (
            <button
              key={tab.key}
              id={`tab-${tab.key}`}
              onClick={() => setActiveTab(tab.key)}
              className={`px-3 py-2 rounded-lg font-medium text-sm transition-all ${
                activeTab === tab.key
                  ? 'bg-white text-blue-600 shadow-sm'
                  : 'text-gray-600 hover:text-gray-900'
              }`}
            >
              {language === 'vi' ? tab.labelVi : tab.labelEn}
            </button>
          ))}
        </div>
      </div>

      {/* ── Overview Tab ───────────────────────────────────── */}
      {activeTab === 'overview' && (
        <div className="space-y-6 animate-fade-in">
          {/* Commodity summary cards */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {overviewLoading
              ? [1, 2, 3].map((k) => <StatCardSkeleton key={k} />)
              : ['pp', 'pe', 'pvc'].map((c) => {
                  const d = overviewData?.[c];
                  if (!d) return null;
                  const isUp = d.change_7d_pct >= 0;
                  return (
                    <div key={c} className="glass-effect p-6 rounded-2xl hover:shadow-lg transition-shadow">
                      <div className="flex justify-between items-start">
                        <span className="text-gray-400 text-xs font-semibold uppercase tracking-wider">
                          {d.label} Resin
                        </span>
                        <span className={`text-xs font-bold px-2 py-0.5 rounded-full ${
                          d.signal === 'Bullish' ? 'bg-emerald-100 text-emerald-600' :
                          d.signal === 'Bearish' ? 'bg-rose-100 text-rose-600' :
                          'bg-amber-100 text-amber-600'
                        }`}>
                          {d.signal === 'Bullish' ? '▲' : d.signal === 'Bearish' ? '▼' : '—'} {d.signal}
                        </span>
                      </div>
                      <div className="mt-4 flex justify-between items-end">
                        <div>
                          <div className="text-3xl font-bold text-gray-900">
                            ${d.price?.toLocaleString('en-US', { minimumFractionDigits: 2 })}
                            <span className="text-sm font-normal text-gray-500 ml-1">/ton</span>
                          </div>
                          <div className={`mt-2 text-sm font-semibold flex items-center gap-1 ${isUp ? 'text-emerald-500' : 'text-rose-500'}`}>
                            {isUp ? '↑' : '↓'} {Math.abs(d.change_7d_pct).toFixed(2)}%
                            <span className="text-gray-400 font-normal text-xs ml-1">{t.vs_7d_ago}</span>
                          </div>
                        </div>
                        <div className="text-[10px] text-gray-400 font-medium whitespace-nowrap bg-gray-50/50 px-1.5 py-0.5 rounded border border-gray-100">
                          Nguồn: Platts / ChemOrbis Asia
                        </div>
                      </div>
                    </div>
                  );
                })
            }
          </div>

          {/* Feedstock strip */}
          {overviewData && (
            <div className="glass-effect p-4 rounded-2xl flex flex-wrap gap-6 items-center">
              <div>
                <span className="text-gray-400 text-xs uppercase tracking-wider block mb-0.5">Brent Crude <span className="text-[10px] text-gray-400 font-normal">(Nguồn: EIA)</span></span>
                <div className="font-bold text-gray-800">${overviewData.brent?.toFixed(2)}/bbl</div>
              </div>
              <div>
                <span className="text-gray-400 text-xs uppercase tracking-wider block mb-0.5">Freight Index <span className="text-[10px] text-gray-400 font-normal">(Ước tính từ BDRY ETF / BDRY ETF proxy)</span></span>
                <div className="font-bold text-gray-800">${overviewData.freight?.toFixed(0)}/FEU</div>
              </div>
              <div className="ml-auto text-xs text-gray-400">
                {t.updated}: {overviewData.date}
              </div>
            </div>
          )}

          {/* Qualitative events grid */}
          {marketEvents.length > 0 && (
            <div className="space-y-4 pt-2">
              <h3 className="text-xs font-bold text-gray-800 uppercase tracking-wider my-0">
                {t.events_title}
              </h3>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                {marketEvents.map((ev, i) => (
                  <EventCard key={ev.id || i} event={ev} variant="card" />
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* ── Commodity Tab (PP / PE / PVC) ──────────────────── */}
      {activeTab !== 'overview' && (
        <div className="space-y-6 animate-fade-in">
          {/* 3 stat cards */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {/* Current Price */}
            <div className="glass-effect p-6 rounded-2xl glow-primary hover-scale">
              <div className="flex justify-between items-start">
                <span className="text-gray-400 text-xs font-semibold uppercase tracking-wider">{t.current_price}</span>
                <span className="p-1.5 rounded-lg bg-blue-500/10 text-blue-500">
                  <Sparkles className="h-4 w-4" />
                </span>
              </div>
              <div className="mt-4">
                {dataLoading ? <StatCardSkeleton /> : (
                  <>
                    <div className="text-3xl font-bold font-display text-gray-900">
                      ${stats?.currentPrice?.toLocaleString('en-US', { minimumFractionDigits: 2 }) || '0.00'}
                      <span className="text-sm font-normal text-gray-500 ml-1">{t.per_ton}</span>
                    </div>
                    <div className="flex justify-between items-end mt-2 flex-wrap gap-2">
                      <div className="flex items-center gap-1.5">
                        {(stats?.change7d ?? 0) >= 0 ? (
                          <span className="text-emerald-500 flex items-center text-sm font-semibold bg-emerald-500/10 px-2 py-0.5 rounded-md">
                            <TrendingUp className="h-3.5 w-3.5 mr-0.5" />
                            +${stats?.change7d?.toFixed(2)} (+{stats?.change7dPct?.toFixed(2)}%)
                          </span>
                        ) : (
                          <span className="text-rose-500 flex items-center text-sm font-semibold bg-rose-500/10 px-2 py-0.5 rounded-md">
                            <TrendingDown className="h-3.5 w-3.5 mr-0.5" />
                            -${Math.abs(stats?.change7d ?? 0).toFixed(2)} ({stats?.change7dPct?.toFixed(2)}%)
                          </span>
                        )}
                        <span className="text-gray-400 text-xs">{t.vs_7d}</span>
                      </div>
                      <div className="text-[10px] text-gray-400 font-medium bg-gray-50/50 px-1.5 py-0.5 rounded border border-gray-100">
                        Nguồn: Platts / ChemOrbis Asia
                      </div>
                    </div>
                  </>
                )}
              </div>
            </div>

            {/* AI Signal */}
            <div className="glass-effect p-6 rounded-2xl glow-primary hover-scale">
              <div className="flex justify-between items-start">
                <span className="text-gray-400 text-xs font-semibold uppercase tracking-wider">{t.ai_signal}</span>
                <span className="flex h-2.5 w-2.5 relative">
                  <span className={`animate-ping absolute inline-flex h-full w-full rounded-full opacity-75 ${
                    stats?.signalRaw === 'Bullish' ? 'bg-emerald-400' : stats?.signalRaw === 'Bearish' ? 'bg-rose-400' : 'bg-amber-400'
                  }`} />
                  <span className={`relative inline-flex rounded-full h-2.5 w-2.5 ${
                    stats?.signalRaw === 'Bullish' ? 'bg-emerald-500' : stats?.signalRaw === 'Bearish' ? 'bg-rose-500' : 'bg-amber-500'
                  }`} />
                </span>
              </div>
              <div className="mt-4">
                {dataLoading ? <StatCardSkeleton /> : (
                  <>
                    <div className={`text-3xl font-extrabold font-display tracking-tight flex items-baseline gap-2 ${
                      stats?.signalRaw === 'Bullish' ? 'text-emerald-500' : stats?.signalRaw === 'Bearish' ? 'text-rose-500' : 'text-amber-500'
                    }`}>
                      <span>{t[`signal_${stats?.signalRaw}`] || stats?.signalRaw}</span>
                      {stats?.forecastChangePct != null && (
                        <span className="text-lg font-bold">
                          ({stats.forecastChangePct >= 0 ? '+' : ''}{stats.forecastChangePct.toFixed(2)}%)
                        </span>
                      )}
                    </div>
                    <div className="text-gray-500 text-xs mt-2.5 space-y-1.5">
                      <p className="flex items-start gap-1">
                        <Info className="h-3.5 w-3.5 shrink-0 text-gray-400 mt-0.5" />
                        <span>{t.signal_desc}</span>
                      </p>
                      {stats?.forecastChangePct != null && stats?.targetPrice != null && (
                        <p className="pl-4.5 text-[11px] text-gray-400 font-medium">
                          {language === 'vi'
                            ? `Giá hiện tại: $${stats.currentPrice?.toFixed(2)} → Dự báo 30d: $${stats.targetPrice?.toFixed(2)}/tấn.`
                            : `Current spot: $${stats.currentPrice?.toFixed(2)} → 30d target: $${stats.targetPrice?.toFixed(2)}/ton.`}
                        </p>
                      )}
                    </div>
                  </>
                )}
              </div>
            </div>

            {/* Macro */}
            <div className="glass-effect p-6 rounded-2xl glow-primary hover-scale">
              <div className="flex justify-between items-start">
                <span className="text-gray-400 text-xs font-semibold uppercase tracking-wider">{t.macro_benchmarks}</span>
                <span className="p-1.5 rounded-lg bg-indigo-500/10 text-indigo-500">
                  <Activity className="h-4 w-4" />
                </span>
              </div>
              <div className="mt-4 space-y-2">
                {dataLoading ? (
                  <><div className="h-5 w-full bg-gray-100 rounded animate-pulse" /><div className="h-5 w-3/4 bg-gray-100 rounded animate-pulse" /></>
                ) : (
                  <>
                    <div className="flex justify-between items-center">
                      <span className="text-gray-500 text-sm font-medium">{t.brent_crude} <span className="text-[10px] text-gray-400 font-normal ml-0.5">(Nguồn: EIA)</span></span>
                      <span className="font-semibold text-gray-800">${stats?.latestBrent?.toFixed(2)}/bbl</span>
                    </div>
                    <div className="flex justify-between items-center">
                      <span className="text-gray-500 text-sm font-medium">{t.freight_index} <span className="text-[10px] text-gray-400 font-normal ml-0.5">(Proxy BDRY ETF)</span></span>
                      <span className="font-semibold text-gray-800">${stats?.latestFreight?.toFixed(0)}/FEU</span>
                    </div>
                    <div className="h-0.5 bg-gray-100 my-1" />
                    <div className="text-[10px] text-gray-400 text-right">{t.macro_desc}</div>
                  </>
                )}
              </div>
            </div>
          </div>

          {/* Forecast Chart */}
          <div className="glass-effect p-6 rounded-2xl">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-semibold text-gray-900">{t.forecast_outlook}</h3>
              {dataLoading && (
                <span className="flex items-center gap-1.5 text-xs text-blue-500 font-semibold bg-blue-500/10 px-2.5 py-1 rounded-full">
                  <RefreshCw className="h-3 w-3 animate-spin" />
                  {t.loading}
                </span>
              )}
            </div>

            {/* Accuracy badge */}
            {accuracyData && commodity && accuracyData[commodity.toUpperCase()] && (() => {
              const acc = accuracyData[commodity.toUpperCase()];
              const mape = acc.overall_mape;
              const accuracy = mape != null ? (100 - mape).toFixed(1) : null;
              return accuracy ? (
                <div style={{
                  display: 'inline-flex', alignItems: 'center', gap: '6px',
                  background: 'rgba(34,197,94,0.1)', border: '1px solid rgba(34,197,94,0.3)',
                  borderRadius: '20px', padding: '4px 12px', marginBottom: '8px',
                  fontSize: '0.75rem', color: '#22c55e',
                }}>
                  <span>✓</span>
                  <span>Độ chính xác: <strong>{accuracy}%</strong></span>
                  <span style={{color: '#64748b'}}> ({acc.data_points} ngày dữ liệu)</span>
                </div>
              ) : null;
            })()}

            <div className="h-[280px] md:h-[420px] w-full">
              {!dataLoading && historicalData.length > 0 && forecastData.length > 0 ? (
                <ActualHighchartsReact
                  highcharts={Highcharts}
                  options={chartOption}
                  containerProps={{ style: { height: '100%', width: '100%' } }}
                  key={`${activeTab}-${language}`}
                />
              ) : (
                <ChartSkeleton height="h-full" />
              )}
            </div>

            {/* AI Reasoning — full, no token limit */}
            {forecastReasoning && (
              <ReasoningPanel
                reasoning={forecastReasoning}
                language={language}
              />
            )}

            {/* Recent events for this commodity */}
            {marketEvents.length > 0 && (
              <div className="mt-4 p-4 bg-gray-50/50 border border-gray-200/50 rounded-xl animate-fade-in shadow-sm">
                <h4 className="text-[10px] font-bold text-gray-500 uppercase tracking-wider mb-3 leading-none">
                  {t.recent_events}
                </h4>
                <div className="space-y-3">
                  {marketEvents.map((ev, i) => (
                    <EventCard key={ev.id || i} event={ev} variant="row" />
                  ))}
                </div>
              </div>
            )}

            {/* Scenario analysis panel */}
            {scenariosData && <ScenarioAnalysisPanel scenarios={scenariosData} language={language} />}
          </div>

          {/* Quick Chat */}
          <div className="glass-effect p-6 rounded-2xl">
            <h3 className="text-lg font-semibold text-gray-900 flex items-center gap-2 mb-4">
              <MessageCircle className="h-5 w-5 text-indigo-500" />
              {t.quick_chat_title}
            </h3>

            {chatMessages.length > 0 && (
              <div className="mb-4 max-h-64 overflow-y-auto space-y-3 pr-1">
                {chatMessages.map((msg, i) => (
                  <div key={i} className={`flex gap-2 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                    {msg.role === 'assistant' && (
                      <div className="p-1.5 bg-indigo-100 rounded-full text-indigo-600 h-7 w-7 flex items-center justify-center shrink-0 mt-0.5">
                        <Bot className="h-4 w-4" />
                      </div>
                    )}
                    <div className="max-w-[80%] flex flex-col gap-1">
                      <div
                        className={`px-3.5 py-2.5 rounded-2xl text-sm leading-relaxed ${
                          msg.role === 'user'
                            ? 'bg-blue-600 text-white rounded-tr-sm'
                            : 'bg-gray-100 text-gray-800 rounded-tl-sm'
                        }`}
                        dangerouslySetInnerHTML={
                          msg.role === 'assistant'
                            ? { __html: renderMarkdownToHtml(msg.text) }
                            : undefined
                        }
                      >
                        {msg.role === 'user' ? msg.text : undefined}
                      </div>
                      {msg.role === 'assistant' && msg.sources?.length > 0 && (
                        <div className="flex flex-col gap-1 px-1">
                          {msg.sources.map((src, si) => (
                            <span key={si} className="text-[10px] text-gray-400 bg-gray-50 border border-gray-200 px-2 py-0.5 rounded-full">
                              📎 {src}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
                {isChatLoading && (
                  <div className="flex gap-2 justify-start">
                    <div className="p-1.5 bg-indigo-100 rounded-full text-indigo-600 h-7 w-7 flex items-center justify-center shrink-0">
                      <Bot className="h-4 w-4" />
                    </div>
                    <div className="bg-gray-100 px-4 py-2.5 rounded-2xl rounded-tl-sm flex gap-1 items-center">
                      {[0, 150, 300].map((delay) => (
                        <span key={delay} className="w-1.5 h-1.5 bg-gray-400 rounded-full animate-bounce" style={{ animationDelay: `${delay}ms` }} />
                      ))}
                    </div>
                  </div>
                )}
                <div ref={chatEndRef} />
              </div>
            )}

            {chatMessages.length === 0 && (
              <SuggestedQuestions language={language} onSelect={(q) => setChatInput(q)} />
            )}

            <div className="flex gap-2">
              <input
                type="text"
                id="chat-input"
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSendChat()}
                placeholder={t.quick_chat_placeholder}
                className="flex-1 px-4 py-2.5 rounded-xl border border-gray-200 bg-gray-50 text-sm text-gray-800 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-indigo-400 focus:border-transparent transition"
              />
              <button
                id="chat-send"
                onClick={handleSendChat}
                disabled={!chatInput.trim() || isChatLoading}
                className="px-4 py-2.5 bg-indigo-600 hover:bg-indigo-700 disabled:bg-gray-200 disabled:text-gray-400 text-white rounded-xl transition flex items-center gap-1.5 text-sm font-medium"
              >
                <Send className="h-4 w-4" />
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
