import React, { useState, useEffect, useRef, useMemo, Suspense } from 'react';
import {
  UploadCloud,
  Search,
  Filter,
  FileText,
  Calendar,
  MapPin,
  CheckCircle,
  AlertCircle,
  AlertTriangle,
  Info,
  ChevronRight,
  TrendingUp,
  RefreshCw,
  DollarSign,
  BarChart3,
  Box,
  Ship,
  Sliders,
  Sparkles,
  Calculator,
  ArrowRight,
  X,
  BrainCircuit,
  Activity,
  Bot,
  Database
} from 'lucide-react';
import { documentService, marketIntelligenceService, chatService } from '../services/api';
import { PageLoadingSkeleton } from '../components/LoadingSkeleton';

import { TAB_COMPONENTS as INTEL_TABS } from './intelligence/tabs';

const TAB_COMPONENTS = INTEL_TABS;

const commodityOptions = [
  { value: 'PP', label: 'Nhựa PP (Polypropylene)' }
];

const impactOptions = [
  { value: 'All', label: 'Tất cả tác động' },
  { value: 'Bullish', label: 'Tăng giá (Bullish)' },
  { value: 'Bearish', label: 'Giảm giá (Bearish)' },
  { value: 'Neutral', label: 'Trung lập' }
];

const severityOptions = [
  { value: 'All', label: 'Tất cả mức độ' },
  { value: 'High', label: 'Mức độ Cao' },
  { value: 'Medium', label: 'Mức độ Trung bình' },
  { value: 'Low', label: 'Mức độ Thấp' }
];

const getBorderColor = (impact) => {
  switch (impact?.toLowerCase()) {
    case 'bullish': return 'border-l-4 border-l-emerald-500';
    case 'bearish': return 'border-l-4 border-l-rose-500';
    default: return 'border-l-4 border-l-slate-400';
  }
};

const getSeverityBadge = (severity) => {
  const label = severity === 'High' ? 'Cao' : severity === 'Medium' ? 'Trung bình' : 'Thấp';
  const color = severity === 'High' ? 'bg-rose-500/10 text-rose-500 border border-rose-500/20' : severity === 'Medium' ? 'bg-amber-500/10 text-amber-500 border border-amber-500/20' : 'bg-slate-500/10 text-slate-500 border border-slate-500/20';
  return <span className={`text-xs font-bold px-2 py-0.5 rounded-full ${color}`}>{label}</span>;
};

const getImpactBadge = (impact) => {
  const label = impact === 'Bullish' ? 'Bullish' : impact === 'Bearish' ? 'Bearish' : 'Neutral';
  const color = impact === 'Bullish' ? 'bg-emerald-500/10 text-emerald-500 border border-emerald-500/20' : impact === 'Bearish' ? 'bg-rose-500/10 text-rose-500 border border-rose-500/20' : 'bg-slate-500/10 text-slate-500 border border-slate-500/20';
  return <span className={`text-xs font-bold px-2 py-0.5 rounded-full ${color}`}>{label}</span>;
};

const inlinePattern = /\*\*(.+?)\*\*/g;
const escapeHtml = (value) =>
  String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');

const renderInlineParts = (value) => {
  const escaped = escapeHtml(value);
  const parts = escaped.split(inlinePattern);
  return parts.map((part, index) =>
    index % 2 === 1 ? <strong key={index} className="text-slate-900">{part}</strong> : part,
  );
};

const renderMarkdownLike = (text) => {
  const raw = String(text || '').trim();
  if (!raw) return null;

  const blocks = raw.split(/\n{2,}/);
  const nodes = [];
  let listItems = [];

  const flushList = () => {
    if (listItems.length) {
      nodes.push(
        <ol key={nodes.length} className="list-decimal list-inside space-y-2 text-slate-700">
          {listItems.map((item, idx) => (
            <li key={idx} className="leading-relaxed">
              {renderInlineParts(item)}
            </li>
          ))}
        </ol>,
      );
      listItems = [];
    }
  };

  blocks.forEach((block) => {
    const trimmed = block.trim();
    if (!trimmed) return;

    const headerMatch = trimmed.match(/^###\s+(.+)$/);
    if (headerMatch) {
      flushList();
      nodes.push(
        <h5 key={nodes.length} className="text-xs font-black text-slate-900 uppercase tracking-wider mt-5 mb-1">
          {renderInlineParts(headerMatch[1])}
        </h5>,
      );
      return;
    }

    const numberedMatch = trimmed.match(/^(\d+)\.\s+(.+)$/s);
    if (numberedMatch) {
      listItems.push(numberedMatch[2].trim());
      return;
    }

    flushList();
    nodes.push(
      <p key={nodes.length} className="leading-relaxed text-slate-700">
        {renderInlineParts(trimmed)}
      </p>,
    );
  });

  flushList();
  return nodes;
};

// Component Chatbot Mini kết nối LLM cho từng lô hàng DDP
function DdpChatbotMini({ lot, rec, language }) {
  const [messages, setMessages] = React.useState([]);
  const [input, setInput] = React.useState("");
  const [loading, setLoading] = React.useState(false);
  const chatEndRef = React.useRef(null);

  React.useEffect(() => {
    const welcome = language === 'vi'
      ? `Xin chào! Tôi là Trợ lý Cố vấn DDP AI. Tôi đã phân tích kỹ thông tin lô hàng **${lot.lot_number}** xuất sang **${rec.destination_country}** với biên ròng dự kiến **${rec.margin} USD/tấn**.\n\nBạn có câu hỏi nào về các biến phí cước tàu, hàng rào thuế quan hoặc cơ sở đề xuất của khuyến nghị này không?`
      : `Hello! I am your DDP AI Consultant. I have analyzed the shipment **${lot.lot_number}** to **${rec.destination_country}** with an expected net margin of **${rec.margin} USD/ton**.\n\nDo you have any questions regarding ocean freight volatility, tariff barriers, or recommendation reliability?`;

    setMessages([{ role: 'assistant', content: welcome }]);
  }, [lot.lot_number, rec.destination_country, language]);

  React.useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  const handleSend = async (e) => {
    e.preventDefault();
    if (!input.trim() || loading) return;

    const userMsg = input.trim();
    setInput("");
    const newMessages = [...messages, { role: 'user', content: userMsg }];
    setMessages(newMessages);
    setLoading(true);

    try {
      const data = await chatService.sendDdpQuery(
        userMsg,
        newMessages.slice(1, -1).map(m => ({ role: m.role, content: m.content })),
        {
          lot_number: lot.lot_number,
          sku_code: lot.sku_code,
          origin_warehouse_code: lot.origin_warehouse_code,
          quantity_remaining_tons: lot.quantity_remaining_tons,
          fob_cost_usd_per_ton: lot.fob_cost_usd_per_ton
        },
        {
          destination_country: rec.destination_country,
          ddp: rec.ddp,
          financing_cost: rec.financing_cost,
          margin: rec.margin,
          recommendation: rec.recommendation,
          rationale: rec.rationale,
          margin_ci: rec.margin_ci,
          sensitivity: rec.sensitivity,
          tariff_pct: rec.tariff_pct,
          tariff_cost_usd_per_ton: rec.tariff_cost_usd_per_ton,
          ai_forecast_direction: rec.ai_forecast_direction,
          ai_forecast_trend: rec.ai_forecast_trend,
          target_price: rec.target_price,
          target_price_source: rec.target_price_source
        }
      );

      setMessages(prev => [...prev, { role: 'assistant', content: data.reply }]);
    } catch (error) {
      console.error("DDP Chat error:", error);
      const errMsg = language === 'vi'
        ? "Đã xảy ra lỗi kết nối với trợ lý AI. Vui lòng kiểm tra lại kết nối mạng hoặc thử lại sau."
        : "Failed to connect with AI Assistant. Please check network connection or try again later.";
      setMessages(prev => [...prev, { role: 'assistant', content: errMsg }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="p-5 rounded-2xl bg-white border border-slate-200 flex flex-col h-[280px] space-y-3 mt-4">
      <div className="flex items-center gap-1.5 text-xs text-indigo-600 font-black uppercase tracking-wider pb-1 border-b border-slate-200/30">
        <BrainCircuit className="h-4 w-4 animate-pulse" />
        <span>{language === 'vi' ? 'Hỏi thêm Trợ lý AI Consultant' : 'Discuss with AI Consultant'}</span>
      </div>

      {/* Chat Messages Log */}
      <div className="flex-1 overflow-y-auto pr-1 space-y-2.5 text-xs scrollbar-thin scrollbar-thumb-slate-200">
        {messages.map((msg, i) => (
          <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div className={`max-w-[85%] rounded-2xl px-3 py-2 leading-relaxed whitespace-pre-wrap ${
              msg.role === 'user'
                ? 'bg-slate-900 text-white rounded-br-none font-medium'
                : 'bg-slate-100 text-slate-800 rounded-bl-none'
            }`}>
              {msg.content.split('**').map((part, index) =>
                index % 2 === 1 ? <strong key={index} className="font-extrabold text-indigo-600">{part}</strong> : part
              )}
            </div>
          </div>
        ))}
        {loading && (
          <div className="flex justify-start">
            <div className="bg-slate-100 text-slate-400 rounded-2xl rounded-bl-none px-3 py-2 flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
              <span className="h-1.5 w-1.5 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
              <span className="h-1.5 w-1.5 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
            </div>
          </div>
        )}
        <div ref={chatEndRef} />
      </div>

      {/* Chat Input Form */}
      <form onSubmit={handleSend} className="flex gap-2 border-t border-slate-200/30 pt-2.5">
        <input
          type="text"
          value={input}
          onChange={e => setInput(e.target.value)}
          placeholder={language === 'vi' ? 'Hỏi thêm về thuế, cước biển của lô hàng...' : 'Ask about freight, tariff for this lot...'}
          className="flex-1 bg-white border border-slate-200 rounded-xl px-3 py-1.5 text-xs text-slate-900 focus:outline-none focus:border-indigo-500 transition-colors"
          disabled={loading}
        />
        <button
          type="submit"
          disabled={!input.trim() || loading}
          className="bg-slate-900 text-white p-1.5 rounded-xl hover:scale-105 transition-all disabled:opacity-40 disabled:scale-100"
        >
          <ArrowRight className="h-4 w-4" />
        </button>
      </form>
    </div>
  );
}

function TabFallback() {
  return (
    <div className="animate-fade-in">
      <PageLoadingSkeleton />
    </div>
  );
}

export default function Intelligence({ language = 'vi', activeTab = 'ddp', onTabChange }) {
  const [loading, setLoading] = useState(false);
  const [expandedLot, setExpandedLot] = useState(null);
  const [initLoading, setInitLoading] = useState(false);
  const [initMessage, setInitMessage] = useState(null);

  // Format Helpers
  const formatNumber = (num) => {
    if (num === null || num === undefined) return '0';
    const parsed = typeof num === 'number' ? num : parseFloat(num);
    if (isNaN(parsed)) return '0';
    return parsed.toLocaleString(undefined, { maximumFractionDigits: 2 });
  };

  // Initialize intelligence data
  const handleInitialize = async () => {
    setInitLoading(true);
    setInitMessage(null);
    try {
      const response = await fetch('http://localhost:8000/api/intelligence/initialize', {
        method: 'POST',
      });
      const data = await response.json();
      setInitMessage({
        type: 'success',
        text: language === 'vi' 
          ? `Đã khởi tạo ${data.sources_initialized} nguồn và ${data.hotspots_initialized} điểm nóng`
          : `Initialized ${data.sources_initialized} sources and ${data.hotspots_initialized} hotspots`
      });
      setTimeout(() => setInitMessage(null), 5000);
    } catch (error) {
      setInitMessage({
        type: 'error',
        text: language === 'vi' ? 'Lỗi khởi tạo' : 'Initialization error'
      });
    } finally {
      setInitLoading(false);
    }
  };

  // Fetch news
  const handleFetchNews = async () => {
    setInitLoading(true);
    setInitMessage(null);
    try {
      const response = await fetch('http://localhost:8000/api/intelligence/news/ingest', {
        method: 'POST',
      });
      const data = await response.json();
      setInitMessage({
        type: 'success',
        text: language === 'vi'
          ? `Đã fetch ${data.saved} tin tức mới`
          : `Fetched ${data.saved} news items`
      });
      setTimeout(() => setInitMessage(null), 5000);
    } catch (error) {
      setInitMessage({
        type: 'error',
        text: language === 'vi' ? 'Lỗi fetch tin tức' : 'News fetch error'
      });
    } finally {
      setInitLoading(false);
    }
  };

  const TabButton = ({ id, icon: Icon, labelVi, labelEn }) => (
    <button
      onClick={() => onTabChange?.(id)}
      className={`flex-1 min-w-[150px] py-3 px-4 rounded-xl text-xs font-bold uppercase tracking-wider flex items-center justify-center gap-2 transition-all duration-300 ${
        activeTab === id
          ? 'bg-indigo-600 text-white shadow-md'
          : 'text-slate-500 hover:text-indigo-600 hover:bg-indigo-50'
      }`}
    >
      <Icon className="h-4 w-4" />
      {language === 'vi' ? labelVi : labelEn}
    </button>
  );

  const ActiveTabComponent = TAB_COMPONENTS[activeTab];

  return (
    <div className="relative min-h-dvh space-y-6 pb-12">
      <div className="noise-overlay" aria-hidden="true" />

      {/* Header */}
      <div className="relative overflow-hidden rounded-3xl bg-white p-8 text-slate-900 shadow-lg border border-slate-200">
        <div className="relative flex flex-col lg:flex-row justify-between items-start lg:items-center gap-6">
          <div className="space-y-2 max-w-3xl">
            <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-indigo-500/10 text-indigo-700 border border-indigo-500/20 text-xs font-bold uppercase tracking-wider">
              <Activity className="h-3.5 w-3.5" />
              Live System Polling Active
            </div>
            <h1 className="text-3xl lg:text-4xl font-extrabold font-display tracking-tight text-slate-900 my-0 leading-tight">
              {language === 'vi' ? 'Trung Tâm Dự Báo Thị Trường' : 'Market Forecast Command Center'}
            </h1>
            <p className="text-slate-500 text-sm leading-relaxed max-w-2xl">
              {language === 'vi'
                ? 'Tổng hợp khuyến nghị DDP, chỉ số thị trường hot, kiến nghị tồn kho, cước biển và sự kiện thị trường theo dữ liệu realtime.'
                : 'Unified view of DDP recommendations, hot market index, inventory guidance, freight rates, and market events from realtime data feeds.'}
            </p>
          </div>

          <div className="flex items-center gap-2 bg-white/80 backdrop-blur-md px-4 py-2.5 rounded-2xl border border-slate-200">
            <div className="h-2 w-2 rounded-full bg-indigo-500 animate-ping"></div>
            <span className="text-xs font-bold text-slate-600 uppercase tracking-widest">
              {language === 'vi' ? 'Chu kỳ cập nhật: 5 phút' : 'Update cycle: 5 min'}
            </span>
          </div>
        </div>

        {/* Action Buttons */}
        <div className="flex flex-wrap items-center gap-2 mt-4">
          <button
            onClick={handleInitialize}
            disabled={initLoading}
            className="px-4 py-2 bg-indigo-600 text-white text-xs font-bold rounded-xl hover:bg-indigo-700 transition-colors disabled:opacity-50 flex items-center gap-2"
          >
            {initLoading ? (
              <div className="h-4 w-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
            ) : (
              <Database className="h-4 w-4" />
            )}
            {language === 'vi' ? 'Khởi Tạo' : 'Initialize'}
          </button>
          <button
            onClick={handleFetchNews}
            disabled={initLoading}
            className="px-4 py-2 bg-green-600 text-white text-xs font-bold rounded-xl hover:bg-green-700 transition-colors disabled:opacity-50 flex items-center gap-2"
          >
            {initLoading ? (
              <div className="h-4 w-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
            ) : (
              <RefreshCw className="h-4 w-4" />
            )}
            {language === 'vi' ? 'Fetch Tin Tức' : 'Fetch News'}
          </button>
          
          {/* Status Message */}
          {initMessage && (
            <div className={`px-4 py-2 rounded-xl text-xs font-medium ${
              initMessage.type === 'success' 
                ? 'bg-green-100 text-green-700 border border-green-200' 
                : 'bg-red-100 text-red-700 border border-red-200'
            }`}>
              {initMessage.text}
            </div>
          )}
        </div>
      </div>

      {/* Tabs */}
      <div className="bg-white p-1.5 rounded-2xl border border-slate-200 flex flex-wrap gap-1.5 shadow-sm">
        <TabButton id="ddp" icon={DollarSign} labelVi="DDP" labelEn="DDP" />
        <TabButton id="arbitrage" icon={TrendingUp} labelVi="Arbitrage" labelEn="Arbitrage" />
        <TabButton id="hot-market" icon={BarChart3} labelVi="Thị Trường Hot" labelEn="Hot Market" />
        <TabButton id="inventory" icon={Box} labelVi="Tồn Kho" labelEn="Inventory" />
        <TabButton id="news" icon={FileText} labelVi="Tin Tức & Báo Cáo" labelEn="News & Reports" />
        <TabButton id="chat" icon={Bot} labelVi="Trợ Lý AI" labelEn="AI Chat" />
        {/* Intelligence Platform v2.0 */}
        <TabButton id="signals" icon={Activity} labelVi="Tín Hiệu" labelEn="Signals" />
        <TabButton id="hotspots" icon={MapPin} labelVi="Điểm Nóng" labelEn="Hotspots" />
        <TabButton id="brief" icon={FileText} labelVi="Bản Tin" labelEn="Brief" />
      </div>

      <Suspense fallback={<TabFallback />}>
        {ActiveTabComponent ? <ActiveTabComponent language={language} onSelectLot={setExpandedLot} /> : null}
      </Suspense>

      {/* AI Decision Support Modal */}
      {expandedLot && (() => {
        const { lot, rec } = expandedLot;

        return (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-md animate-fade-in">
            <div className="bg-white rounded-3xl border border-slate-200 shadow-2xl w-full max-w-4xl overflow-hidden flex flex-col max-h-[90vh] relative z-50 animate-scale-up">
              <div className="p-6 text-white border-b border-slate-200 relative bg-slate-900">
                <div className="flex justify-between items-start">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-mono font-black bg-indigo-500/20 text-indigo-100 px-2.5 py-0.5 rounded border border-indigo-500/20">
                        {lot.lot_number}
                      </span>
                      <span className="text-xs font-mono font-black bg-slate-800 text-slate-200 px-2.5 py-0.5 rounded border border-slate-700">
                        {lot.sku_code}
                      </span>
                    </div>
                    <h2 className="text-xl font-extrabold font-display my-1 text-white">
                      {language === 'vi' ? 'Hệ Thống Trực Quan AI Decision Support' : 'AI Decision Support Dashboard'}
                    </h2>
                    <p className="text-xs text-slate-300 my-0">
                      {language === 'vi'
                        ? `Xuất khẩu sang: ${rec.destination_country} | Kho nguồn: ${lot.origin_warehouse_code} | Số lượng: ${lot.quantity_remaining_tons} tấn`
                        : `Export to: ${rec.destination_country} | Origin Wh: ${lot.origin_warehouse_code} | Qty: ${lot.quantity_remaining_tons} Tons`}
                    </p>
                  </div>
                  <button
                    onClick={() => setExpandedLot(null)}
                    className="p-2 text-slate-300 hover:text-white rounded-xl hover:bg-slate-800/50 transition-colors"
                  >
                    <X className="h-5 w-5" />
                  </button>
                </div>
              </div>

              <div className="p-6 overflow-y-auto space-y-6 flex-1 bg-[#fdfdfd] text-slate-800">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <div className="p-5 rounded-2xl bg-white border border-slate-200 space-y-4">
                    <h3 className="text-sm font-extrabold text-indigo-600 border-b border-slate-200 pb-2 m-0 flex items-center gap-1.5">
                      <Calculator className="h-4.5 w-4.5" />
                      {language === 'vi' ? 'Phân Rã Chi Phí Landed Cost (DDP)' : 'Landed Cost (DDP) Breakdown'}
                    </h3>

                    <div className="space-y-2.5 text-xs">
                      <div className="flex justify-between items-center py-1 border-b border-slate-200/30">
                        <span className="text-slate-500 font-semibold">{language === 'vi' ? 'Giá vốn FOB gốc (SAP):' : 'Original FOB Cost (SAP):'}</span>
                        <span className="font-extrabold text-slate-800">${formatNumber(rec.fob_cost_usd_per_ton)}</span>
                      </div>
                      <div className="flex justify-between items-center py-1 border-b border-slate-200/30">
                        <span className="text-slate-500 font-semibold">{language === 'vi' ? 'Cước vận chuyển biển (F):' : 'Ocean Freight (F):'}</span>
                        <span className="font-bold text-slate-700">
                          +${formatNumber(rec.ddp - rec.fob_cost_usd_per_ton - 2 - 5 - (rec.tariff_cost_usd_per_ton || 0.0))}
                          <span className="text-[10px] text-slate-400 font-normal ml-1">[BDRY ETF Proxy]</span>
                        </span>
                      </div>
                      <div className="flex justify-between items-center py-1 border-b border-slate-200/30">
                        <span className="text-slate-500 font-semibold">{language === 'vi' ? 'Bảo hiểm hàng hải (I):' : 'Marine Insurance (I):'}</span>
                        <span className="font-medium text-slate-600">+$2.00 <span className="text-[10px] text-slate-400 font-normal ml-1">[Fixed]</span></span>
                      </div>
                      <div className="flex justify-between items-center py-1 border-b border-slate-200/30">
                        <span className="text-slate-500 font-semibold">{language === 'vi' ? 'Chi phí nội địa đầu nguồn (Dn):' : 'Domestic Inland Cost (Dn):'}</span>
                        <span className="font-medium text-slate-600">+$5.00 <span className="text-[10px] text-slate-400 font-normal ml-1">[Fixed]</span></span>
                      </div>
                      <div className="flex justify-between items-center py-1 border-b border-slate-200/30">
                        <span className="text-slate-500 font-semibold">{language === 'vi' ? 'Thuế nhập khẩu (T):' : 'Import Tariff (T):'}</span>
                        <span className="font-medium text-slate-600">
                          +${formatNumber(rec.tariff_cost_usd_per_ton)}
                          <span className="text-[10px] text-slate-400 font-normal ml-1">({formatNumber(rec.tariff_pct * 100)}%)</span>
                        </span>
                      </div>
                      <div className="flex justify-between items-center py-1 border-b border-slate-200/30">
                        <span className="text-slate-500 font-semibold">{language === 'vi' ? 'Chi phí tài chính (Fin):' : 'Financing Cost (Fin):'}</span>
                        <span className="font-medium text-slate-600">+${formatNumber(rec.financing_cost)}</span>
                      </div>
                      <div className="flex justify-between items-center py-2 bg-indigo-500/5 rounded-xl px-3">
                        <span className="text-indigo-700 font-extrabold uppercase">{language === 'vi' ? 'TỔNG LANDED COST (DDP)' : 'TOTAL LANDED COST (DDP)'}</span>
                        <span className="font-black text-indigo-700 text-lg">${formatNumber(rec.ddp)}</span>
                      </div>
                    </div>
                  </div>

                  <div className="p-5 rounded-2xl bg-white border border-slate-200 space-y-4">
                    <h3 className="text-sm font-extrabold text-indigo-600 border-b border-slate-200 pb-2 m-0 flex items-center gap-1.5">
                      <TrendingUp className="h-4.5 w-4.5" />
                      {language === 'vi' ? 'Phân Tích Biên & Khuyến Nghị' : 'Margin Analysis & Recommendation'}
                    </h3>

                    <div className="space-y-3">
                      <div className="flex justify-between items-center">
                        <span className="text-slate-500 font-semibold">{language === 'vi' ? 'Giá đích khuyến nghị:' : 'Recommended Target Price:'}</span>
                        <span className="font-black text-slate-900 text-base">${formatNumber(rec.target_price)}</span>
                      </div>
                      <div className="flex justify-between items-center">
                        <span className="text-slate-500 font-semibold">{language === 'vi' ? 'Nguồn giá đích:' : 'Target Price Source:'}</span>
                        <span className="text-xs font-bold bg-indigo-500/10 text-indigo-700 border border-indigo-500/20 px-2 py-0.5 rounded">
                          {rec.target_price_source === 'customer_bid' ? 'Bids' : rec.target_price_source === 'sales_order' ? 'Orders' : 'DCE'}
                        </span>
                      </div>
                      <div className="flex justify-between items-center">
                        <span className="text-slate-500 font-semibold">{language === 'vi' ? 'Biên lợi nhuận dự kiến:' : 'Expected Net Margin:'}</span>
                        <span className={`font-black text-xl ${rec.margin >= 0 ? 'text-emerald-600' : 'text-rose-600'}`}>
                          {rec.margin >= 0 ? '+' : ''}{formatNumber(rec.margin)} USD/T
                        </span>
                      </div>
                      <div className="flex justify-between items-center">
                        <span className="text-slate-500 font-semibold">{language === 'vi' ? 'Khuyến nghị:' : 'Recommendation:'}</span>
                        <span className={`text-xs font-black px-3 py-1 rounded border shadow-sm ${
                          rec.recommendation === 'LONG'
                            ? 'bg-emerald-500/10 text-emerald-600 border-emerald-500/20'
                            : rec.recommendation === 'SELL'
                            ? 'bg-emerald-600/10 text-emerald-700 border-emerald-600/20'
                            : rec.recommendation === 'HOLD'
                            ? 'bg-amber-500/10 text-amber-600 border-amber-500/20'
                            : 'bg-rose-500/10 text-rose-600 border-rose-500/20'
                        }`}>
                          {rec.recommendation}
                        </span>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="p-5 rounded-2xl bg-white border border-slate-200">
                  <h4 className="text-sm font-extrabold text-slate-900 uppercase tracking-wider my-0 flex items-center gap-2 border-b border-slate-100 pb-2">
                    <Sparkles className="h-4 w-4 text-indigo-600" />
                    {language === 'vi' ? 'AI Reasoning' : 'AI Reasoning'}
                  </h4>
                  <div className="mt-4 space-y-3 text-xs text-slate-700 leading-relaxed">
                    {renderMarkdownLike(rec.rationale)}
                  </div>
                </div>

                <DdpChatbotMini lot={lot} rec={rec} language={language} />
              </div>
            </div>
          </div>
        );
      })()}
    </div>
  );
}
