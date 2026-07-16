import React from 'react';
import { Sparkles, BookOpen, ExternalLink, TrendingUp, TrendingDown, LineChart } from 'lucide-react';
import { renderMarkdownToHtml } from '../utils/markdown';

// ─────────────────────────────────────────────
// Component
// ─────────────────────────────────────────────
const getSources = (lang) => [
  { 
    label: lang === 'vi' ? 'Dalian Commodity Exchange (Giá tương lai DCE - Trung Quốc)' : 'Dalian Commodity Exchange (DCE China Futures)', 
    url: 'https://finance.sina.com.cn/futures/quotes/PP0.shtml' 
  },
  { 
    label: lang === 'vi' ? 'plasticportal.eu (Giá spot hàng tuần Châu Âu)' : 'plasticportal.eu (CE Europe Weekly Spot)', 
    url: 'https://www.plasticportal.eu/price-reports' 
  },
  { label: 'EIA — Brent Crude', url: 'https://www.eia.gov/dnav/pet/hist/RBRTED.htm' },
  { label: 'Drewry WCI', url: 'https://www.drewry.co.uk/supply-chain-advisors/supply-chain-expertise/world-container-index-assessed-by-drewry' },
  { label: 'FRED WPU066 — Plastics PPI', url: 'https://fred.stlouisfed.org/series/WPU066' },
];

export default function ReasoningPanel({ reasoning, title = 'AI Market Reasoning', language = 'vi' }) {
  if (!reasoning) return null;

  const [activeTab, setActiveTab] = React.useState('base');
  const sources = getSources(language);

  const isObject = typeof reasoning === 'object' && reasoning !== null;
  const displayText = isObject ? (reasoning[activeTab] || '') : reasoning;

  return (
    <div className="mt-5 rounded-2xl border border-indigo-100/60 bg-gradient-to-br from-indigo-50/60 to-white shadow-sm overflow-hidden animate-fade-in">
      {/* Header */}
      <div className="flex items-center gap-2.5 px-5 py-3 bg-indigo-600/5 border-b border-indigo-100/50">
        <div className="p-1.5 bg-indigo-600/10 rounded-lg text-indigo-600">
          <Sparkles className="h-4 w-4 animate-pulse" />
        </div>
        <h4 className="text-[11px] font-bold text-gray-800 uppercase tracking-wider leading-none flex-1">
          {title}
        </h4>
        <span className="text-[9px] font-medium text-indigo-500 bg-indigo-50 border border-indigo-200/60 px-2 py-0.5 rounded-full">
          TimesFM 2.5 + XGBoost
        </span>
      </div>

      {/* Tabs bar */}
      {isObject && (
        <div className="flex bg-gray-50/80 border-b border-gray-100 p-1.5 gap-1.5">
          <button
            onClick={() => setActiveTab('base')}
            className={`flex-1 py-1.5 rounded-lg text-[10px] font-bold uppercase tracking-wider transition-all border flex items-center justify-center gap-1 ${
              activeTab === 'base'
                ? 'bg-purple-500 text-white border-purple-500 shadow-sm'
                : 'text-gray-500 bg-white border-gray-200 hover:text-gray-800'
            }`}
          >
            <LineChart className="h-3 w-3" />
            {language === 'vi' ? 'Kịch bản cơ sở' : 'Base Scenario'}
          </button>
          <button
            onClick={() => setActiveTab('bull')}
            className={`flex-1 py-1.5 rounded-lg text-[10px] font-bold uppercase tracking-wider transition-all border flex items-center justify-center gap-1 ${
              activeTab === 'bull'
                ? 'bg-emerald-500 text-white border-emerald-500 shadow-sm'
                : 'text-gray-500 bg-white border-gray-200 hover:text-gray-800'
            }`}
          >
            <TrendingUp className="h-3 w-3" />
            {language === 'vi' ? 'Tăng giá (Bullish)' : 'Bullish'}
          </button>
          <button
            onClick={() => setActiveTab('bear')}
            className={`flex-1 py-1.5 rounded-lg text-[10px] font-bold uppercase tracking-wider transition-all border flex items-center justify-center gap-1 ${
              activeTab === 'bear'
                ? 'bg-rose-500 text-white border-rose-500 shadow-sm'
                : 'text-gray-500 bg-white border-gray-200 hover:text-gray-800'
            }`}
          >
            <TrendingDown className="h-3 w-3" />
            {language === 'vi' ? 'Giảm giá (Bearish)' : 'Bearish'}
          </button>
        </div>
      )}

      {/* Reasoning body */}
      <div
        className="px-5 py-4 text-xs text-gray-700 space-y-1 leading-relaxed"
        dangerouslySetInnerHTML={{ __html: renderMarkdownToHtml(displayText) }}
      />

      {/* Sources footer */}
      <div className="px-5 py-3 border-t border-gray-100 bg-gray-50/50">
        <div className="flex items-center gap-1.5 mb-2">
          <BookOpen className="h-3 w-3 text-gray-400" />
          <span className="text-[9px] font-bold text-gray-400 uppercase tracking-widest">
            {language === 'vi' ? 'Nguồn dữ liệu' : 'Data Sources'}
          </span>
        </div>
        <div className="flex flex-wrap gap-2">
          {sources.map((src, i) => (
            src.url ? (
              <a
                key={i}
                href={src.url}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center gap-1 text-[10px] text-indigo-600 bg-indigo-50 hover:bg-indigo-100 border border-indigo-200/60 px-2 py-0.5 rounded-full transition-colors"
              >
                {src.label}
                <ExternalLink className="h-2.5 w-2.5" />
              </a>
            ) : (
              <span key={i} className="text-[10px] text-gray-500 bg-gray-100 border border-gray-200/60 px-2 py-0.5 rounded-full">
                {src.label}
              </span>
            )
          ))}
        </div>
      </div>
    </div>
  );
}
