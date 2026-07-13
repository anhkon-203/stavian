import React, { useState, useEffect, useRef } from 'react';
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
  ChevronDown,
  TrendingUp,
  TrendingDown,
  Minus,
  RefreshCw,
  DollarSign,
  BarChart3,
  Box,
  Ship,
  Sliders,
  Play,
  Layers,
  Activity,
  Globe,
  Sparkles,
  Calculator,
  ArrowRight,
  X,
  BrainCircuit
} from 'lucide-react';
import { documentService, marketIntelligenceService } from '../services/api';

const commodityOptions = [
  { value: 'All', label: 'Tất cả mặt hàng' },
  { value: 'PP', label: 'PP' },
  { value: 'PE', label: 'PE' },
  { value: 'PVC', label: 'PVC' }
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
      const response = await fetch('/api/chat/ddp', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          message: userMsg,
          history: newMessages.slice(1, -1).map(m => ({ role: m.role, content: m.content })),
          lot: {
            lot_number: lot.lot_number,
            sku_code: lot.sku_code,
            origin_warehouse_code: lot.origin_warehouse_code,
            quantity_remaining_tons: lot.quantity_remaining_tons,
            fob_cost_usd_per_ton: lot.fob_cost_usd_per_ton
          },
          rec: {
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
        })
      });

      if (!response.ok) {
        throw new Error("DDP Chat API error");
      }

      const data = await response.json();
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
    <div className="p-5 rounded-2xl bg-neutral-50/40 dark:bg-neutral-900/20 border border-neutral-200/70 dark:border-neutral-800/50 flex flex-col h-[280px] space-y-3 mt-4">
      <div className="flex items-center gap-1.5 text-xs text-[#ff6b00] font-black uppercase tracking-wider pb-1 border-b border-neutral-200/30">
        <BrainCircuit className="h-4 w-4 animate-pulse" />
        <span>{language === 'vi' ? 'Hỏi thêm Trợ lý AI Consultant' : 'Discuss with AI Consultant'}</span>
      </div>

      {/* Chat Messages Log */}
      <div className="flex-1 overflow-y-auto pr-1 space-y-2.5 text-xs scrollbar-thin scrollbar-thumb-neutral-200">
        {messages.map((msg, i) => (
          <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div className={`max-w-[85%] rounded-2xl px-3 py-2 leading-relaxed whitespace-pre-wrap ${
              msg.role === 'user'
                ? 'bg-neutral-900 text-white dark:bg-neutral-100 dark:text-neutral-900 rounded-br-none font-medium'
                : 'bg-neutral-100/80 text-neutral-800 dark:bg-neutral-800/50 dark:text-neutral-200 rounded-bl-none'
            }`}>
              {msg.content.split('**').map((part, index) => 
                index % 2 === 1 ? <strong key={index} className="font-extrabold text-[#ff6b00]">{part}</strong> : part
              )}
            </div>
          </div>
        ))}
        {loading && (
          <div className="flex justify-start">
            <div className="bg-neutral-100/80 text-neutral-400 dark:bg-neutral-800/50 rounded-2xl rounded-bl-none px-3 py-2 flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 bg-neutral-400 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
              <span className="h-1.5 w-1.5 bg-neutral-400 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
              <span className="h-1.5 w-1.5 bg-neutral-400 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
            </div>
          </div>
        )}
        <div ref={chatEndRef} />
      </div>

      {/* Chat Input Form */}
      <form onSubmit={handleSend} className="flex gap-2 border-t border-neutral-200/30 pt-2.5">
        <input
          type="text"
          value={input}
          onChange={e => setInput(e.target.value)}
          placeholder={language === 'vi' ? 'Hỏi thêm về thuế, cước biển của lô hàng...' : 'Ask about freight, tariff for this lot...'}
          className="flex-1 bg-white dark:bg-neutral-900/50 border border-neutral-200 dark:border-neutral-800 rounded-xl px-3 py-1.5 text-xs text-neutral-850 dark:text-neutral-200 focus:outline-none focus:border-[#ff6b00] transition-colors"
          disabled={loading}
        />
        <button
          type="submit"
          disabled={!input.trim() || loading}
          className="bg-neutral-900 text-white dark:bg-[#f5f4f2] dark:text-neutral-950 p-1.5 rounded-xl hover:scale-105 transition-all disabled:opacity-40 disabled:scale-100"
        >
          <ArrowRight className="h-4 w-4" />
        </button>
      </form>
    </div>
  );
}


export default function Intelligence({ language = 'vi' }) {
  const [activeTab, setActiveTab] = useState('ddp'); // Mặc định chuyển sang tab 'ddp' để user thấy ngay khuyến nghị
  const [loading, setLoading] = useState(false);
  const [expandedLot, setExpandedLot] = useState(null); // Quản lý lô hàng đang xem chi tiết công thức DDP

  // --- 1. Tab Tin tức & Báo cáo ---
  const [events, setEvents] = useState([]);
  const [searchTerm, setSearchTerm] = useState('');
  const [filterCommodity, setFilterCommodity] = useState('All');
  const [filterImpact, setFilterImpact] = useState('All');
  const [filterSeverity, setFilterSeverity] = useState('All');
  const [showFilters, setShowFilters] = useState(false);

  // File upload state
  const [dragActive, setDragActive] = useState(false);
  const [uploadState, setUploadState] = useState('idle');
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadedFileName, setUploadedFileName] = useState('');
  const fileInputRef = useRef(null);

  // --- 2. Tab Khuyến nghị DDP ---
  const [ddpRecs, setDdpRecs] = useState([]);
  const [filterDdpWh, setFilterDdpWh] = useState('');
  const [filterDdpSku, setFilterDdpSku] = useState('');

  // --- 3. Tab Thị trường Hot ---
  const [hotCommodity, setHotCommodity] = useState('pp');
  const [hotRanking, setHotRanking] = useState([]);
  const [hotMomentum, setHotMomentum] = useState(null);
  const [selectedDdpDetail, setSelectedDdpDetail] = useState(null);
  const [weights, setWeights] = useState({
    w_margin: 0.30,
    w_volatility: 0.15,
    w_demand: 0.20,
    w_producer_cost: 0.15,
    w_spread: 0.20
  });

  // --- 4. Tab Kiến nghị Tồn kho ---
  const [inventoryRecs, setInventoryRecs] = useState([]);
  const [safetyThreshold, setSafetyThreshold] = useState(200.0);

  // --- 5. Tab Cước biển ---
  const [freightRates, setFreightRates] = useState([]);

  // --- KPI Stats (Computed dynamically from data) ---
  const [kpis, setKpis] = useState({
    bestMargin: 0,
    bestCountry: '-',
    hotMarketTop: '-',
    hotMarketScore: 0,
    alertCount: 0,
    avgFreight: 0
  });

  const [marketSnapshot, setMarketSnapshot] = useState(null);

  const t = {
    vi: {
      title: "Market Intelligence Command Center",
      subtitle: "Hệ thống chỉ huy và phân tích tình báo thị trường: tối ưu hóa landed cost DDP, xếp hạng điểm đến xuất khẩu và giám sát tồn kho thông minh.",
      tab_news: "Dòng Sự Kiện & Báo Cáo",
      tab_ddp: "Ma Trận Khuyến Nghị DDP",
      tab_hot: "Xếp Hạng Thị Trường Nóng",
      tab_inventory: "Kiểm Soát Tồn Kho & Cảnh Báo",
      tab_freight: "Bảng Giá Cước Logistics",
      tab_methodology: "Nguồn Dữ Liệu & Phương Pháp",
      ingest_title: "Nạp Tài Liệu Phân Tích",
      drag_drop: "Kéo thả file báo cáo PDF vào đây, hoặc",
      browse: "chọn tệp",
      pdf_limit: "Định dạng hỗ trợ: PDF (tối đa 25MB)",
      processing: "Đang phân tích báo cáo bằng AI",
      ai_status: "AI đang tự động trích xuất các mặt hàng, sự kiện cung cầu và điểm số cảm xúc...",
      success: "Nạp tài liệu thành công!",
      success_desc: "Tệp báo cáo đã được phân tích. Các sự kiện định tính mới đã được thêm vào timeline.",
      error_title: "Xử lý thất bại",
      error_desc: "Đã xảy ra sự cố khi xử lý báo cáo này. Vui lòng kiểm tra lại cấu hình API.",
      search_placeholder: "Tìm kiếm sự kiện, khu vực, mặt hàng...",
      all_commodities: "Tất cả mặt hàng",
      all_impacts: "Tất cả tác động",
      all_severities: "Tất cả mức độ",
      col_date: "Ngày",
      col_commodity: "Mặt hàng",
      col_region: "Khu vực",
      col_type: "Loại sự kiện",
      col_impact: "Tác động",
      col_severity: "Mức độ",
      col_summary: "Tóm tắt",
      empty_state: "Không tìm thấy dữ liệu phù hợp bộ lọc.",
      empty_state_sub: "Vui lòng thử xóa bộ lọc hoặc từ khóa tìm kiếm.",
      severity_high: "Mức độ Cao",
      severity_medium: "Mức độ Trung bình",
      severity_low: "Mức độ Thấp",
      impact_bullish: "Tăng giá (Bullish)",
      impact_bearish: "Giảm giá (Bearish)",
      impact_neutral: "Trung lập"
    },
    en: {
      title: "Market Intelligence Command Center",
      subtitle: "Enterprise market intelligence hub: optimize landed cost DDP, rank hot export destinations, and monitor smart inventory alerts.",
      tab_news: "Events Feed & Reports",
      tab_ddp: "DDP Recommendation Matrix",
      tab_hot: "Hot Market Index",
      tab_inventory: "Inventory Alerts & Control",
      tab_freight: "Logistics Freight Board",
      tab_methodology: "Data Sources & Methodology",
      ingest_title: "Ingest Analytics Report",
      drag_drop: "Drag and drop your PDF market report here, or",
      browse: "browse",
      pdf_limit: "Supported formats: PDF (max 25MB)",
      processing: "Processing with AI",
      ai_status: "AI is extracting commodities, events, and sentiment scores...",
      success: "Extracted Successfully!",
      success_desc: "The report was parsed. We found new events and added them to your timeline.",
      error_title: "Upload Failed",
      error_desc: "There was a problem processing this report. Please check the API config.",
      search_placeholder: "Search events, region, commodity...",
      all_commodities: "All Commodities",
      all_impacts: "All Impacts",
      all_severities: "All Severities",
      col_date: "Date",
      col_commodity: "Commodity",
      col_region: "Region",
      col_type: "Event Type",
      col_impact: "Impact",
      col_severity: "Severity",
      col_summary: "Summary",
      empty_state: "No data match your criteria",
      empty_state_sub: "Try clearing filters or search parameters",
      severity_high: "High Severity",
      severity_medium: "Medium Severity",
      severity_low: "Low Severity",
      impact_bullish: "Bullish",
      impact_bearish: "Bearish",
      impact_neutral: "Neutral"
    }
  };

  // --- Load Data Effects ---
  useEffect(() => {
    const fetchNews = async () => {
      try {
        const data = await documentService.getEvents();
        setEvents(data.sort((a, b) => new Date(b.date) - new Date(a.date)));
      } catch (err) {
        console.error(err);
      }
    };
    fetchNews();
  }, []);

  useEffect(() => {
    const fetchDdp = async () => {
      setLoading(true);
      try {
        const data = await marketIntelligenceService.getDdpRecommendations(filterDdpWh, filterDdpSku);
        setDdpRecs(data);
        
        // Tính toán KPI động từ DDP Recommendations
        if (data.length > 0) {
          let maxMargin = -9999;
          let bestCountry = '';
          data.forEach(lot => {
            lot.recommendations.forEach(rec => {
              if (rec.margin > maxMargin) {
                maxMargin = rec.margin;
                bestCountry = `${rec.destination_country} (${lot.sku_code})`;
              }
            });
          });
          setKpis(prev => ({
            ...prev,
            bestMargin: maxMargin,
            bestCountry: bestCountry
          }));
        }
      } catch (err) {
        console.error(err);
      }
      setLoading(false);
    };
    fetchDdp();
  }, [filterDdpWh, filterDdpSku]);

  useEffect(() => {
    const fetchHot = async () => {
      try {
        const data = await marketIntelligenceService.getHotMarketRanking(hotCommodity, weights);
        const ranking = data.ranking || [];
        setHotRanking(ranking);
        setHotMomentum(data.market_momentum || null);
        if (ranking.length > 0) {
          setKpis(prev => ({
            ...prev,
            hotMarketTop: ranking[0].destination_country,
            hotMarketScore: ranking[0].composite_score
          }));
        }
      } catch (err) {
        console.error(err);
      }
    };
    fetchHot();
  }, [hotCommodity, weights]);

  useEffect(() => {
    const fetchInv = async () => {
      try {
        const data = await marketIntelligenceService.getInventoryRecommendations('', '', safetyThreshold);
        setInventoryRecs(data);
        const alertCount = data.filter(item => item.status === 'SELL' || item.status === 'REPLENISH').length;
        setKpis(prev => ({
          ...prev,
          alertCount: alertCount
        }));
      } catch (err) {
        console.error(err);
      }
    };
    fetchInv();
  }, [safetyThreshold]);

  useEffect(() => {
    const fetchFreight = async () => {
      try {
        const data = await marketIntelligenceService.getFreightRates();
        setFreightRates(data);
        if (data.length > 0) {
          const sum = data.reduce((acc, curr) => acc + curr.computed_rate_usd_per_feu, 0);
          setKpis(prev => ({
            ...prev,
            avgFreight: Math.round(sum / data.length)
          }));
        }
      } catch (err) {
        console.error(err);
      }
    };
    fetchFreight();
  }, []);

  useEffect(() => {
    const fetchSnapshot = async () => {
      try {
        const data = await marketIntelligenceService.getMarketSnapshot();
        setMarketSnapshot(data);
      } catch (err) {
        console.error("Error fetching market snapshot:", err);
      }
    };
    fetchSnapshot();
  }, []);


  // Format Helpers
  const formatNumber = (num) => {
    return num ? num.toLocaleString(undefined, { maximumFractionDigits: 2 }) : '0';
  };

  // Drag and drop handlers
  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const handleDrop = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);

    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      const file = e.dataTransfer.files[0];
      if (file.type === "application/pdf") {
        await uploadFile(file);
      } else {
        alert(language === 'vi' ? "Vui lòng chỉ tải lên tệp PDF." : "Please upload a PDF file only.");
      }
    }
  };

  const handleFileInput = async (e) => {
    if (e.target.files && e.target.files[0]) {
      await uploadFile(e.target.files[0]);
    }
  };

  const uploadFile = async (file) => {
    setUploadedFileName(file.name);
    setUploadState('uploading');
    setUploadProgress(10);

    const interval = setInterval(() => {
      setUploadProgress(prev => {
        if (prev >= 90) {
          clearInterval(interval);
          return 90;
        }
        return prev + 15;
      });
    }, 300);

    try {
      const res = await documentService.uploadPdf(file);
      clearInterval(interval);
      setUploadProgress(100);
      setUploadState('success');

      if (res.event) {
        setEvents(prev => [res.event, ...prev]);
      }

      setTimeout(() => {
        setUploadState('idle');
        setUploadProgress(0);
        setUploadedFileName('');
      }, 4000);

    } catch (err) {
      clearInterval(interval);
      setUploadState('error');
      setTimeout(() => setUploadState('idle'), 4000);
    }
  };

  const filteredEvents = events.filter(ev => {
    const evDate = new Date(ev.date);
    const today = new Date();
    const cutoffDate = new Date(today);
    cutoffDate.setDate(today.getDate() - 45);
    const matchesDate = evDate >= cutoffDate && evDate <= today;

    if (!matchesDate) return false;

    const matchesSearch =
      ev.summary.toLowerCase().includes(searchTerm.toLowerCase()) ||
      ev.commodity.toLowerCase().includes(searchTerm.toLowerCase()) ||
      ev.region.toLowerCase().includes(searchTerm.toLowerCase()) ||
      ev.eventType.toLowerCase().includes(searchTerm.toLowerCase());

    const matchesCommodity =
      filterCommodity === 'All' ||
      ev.commodity.toLowerCase().includes(filterCommodity.toLowerCase()) ||
      (filterCommodity === 'All Polymers' && ev.commodity.toLowerCase().includes('polymer'));

    const matchesImpact =
      filterImpact === 'All' ||
      ev.impact.toLowerCase() === filterImpact.toLowerCase();

    const matchesSeverity =
      filterSeverity === 'All' ||
      ev.severity.toLowerCase() === filterSeverity.toLowerCase();

    return matchesSearch && matchesCommodity && matchesImpact && matchesSeverity;
  });

  return (
    <div className="relative min-h-dvh space-y-6 pb-12">
      {/* Micro Noise Overlay (Taste Skill Signature) */}
      <div className="noise-overlay" aria-hidden="true" />

      {/* ──────────────────────────────────────────────────────────
          COMMAND CENTER HEADER
          ────────────────────────────────────────────────────────── */}
      <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-neutral-900 via-neutral-950 to-[#0c0c0c] p-8 text-white shadow-2xl border border-neutral-800 glow-amber">
        <div className="absolute right-0 top-0 -mr-20 -mt-20 h-80 w-80 rounded-full bg-[#ff6b00]/5 blur-3xl"></div>
        <div className="absolute left-1/3 bottom-0 -mb-20 h-60 w-60 rounded-full bg-amber-500/5 blur-3xl"></div>
        
        {/* Fine Grain Glow Lines */}
        <div className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-neutral-700/30 to-transparent"></div>

        <div className="relative flex flex-col lg:flex-row justify-between items-start lg:items-center gap-6">
          <div className="space-y-2 max-w-3xl">
            <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#ff6b00]/10 text-[#ff802b] border border-[#ff6b00]/20 text-xs font-bold uppercase tracking-wider animate-pulse">
              <Activity className="h-3.5 w-3.5" />
              Live System Polling Active
            </div>
            <h1 className="text-3xl lg:text-4xl font-extrabold font-display tracking-tight text-white my-0 leading-tight">
              {t[language].title}
            </h1>
            <p className="text-neutral-400 text-sm leading-relaxed max-w-2xl">
              {t[language].subtitle}
            </p>
          </div>

          <div className="flex items-center gap-2 bg-neutral-900/60 backdrop-blur-md px-4 py-2.5 rounded-2xl border border-neutral-800">
            <div className="h-2 w-2 rounded-full bg-[#ff6b00] animate-ping"></div>
            <span className="text-xs font-bold text-neutral-300 uppercase tracking-widest">
              {language === 'vi' ? 'Chu kỳ cập nhật: 1 phút' : 'Update cycle: 1 min'}
            </span>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
        {/* Card 1: Best DDP Export Route */}
        <div className="glass-effect rounded-2xl p-6 border border-neutral-200/70 dark:border-neutral-800/50 hover-scale relative overflow-hidden group glow-amber">
          <div className="absolute top-0 right-0 p-4 text-[#ff6b00]/10 group-hover:text-[#ff6b00]/15 transition-all duration-300">
            <DollarSign className="h-14 w-14 rotate-[-12deg]" />
          </div>
          <span className="text-xs font-black text-neutral-400 dark:text-neutral-500 uppercase tracking-widest block">
            {language === 'vi' ? 'Biên DDP Tối Ưu Nhất' : 'Optimal DDP Export Margin'}
          </span>
          <div className="mt-3 flex items-baseline gap-1 text-2xl font-serif font-black text-[#ff6b00]">
            +${formatNumber(kpis.bestMargin)}
            <span className="text-xs font-semibold text-neutral-400 font-sans">/ tấn</span>
          </div>
          <p className="text-xs text-neutral-500 dark:text-neutral-400 mt-2.5 truncate font-semibold">
            ➜ {kpis.bestCountry}
          </p>
        </div>

        {/* Card 2: Hot Market Top Index */}
        <div className="glass-effect rounded-2xl p-6 border border-neutral-200/70 dark:border-neutral-800/50 hover-scale relative overflow-hidden group">
          <div className="absolute top-0 right-0 p-4 text-neutral-500/10 group-hover:text-neutral-500/15 transition-all duration-300">
            <Globe className="h-14 w-14 rotate-[12deg]" />
          </div>
          <span className="text-xs font-black text-neutral-400 dark:text-neutral-500 uppercase tracking-widest block">
            {language === 'vi' ? 'Thị Trường Hot Nhất' : 'Top Hot Export Market'}
          </span>
          <div className="mt-3 flex items-baseline gap-1 text-2xl font-serif font-black text-neutral-850 dark:text-neutral-100">
            {kpis.hotMarketTop}
            <span className="text-xs font-bold text-neutral-400 font-sans ml-1">({kpis.hotMarketScore} pts)</span>
          </div>
          <p className="text-xs text-neutral-500 dark:text-neutral-400 mt-2.5 font-semibold">
            {language === 'vi' ? 'Dựa trên composite scoring' : 'Based on composite scoring'}
          </p>
        </div>

        {/* Card 3: Inventory High-Alerts */}
        <div className="glass-effect rounded-2xl p-6 border border-neutral-200/70 dark:border-neutral-800/50 hover-scale relative overflow-hidden group">
          <div className="absolute top-0 right-0 p-4 text-amber-500/10 group-hover:text-amber-500/15 transition-all duration-300">
            <Box className="h-14 w-14" />
          </div>
          <span className="text-xs font-black text-neutral-400 dark:text-neutral-500 uppercase tracking-widest block">
            {language === 'vi' ? 'Cảnh Báo Tồn Kho' : 'Inventory High-Alerts'}
          </span>
          <div className="mt-3 flex items-baseline gap-1 text-2xl font-serif font-black text-amber-600 dark:text-amber-500">
            {kpis.alertCount} SKU(s)
          </div>
          <p className="text-xs text-neutral-500 dark:text-neutral-400 mt-2.5 font-semibold">
            {language === 'vi' ? 'Cần hành động xả/bổ sung ngay' : 'Requires immediate sell/restock'}
          </p>
        </div>

        {/* Card 4: Average Ocean Freight Rate */}
        <div className="glass-effect rounded-2xl p-6 border border-neutral-200/70 dark:border-neutral-800/50 hover-scale relative overflow-hidden group">
          <div className="absolute top-0 right-0 p-4 text-neutral-500/10 group-hover:text-neutral-500/15 transition-all duration-300">
            <Ship className="h-14 w-14" />
          </div>
          <span className="text-xs font-black text-neutral-400 dark:text-neutral-500 uppercase tracking-widest block">
            {language === 'vi' ? 'Cước Biển Trung Bình' : 'Average Ocean Freight'}
          </span>
          <div className="mt-3 flex items-baseline gap-1 text-2xl font-serif font-black text-neutral-800 dark:text-neutral-200">
            ${formatNumber(kpis.avgFreight)}
            <span className="text-xs font-semibold text-neutral-400 font-sans">/ FEU</span>
          </div>
          <p className="text-xs text-neutral-500 dark:text-neutral-400 mt-2.5 font-semibold">
            {language === 'vi' ? 'Tính theo BDRY ETF index' : 'Calculated from BDRY ETF index'}
          </p>
        </div>
      </div>

      {/* ──────────────────────────────────────────────────────────
          NAVIGATION TABS (ACCENT GLOW EFFECT)
          ────────────────────────────────────────────────────────── */}
      <div className="glass-effect p-1.5 rounded-2xl border border-neutral-200/80 dark:border-neutral-800/50 flex flex-wrap gap-1.5 shadow-sm">
        <button
          onClick={() => setActiveTab('ddp')}
          className={`flex-1 min-w-[150px] py-3 px-4 rounded-xl text-xs font-bold uppercase tracking-wider flex items-center justify-center gap-2 transition-all duration-300 ${
            activeTab === 'ddp'
              ? 'bg-[#0a0a0a] text-white dark:bg-[#f5f4f2] dark:text-neutral-950 shadow-[0_4px_12px_rgba(0,0,0,0.1)] ring-1 ring-black/5'
              : 'text-neutral-500 dark:text-neutral-400 hover:text-neutral-900 dark:hover:text-neutral-100 hover:bg-neutral-100/60 dark:hover:bg-neutral-800/30'
          }`}
        >
          <DollarSign className="h-4 w-4" />
          {t[language].tab_ddp}
        </button>

        <button
          onClick={() => setActiveTab('hot-market')}
          className={`flex-1 min-w-[150px] py-3 px-4 rounded-xl text-xs font-bold uppercase tracking-wider flex items-center justify-center gap-2 transition-all duration-300 ${
            activeTab === 'hot-market'
              ? 'bg-[#0a0a0a] text-white dark:bg-[#f5f4f2] dark:text-neutral-950 shadow-[0_4px_12px_rgba(0,0,0,0.1)] ring-1 ring-black/5'
              : 'text-neutral-500 dark:text-neutral-400 hover:text-neutral-900 dark:hover:text-neutral-100 hover:bg-neutral-100/60 dark:hover:bg-neutral-800/30'
          }`}
        >
          <BarChart3 className="h-4 w-4" />
          {t[language].tab_hot}
        </button>

        <button
          onClick={() => setActiveTab('inventory')}
          className={`flex-1 min-w-[150px] py-3 px-4 rounded-xl text-xs font-bold uppercase tracking-wider flex items-center justify-center gap-2 transition-all duration-300 ${
            activeTab === 'inventory'
              ? 'bg-[#0a0a0a] text-white dark:bg-[#f5f4f2] dark:text-neutral-950 shadow-[0_4px_12px_rgba(0,0,0,0.1)] ring-1 ring-black/5'
              : 'text-neutral-500 dark:text-neutral-400 hover:text-neutral-900 dark:hover:text-neutral-100 hover:bg-neutral-100/60 dark:hover:bg-neutral-800/30'
          }`}
        >
          <Box className="h-4 w-4" />
          {t[language].tab_inventory}
        </button>

        <button
          onClick={() => setActiveTab('freight')}
          className={`flex-1 min-w-[150px] py-3 px-4 rounded-xl text-xs font-bold uppercase tracking-wider flex items-center justify-center gap-2 transition-all duration-300 ${
            activeTab === 'freight'
              ? 'bg-[#0a0a0a] text-white dark:bg-[#f5f4f2] dark:text-neutral-950 shadow-[0_4px_12px_rgba(0,0,0,0.1)] ring-1 ring-black/5'
              : 'text-neutral-500 dark:text-neutral-400 hover:text-neutral-900 dark:hover:text-neutral-100 hover:bg-neutral-100/60 dark:hover:bg-neutral-800/30'
          }`}
        >
          <Ship className="h-4 w-4" />
          {t[language].tab_freight}
        </button>

        <button
          onClick={() => setActiveTab('news')}
          className={`flex-1 min-w-[150px] py-3 px-4 rounded-xl text-xs font-bold uppercase tracking-wider flex items-center justify-center gap-2 transition-all duration-300 ${
            activeTab === 'news'
              ? 'bg-[#0a0a0a] text-white dark:bg-[#f5f4f2] dark:text-neutral-950 shadow-[0_4px_12px_rgba(0,0,0,0.1)] ring-1 ring-black/5'
              : 'text-neutral-500 dark:text-neutral-400 hover:text-neutral-900 dark:hover:text-neutral-100 hover:bg-neutral-100/60 dark:hover:bg-neutral-800/30'
          }`}
        >
          <FileText className="h-4 w-4" />
          {t[language].tab_news}
        </button>

        <button
          onClick={() => setActiveTab('methodology')}
          className={`flex-1 min-w-[150px] py-3 px-4 rounded-xl text-xs font-bold uppercase tracking-wider flex items-center justify-center gap-2 transition-all duration-300 ${
            activeTab === 'methodology'
              ? 'bg-[#0a0a0a] text-white dark:bg-[#f5f4f2] dark:text-neutral-950 shadow-[0_4px_12px_rgba(0,0,0,0.1)] ring-1 ring-black/5'
              : 'text-neutral-500 dark:text-neutral-400 hover:text-neutral-900 dark:hover:text-neutral-100 hover:bg-neutral-100/60 dark:hover:bg-neutral-800/30'
          }`}
        >
          <Info className="h-4 w-4" />
          {t[language].tab_methodology}
        </button>
      </div>

      {/* ──────────────────────────────────────────────────────────
          PANEL 1: TIN TỨC & BÁO CÁO
          ────────────────────────────────────────────────────────── */}
      {activeTab === 'news' && (
        <div className="space-y-6">
          <div className="glass-effect rounded-2xl p-6 border border-slate-200 dark:border-slate-800/80">
            <h3 className="text-sm font-extrabold text-slate-400 dark:text-slate-500 uppercase tracking-widest mb-4">
              {t[language].ingest_title}
            </h3>

            <div
              onDragEnter={handleDrag}
              onDragOver={handleDrag}
              onDragLeave={handleDrag}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              className={`border-2 border-dashed rounded-2xl p-10 flex flex-col items-center justify-center cursor-pointer transition-all ${
                dragActive
                  ? 'border-indigo-500 bg-indigo-500/5'
                  : 'border-slate-300 dark:border-slate-700/60 hover:border-indigo-500 dark:hover:border-indigo-500/50 hover:bg-slate-50/50 dark:hover:bg-slate-800/10'
              }`}
            >
              <input
                type="file"
                ref={fileInputRef}
                onChange={handleFileInput}
                accept=".pdf"
                className="hidden"
              />

              {uploadState === 'idle' && (
                <>
                  <div className="p-4 bg-indigo-500/10 rounded-full text-indigo-500 mb-4 animate-bounce">
                    <UploadCloud className="h-8 w-8" />
                  </div>
                  <p className="text-slate-700 dark:text-slate-200 font-semibold text-sm text-center">
                    {t[language].drag_drop} <span className="text-indigo-500 hover:underline">{t[language].browse}</span>
                  </p>
                  <p className="text-slate-400 dark:text-slate-500 text-xs mt-2">
                    {t[language].pdf_limit}
                  </p>
                </>
              )}

              {uploadState === 'uploading' && (
                <div className="w-full max-w-md flex flex-col items-center py-4">
                  <FileText className="h-10 w-10 text-indigo-500 animate-pulse mb-3" />
                  <p className="text-sm font-semibold text-slate-700 dark:text-slate-300 text-center">
                    {t[language].processing} {uploadedFileName}...
                  </p>
                  <div className="w-full bg-slate-200 dark:bg-slate-700 rounded-full h-1.5 mt-4 overflow-hidden">
                    <div
                      className="bg-indigo-600 h-1.5 rounded-full transition-all duration-300"
                      style={{ width: `${uploadProgress}%` }}
                    ></div>
                  </div>
                  <p className="text-xs text-slate-400 dark:text-slate-500 mt-2 text-center">
                    {t[language].ai_status}
                  </p>
                </div>
              )}

              {uploadState === 'success' && (
                <div className="flex flex-col items-center py-4 text-center">
                  <div className="p-3 bg-emerald-500/10 rounded-full text-emerald-500 mb-3">
                    <CheckCircle className="h-8 w-8" />
                  </div>
                  <p className="text-sm font-bold text-slate-800 dark:text-emerald-400">
                    {t[language].success}
                  </p>
                  <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 max-w-sm">
                    {t[language].success_desc}
                  </p>
                </div>
              )}

              {uploadState === 'error' && (
                <div className="flex flex-col items-center py-4 text-center">
                  <div className="p-3 bg-rose-500/10 rounded-full text-rose-500 mb-3">
                    <AlertCircle className="h-8 w-8" />
                  </div>
                  <p className="text-sm font-bold text-rose-500">
                    {t[language].error_title}
                  </p>
                  <p className="text-xs text-slate-400 mt-1">
                    {t[language].error_desc}
                  </p>
                </div>
              )}
            </div>
          </div>

          {/* Timeline events */}
          <div className="space-y-4">
            <div className="glass-effect p-4 rounded-2xl border border-slate-200 dark:border-slate-800/80">
              <div className="flex flex-col xl:flex-row xl:items-center justify-between gap-4">
                <div className="relative w-full xl:w-96 flex items-center gap-2">
                  <Search className="absolute left-3.5 top-3 h-4.5 w-4.5 text-slate-400" />
                  <input
                    type="text"
                    placeholder={t[language].search_placeholder}
                    value={searchTerm}
                    onChange={(e) => setSearchTerm(e.target.value)}
                    className="flex-1 pl-10 pr-4 py-2 text-sm bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-slate-950 dark:text-white focus:outline-none focus:border-indigo-500"
                  />
                  <button
                    onClick={() => setShowFilters(v => !v)}
                    className="xl:hidden ml-2 p-2 rounded-xl bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 flex items-center gap-1 text-xs font-semibold"
                  >
                    <Filter className="h-3.5 w-3.5" />
                    Lọc
                  </button>
                </div>

                <div className={`${showFilters ? 'flex' : 'hidden xl:flex'} flex-wrap items-center gap-3`}>
                  <div className="flex items-center gap-1 text-xs text-slate-400 font-bold mr-1">
                    <Filter className="h-3.5 w-3.5" />
                    BỘ LỌC:
                  </div>

                  <select
                    value={filterCommodity}
                    onChange={(e) => setFilterCommodity(e.target.value)}
                    className="px-3 py-1.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-850 rounded-xl text-xs font-semibold focus:outline-none focus:border-indigo-500"
                  >
                    {commodityOptions.map(opt => (
                      <option key={opt.value} value={opt.value}>{opt.label}</option>
                    ))}
                  </select>

                  <select
                    value={filterImpact}
                    onChange={(e) => setFilterImpact(e.target.value)}
                    className="px-3 py-1.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-850 rounded-xl text-xs font-semibold focus:outline-none focus:border-indigo-500"
                  >
                    {impactOptions.map(opt => (
                      <option key={opt.value} value={opt.value}>{opt.label}</option>
                    ))}
                  </select>

                  <select
                    value={filterSeverity}
                    onChange={(e) => setFilterSeverity(e.target.value)}
                    className="px-3 py-1.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-850 rounded-xl text-xs font-semibold focus:outline-none focus:border-indigo-500"
                  >
                    {severityOptions.map(opt => (
                      <option key={opt.value} value={opt.value}>{opt.label}</option>
                    ))}
                  </select>
                </div>
              </div>
            </div>

            <div className="space-y-4">
              {loading ? (
                <div className="py-20 flex justify-center text-slate-400">
                  <RefreshCw className="h-8 w-8 animate-spin" />
                </div>
              ) : filteredEvents.length === 0 ? (
                <div className="glass-effect rounded-2xl py-16 text-center text-slate-500 border border-dashed border-slate-200 dark:border-slate-700/50">
                  <Info className="h-8 w-8 text-slate-400 mx-auto mb-2" />
                  <p className="font-semibold text-sm">{t[language].empty_state}</p>
                </div>
              ) : (
                <div className="space-y-4">
                  {filteredEvents.map((ev) => (
                    <div
                      key={ev.id}
                      className={`glass-effect rounded-2xl p-5 hover-scale border border-slate-200 dark:border-slate-800 transition-all ${getBorderColor(ev.impact)}`}
                    >
                      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 mb-3">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-bold text-xs text-indigo-600 dark:text-indigo-400 bg-indigo-500/10 px-2.5 py-0.5 rounded-lg border border-indigo-500/20">
                            {ev.commodity}
                          </span>
                          <span className="text-slate-400 text-xs flex items-center gap-1">
                            <MapPin className="h-3.5 w-3.5" />
                            {ev.region}
                          </span>
                          <span className="text-slate-400 text-xs flex items-center gap-1">
                            <Calendar className="h-3.5 w-3.5" />
                            {ev.date}
                          </span>
                        </div>

                        <div className="flex items-center gap-2">
                          {getSeverityBadge(ev.severity)}
                          {getImpactBadge(ev.impact)}
                        </div>
                      </div>

                      <div className="flex items-start gap-3">
                        <div className="p-2 bg-slate-100 dark:bg-slate-800 rounded-xl text-slate-500 dark:text-slate-400 shrink-0">
                          <FileText className="h-4.5 w-4.5" />
                        </div>
                        <div>
                          <h4 className="text-sm font-bold text-slate-900 dark:text-white my-0">
                            {ev.eventType}
                          </h4>
                          <p className="text-xs md:text-sm text-slate-600 dark:text-slate-400 mt-1 leading-relaxed">
                            {ev.summary}
                          </p>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* ──────────────────────────────────────────────────────────
          PANEL 2: MA TRẬN KHUYẾN NGHỊ DDP (LANDED COST ENGINE)
          ────────────────────────────────────────────────────────── */}
      {activeTab === 'ddp' && (
        <div className="space-y-6 animate-fade-in">
          {/* Filters Bar */}
          <div className="glass-effect p-5 rounded-2xl border border-slate-200 dark:border-slate-800/80 flex flex-col md:flex-row gap-4 items-start md:items-center justify-between">
            <div className="flex items-center gap-2 text-slate-900 dark:text-white font-extrabold text-sm tracking-wide">
              <Filter className="h-4 w-4 text-indigo-500" />
              {language === 'vi' ? 'BỘ LỌC TỒN KHO & SKU NỘI BỘ' : 'INTERNAL STOCK & SKU FILTERS'}
            </div>

            <div className="flex flex-wrap gap-3 items-center w-full md:w-auto">
              <select
                value={filterDdpWh}
                onChange={(e) => setFilterDdpWh(e.target.value)}
                className="flex-1 md:flex-none px-4 py-2.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs font-semibold focus:outline-none focus:border-indigo-500"
              >
                <option value="">{language === 'vi' ? 'Tất cả Kho hàng' : 'All Warehouses'}</option>
                <option value="HCM01">HCM01 - Kho Hồ Chí Minh</option>
                <option value="HPH01">HPH01 - Kho Hải Phòng</option>
              </select>

              <select
                value={filterDdpSku}
                onChange={(e) => setFilterDdpSku(e.target.value)}
                className="flex-1 md:flex-none px-4 py-2.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs font-semibold focus:outline-none focus:border-indigo-500"
              >
                <option value="">{language === 'vi' ? 'Tất cả SKU' : 'All SKUs'}</option>
                <option value="PP-J340-HOMO">PP-J340-HOMO</option>
                <option value="PP-K490-COPO">PP-K490-COPO</option>
                <option value="PE-2426H-LD">PE-2426H-LD</option>
                <option value="PE-5502-HD">PE-5502-HD</option>
                <option value="PVC-SG5">PVC-SG5</option>
                <option value="PVC-P440">PVC-P440</option>
              </select>
            </div>
          </div>

          {/* DDP Recommendations Display */}
          {loading ? (
            <div className="py-20 flex justify-center text-slate-400">
              <RefreshCw className="h-8 w-8 animate-spin animate-infinite" />
            </div>
          ) : ddpRecs.length === 0 ? (
            <div className="glass-effect rounded-2xl py-16 text-center text-slate-500 border border-dashed border-slate-200 dark:border-slate-700/50">
              <Info className="h-8 w-8 text-slate-400 mx-auto mb-2" />
              <p className="font-semibold text-sm">{t[language].empty_state}</p>
            </div>
          ) : (
            <div className="space-y-6">
              {ddpRecs.map((lot) => (
                <div key={lot.lot_number} className="glass-effect rounded-2xl p-6 border border-neutral-200/70 dark:border-neutral-800/50 shadow-md space-y-5">
                  
                  {/* Lot Metadata Block */}
                  <div className="flex flex-col lg:flex-row justify-between items-start lg:items-center gap-4 bg-neutral-50 dark:bg-neutral-900/35 p-4 rounded-xl border border-neutral-100 dark:border-neutral-800/30">
                    <div className="space-y-1">
                      <div className="flex items-center gap-2.5">
                        <span className="text-xs font-mono font-black bg-[#0a0a0a] dark:bg-[#f5f4f2] text-white dark:text-neutral-950 px-2.5 py-0.5 rounded shadow-sm">
                          {lot.lot_number}
                        </span>
                        <h4 className="text-base font-extrabold text-neutral-900 dark:text-white my-0">
                          {lot.sku_code}
                        </h4>
                      </div>
                      <div className="text-xs text-neutral-450 dark:text-neutral-500 flex items-center gap-2 mt-1">
                        <span className="font-semibold">{language === 'vi' ? 'Kho nguồn:' : 'Source Warehouse:'} <span className="text-neutral-700 dark:text-neutral-300 font-bold">{lot.origin_warehouse_code}</span></span>
                        <span>•</span>
                        <span className="font-semibold">{language === 'vi' ? 'Tồn kho khả dụng:' : 'Available Stock:'} <span className="text-neutral-700 dark:text-neutral-300 font-bold">{lot.quantity_remaining_tons} T</span></span>
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      <Sparkles className="h-4 w-4 text-[#ff6b00] animate-pulse" />
                      <span className="text-xs text-[#ff6b00] font-extrabold uppercase tracking-wider">
                        {language === 'vi' ? 'AI Margin Optimizer' : 'AI Margin Optimizer'}
                      </span>
                    </div>
                  </div>

                  {/* Recommendation Card Grid */}
                  <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
                    {lot.recommendations.map((rec) => {
                      const isExpanded = expandedLot === `${lot.lot_number}-${rec.destination_country}`;
                      return (
                        <div
                          key={rec.destination_country}
                          className={`p-5 rounded-2xl bg-white/45 dark:bg-neutral-900/30 border-t-2 hover:bg-white/75 dark:hover:bg-neutral-900/65 ${
                            rec.recommendation === 'LONG'
                              ? 'border-t-emerald-500 border-x-neutral-200/60 border-b-neutral-200/60 dark:border-x-neutral-800/40 dark:border-b-neutral-800/40 hover:shadow-[0_8px_20px_rgba(16,185,129,0.04)]'
                              : rec.recommendation === 'HOLD'
                              ? 'border-t-amber-500 border-x-neutral-200/60 border-b-neutral-200/60 dark:border-x-neutral-800/40 dark:border-b-neutral-800/40 hover:shadow-[0_8px_20px_rgba(245,158,11,0.04)]'
                              : 'border-t-rose-500 border-x-neutral-200/60 border-b-neutral-200/60 dark:border-x-neutral-800/40 dark:border-b-neutral-800/40 hover:shadow-[0_8px_20px_rgba(239,68,68,0.04)]'
                          } hover:shadow-sm cursor-pointer transition-all duration-350`}
                          onClick={() => setSelectedDdpDetail({ lot, rec })}
                        >
                          <div className="space-y-3">
                            <div className="flex items-center justify-between border-b border-neutral-200/50 dark:border-neutral-800/50 pb-2">
                              <span className="text-xs font-bold text-neutral-800 dark:text-neutral-200 flex items-center gap-1.5">
                                <MapPin className="h-3.5 w-3.5 text-neutral-400" />
                                {rec.destination_country}
                              </span>
                              <span className="text-xs font-black px-2 py-0.5 rounded bg-neutral-100 dark:bg-neutral-800 text-neutral-500 dark:text-neutral-400 border border-neutral-200/20 dark:border-neutral-700/20">
                                #{rec.rank}
                              </span>
                            </div>

                            {/* DDP Pricing Summary */}
                            <div className="space-y-2 text-xs">
                              <div className="flex justify-between items-center">
                                <span className="text-neutral-450 dark:text-neutral-500 font-semibold flex items-center gap-1">
                                  FOB Cost:
                                  <span className="text-xs opacity-60 bg-neutral-100 dark:bg-neutral-800 px-1 py-0.2 rounded border border-neutral-200/10 dark:border-neutral-700/10 text-neutral-500 font-mono">SAP</span>
                                </span>
                                <span className="font-extrabold text-neutral-700 dark:text-neutral-300">${formatNumber(rec.fob_cost_usd_per_ton)}</span>
                              </div>
                              <div className="flex justify-between items-center">
                                <span className="text-neutral-450 dark:text-neutral-500 font-semibold flex items-center gap-1">
                                  Landed DDP:
                                  <span className="text-xs opacity-60 bg-neutral-100 dark:bg-neutral-800 px-1 py-0.2 rounded border border-neutral-200/10 dark:border-neutral-700/10 text-neutral-500 font-mono">Calc</span>
                                </span>
                                <span className="font-extrabold text-neutral-700 dark:text-neutral-300">${formatNumber(rec.ddp)}</span>
                              </div>
                              <div className="flex justify-between items-center">
                                <span className="text-neutral-450 dark:text-neutral-500 font-semibold flex items-center gap-1">
                                  Target Price:
                                  <span className="text-xs border border-[#ff6b00]/25 text-[#ff791a] px-1 py-0.2 rounded font-bold uppercase font-mono">
                                    {rec.target_price_source === 'customer_bid' ? 'Bids' : rec.target_price_source === 'sales_order' ? 'Orders' : 'DCE'}
                                  </span>
                                </span>
                                <span className="font-extrabold text-neutral-700 dark:text-slate-300">${formatNumber(rec.target_price)}</span>
                              </div>
                            </div>
                          </div>


                          {/* Bottom block: Margin & Recommendation Action */}
                          <div className="border-t border-neutral-200/40 dark:border-neutral-800/40 mt-4 pt-3 flex items-center justify-between">
                            <div>
                              <span className="text-xs text-neutral-450 dark:text-neutral-500 font-bold uppercase tracking-wider block">Est. Margin</span>
                              <span className={`text-base font-serif font-black ${rec.margin >= 0 ? 'text-emerald-500' : 'text-rose-500'}`}>
                                {rec.margin >= 0 ? '+' : ''}{formatNumber(rec.margin)} USD
                              </span>
                            </div>

                            <span className={`text-xs font-black px-2.5 py-1 rounded border shadow-sm ${
                              rec.recommendation === 'LONG'
                                ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20'
                                : rec.recommendation === 'SELL'
                                ? 'bg-emerald-600/10 text-emerald-700 dark:text-emerald-300 border-emerald-600/20'
                                : rec.recommendation === 'HOLD'
                                ? 'bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20'
                                : 'bg-rose-500/10 text-rose-600 dark:text-rose-400 border-rose-500/20'
                            }`}>
                              {rec.recommendation}
                            </span>
                          </div>

                          <div className="text-xs text-[#ff6b00] text-center mt-3 border-t border-slate-100 dark:border-slate-800/30 pt-2 flex items-center justify-center gap-1 font-bold">
                            <Sparkles className="h-3.5 w-3.5 animate-pulse" />
                            {language === 'vi' ? 'Xem AI phân tích' : 'View AI Analysis'}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* ──────────────────────────────────────────────────────────
          PANEL 3: CHỈ SỐ THỊ TRƯỜNG "HOT" (HOT MARKET INDEX)
          ────────────────────────────────────────────────────────── */}
      {activeTab === 'hot-market' && (
        <div className="grid grid-cols-1 xl:grid-cols-4 gap-6 animate-fade-in">
          {/* Modeling Sidebar */}
          <div className="glass-effect p-6 rounded-2xl border border-neutral-200/70 dark:border-neutral-800/50 shadow-md space-y-6 h-fit">
            <div>
              <h3 className="text-sm font-extrabold text-neutral-900 dark:text-white uppercase tracking-wider flex items-center gap-2 m-0 pb-3 border-b border-neutral-200/50 dark:border-neutral-800/50">
                <Sliders className="h-4.5 w-4.5 text-[#ff6b00]" />
                {language === 'vi' ? 'Cấu Hình Trọng Số' : 'Weight Config Calibration'}
              </h3>
              <p className="text-xs text-neutral-400 mt-1 leading-normal">
                {language === 'vi' ? 'Hiệu chuẩn tầm quan trọng của 5 tiêu chí tính điểm Composite.' : 'Calibrate importance weights of the 5 composite scoring criteria.'}
              </p>
            </div>

            {/* Commodity Select */}
            <div className="space-y-1.5">
              <label className="text-xs font-bold text-neutral-400 uppercase tracking-widest">{language === 'vi' ? 'Hạt nhựa phân tích' : 'Resin Commodity'}</label>
              <select
                value={hotCommodity}
                onChange={(e) => setHotCommodity(e.target.value)}
                className="w-full px-3 py-2.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs font-semibold focus:outline-none focus:border-[#ff6b00]"
              >
                <option value="pp">PP Resin</option>
                <option value="pe">PE Resin</option>
                <option value="pvc">PVC Resin</option>
              </select>
            </div>

            {/* Sliders Block */}
            <div className="space-y-5">
              <div className="space-y-1">
                <div className="flex justify-between text-xs font-bold text-neutral-700 dark:text-neutral-350">
                  <span>Biên Lợi Nhuận (Margin)</span>
                  <span className="text-[#ff6b00]">{Math.round(weights.w_margin * 100)}%</span>
                </div>
                <input
                  type="range" min="0" max="1" step="0.05"
                  value={weights.w_margin}
                  onChange={(e) => setWeights(prev => ({ ...prev, w_margin: parseFloat(e.target.value) }))}
                  className="w-full accent-[#ff6b00] cursor-pointer h-1 bg-slate-200 dark:bg-neutral-800 rounded-lg appearance-none"
                />
              </div>

              <div className="space-y-1">
                <div className="flex justify-between text-xs font-bold text-neutral-700 dark:text-neutral-350">
                  <span>Biến Động Cước (Volatility)</span>
                  <span className="text-[#ff6b00]">{Math.round(weights.w_volatility * 100)}%</span>
                </div>
                <input
                  type="range" min="0" max="1" step="0.05"
                  value={weights.w_volatility}
                  onChange={(e) => setWeights(prev => ({ ...prev, w_volatility: parseFloat(e.target.value) }))}
                  className="w-full accent-[#ff6b00] cursor-pointer h-1 bg-slate-200 dark:bg-neutral-800 rounded-lg appearance-none"
                />
              </div>

              <div className="space-y-1">
                <div className="flex justify-between text-xs font-bold text-neutral-700 dark:text-neutral-350">
                  <span>Cầu Đột Biến (Demand)</span>
                  <span className="text-[#ff6b00]">{Math.round(weights.w_demand * 100)}%</span>
                </div>
                <input
                  type="range" min="0" max="1" step="0.05"
                  value={weights.w_demand}
                  onChange={(e) => setWeights(prev => ({ ...prev, w_demand: parseFloat(e.target.value) }))}
                  className="w-full accent-[#ff6b00] cursor-pointer h-1 bg-slate-200 dark:bg-neutral-800 rounded-lg appearance-none"
                />
              </div>

              <div className="space-y-1">
                <div className="flex justify-between text-xs font-bold text-neutral-700 dark:text-neutral-350">
                  <span>Cost Nhà Sản Xuất (Producer)</span>
                  <span className="text-[#ff6b00]">{Math.round(weights.w_producer_cost * 100)}%</span>
                </div>
                <input
                  type="range" min="0" max="1" step="0.05"
                  value={weights.w_producer_cost}
                  onChange={(e) => setWeights(prev => ({ ...prev, w_producer_cost: parseFloat(e.target.value) }))}
                  className="w-full accent-[#ff6b00] cursor-pointer h-1 bg-slate-200 dark:bg-neutral-800 rounded-lg appearance-none"
                />
              </div>

              <div className="space-y-1">
                <div className="flex justify-between text-xs font-bold text-neutral-700 dark:text-neutral-350">
                  <span>Spread Giá (Spread)</span>
                  <span className="text-[#ff6b00]">{Math.round(weights.w_spread * 100)}%</span>
                </div>
                <input
                  type="range" min="0" max="1" step="0.05"
                  value={weights.w_spread}
                  onChange={(e) => setWeights(prev => ({ ...prev, w_spread: parseFloat(e.target.value) }))}
                  className="w-full accent-[#ff6b00] cursor-pointer h-1 bg-slate-200 dark:bg-neutral-800 rounded-lg appearance-none"
                />
              </div>
            </div>

            {/* Total check */}
            <div className="p-3 bg-slate-50 dark:bg-slate-800/50 rounded-2xl flex items-center justify-between text-xs">
              <span className="text-slate-400 font-semibold">{language === 'vi' ? 'Tổng tỷ trọng:' : 'Total Weights:'}</span>
              <span className={`font-black px-2.5 py-0.5 rounded-full ${
                Math.abs((weights.w_margin + weights.w_volatility + weights.w_demand + weights.w_producer_cost + weights.w_spread) - 1.0) <= 0.01
                  ? 'bg-emerald-500/10 text-emerald-500'
                  : 'bg-rose-500/10 text-rose-500'
              }`}>
                {Math.round((weights.w_margin + weights.w_volatility + weights.w_demand + weights.w_producer_cost + weights.w_spread) * 100)}%
              </span>
            </div>

            <button
              onClick={() => setWeights({ w_margin: 0.30, w_volatility: 0.15, w_demand: 0.20, w_producer_cost: 0.15, w_spread: 0.20 })}
              className="w-full py-3 bg-indigo-600 hover:bg-indigo-700 text-white rounded-2xl text-xs font-bold transition-all shadow-md shadow-indigo-600/10 active:scale-95"
            >
              {language === 'vi' ? 'Reset Trọng Số' : 'Reset to Default'}
            </button>
          </div>

          {/* Ranking Board */}
          <div className="xl:col-span-3 glass-effect p-6 rounded-2xl border border-neutral-200/70 dark:border-neutral-800/50 shadow-md space-y-6">
            <div className="border-b border-neutral-200/50 dark:border-neutral-800/50 pb-3 flex items-center justify-between">
              <h3 className="text-sm font-extrabold text-neutral-900 dark:text-white uppercase tracking-wider my-0 flex items-center gap-2">
                <BarChart3 className="h-4.5 w-4.5 text-[#ff6b00]" />
                {language === 'vi' ? 'Bảng Phân Tích Điểm Số Thị Trường Hot' : 'Hot Market Composite Matrix'}
              </h3>
            </div>

            {/* Momentum Indicator based on ta library */}
            {hotMomentum && (
              <div className="flex flex-wrap gap-4 items-center bg-neutral-50/50 dark:bg-neutral-900/35 p-3 rounded-xl border border-neutral-200/20 dark:border-neutral-800/30 text-xs">
                <div className="flex items-center gap-1.5 font-bold text-neutral-600 dark:text-neutral-350">
                  <Activity className="h-4 w-4 text-[#ff6b00] animate-pulse" />
                  <span>{language === 'vi' ? 'Xung lượng Thị trường (14d RSI):' : 'Market Momentum (14d RSI):'}</span>
                </div>
                <div className="flex items-center gap-2.5">
                  <span className="font-serif font-extrabold text-[#ff6b00] text-sm">{hotMomentum.rsi_14}%</span>
                  <span className={`text-xs font-black px-2 py-0.5 rounded border shadow-sm ${
                    hotMomentum.trend_signal.includes('BULLISH') 
                      ? 'bg-emerald-500/10 text-emerald-500 border-emerald-500/20' 
                      : hotMomentum.trend_signal.includes('BEARISH')
                      ? 'bg-rose-500/10 text-rose-500 border-rose-500/20'
                      : 'bg-neutral-100 dark:bg-neutral-800 text-neutral-450 border-neutral-200/10'
                  }`}>
                    {hotMomentum.trend_signal}
                  </span>
                </div>
              </div>
            )}

            {loading ? (
              <div className="py-20 flex justify-center text-slate-400">
                <RefreshCw className="h-8 w-8 animate-spin" />
              </div>
            ) : hotRanking.length === 0 ? (
              <p className="text-center text-slate-400 py-10">
                {language === 'vi' ? 'Thiếu thông tin bảng xếp hạng' : 'No ranking matrix calculated.'}
              </p>
            ) : (
              <div className="space-y-4">
                {hotRanking.map((item) => (
                  <div key={item.destination_country} className="p-4 bg-neutral-50/40 dark:bg-neutral-900/25 hover:bg-neutral-100/40 dark:hover:bg-neutral-850/35 border border-neutral-200/40 dark:border-neutral-800/50 rounded-xl flex flex-col md:flex-row md:items-center justify-between gap-4 transition-all duration-300">
                    
                    {/* Rank Indicator */}
                    <div className="flex items-center gap-3">
                      <div className={`h-10 w-10 rounded flex items-center justify-center font-black text-sm shrink-0 border ${
                        item.rank === 1
                          ? 'bg-yellow-500/10 text-yellow-600 dark:text-yellow-400 border-yellow-500/20'
                          : item.rank === 2
                          ? 'bg-neutral-400/10 text-neutral-500 dark:text-neutral-400 border-neutral-450/20'
                          : 'bg-[#ff6b00]/10 text-[#ff6b00] border-[#ff6b00]/25'
                      }`}>
                        #{item.rank}
                      </div>

                      <div>
                        <h4 className="text-sm font-extrabold text-neutral-900 dark:text-white my-0 flex items-center gap-1.5">
                          {item.destination_country}
                          <MapPin className="h-3.5 w-3.5 text-neutral-400" />
                        </h4>
                        <div className="flex items-center gap-2 mt-0.5">
                          <span className="text-xs text-neutral-400 uppercase tracking-widest font-semibold block">
                            {language === 'vi' ? 'Thành viên ASEAN' : 'ASEAN destination'}
                          </span>
                          {item.percentile_rank && (
                            <>
                              <span className="text-neutral-300 dark:text-neutral-700 text-xs">•</span>
                              <span className="text-xs font-bold text-[#ff6b00] bg-[#ff6b00]/5 px-1.5 py-0.2 rounded border border-[#ff6b00]/15">
                                {language === 'vi' ? `Phân vị: ${item.percentile_rank}%` : `Percentile: ${item.percentile_rank}%`}
                              </span>
                            </>
                          )}
                        </div>
                      </div>
                    </div>

                    {/* Score Bar Indicators */}
                    <div className="grid grid-cols-5 gap-3 flex-1 max-w-xl">
                      <div className="space-y-1">
                        <div className="flex justify-between text-xs font-bold text-neutral-400 uppercase">
                          <span>Margin</span>
                          <span>{item.breakdown.score_margin}</span>
                        </div>
                        <div className="w-full bg-neutral-200 dark:bg-neutral-800 h-1 rounded-full overflow-hidden">
                          <div className="bg-[#ff6b00] h-full" style={{ width: `${item.breakdown.score_margin}%` }}></div>
                        </div>
                      </div>

                      <div className="space-y-1">
                        <div className="flex justify-between text-xs font-bold text-neutral-400 uppercase">
                          <span>Volat</span>
                          <span>{item.breakdown.score_volatility}</span>
                        </div>
                        <div className="w-full bg-neutral-200 dark:bg-neutral-800 h-1 rounded-full overflow-hidden">
                          <div className="bg-[#ff6b00] h-full" style={{ width: `${item.breakdown.score_volatility}%` }}></div>
                        </div>
                      </div>

                      <div className="space-y-1">
                        <div className="flex justify-between text-xs font-bold text-neutral-400 uppercase">
                          <span>Demand</span>
                          <span>{item.breakdown.score_demand}</span>
                        </div>
                        <div className="w-full bg-neutral-200 dark:bg-neutral-800 h-1 rounded-full overflow-hidden">
                          <div className="bg-[#ff6b00] h-full" style={{ width: `${item.breakdown.score_demand}%` }}></div>
                        </div>
                      </div>

                      <div className="space-y-1">
                        <div className="flex justify-between text-xs font-bold text-neutral-400 uppercase">
                          <span>Producer</span>
                          <span>{item.breakdown.score_producer_cost}</span>
                        </div>
                        <div className="w-full bg-neutral-200 dark:bg-neutral-800 h-1 rounded-full overflow-hidden">
                          <div className="bg-[#ff6b00] h-full" style={{ width: `${item.breakdown.score_producer_cost}%` }}></div>
                        </div>
                      </div>

                      <div className="space-y-1">
                        <div className="flex justify-between text-xs font-bold text-neutral-400 uppercase">
                          <span>Spread</span>
                          <span>{item.breakdown.score_spread}</span>
                        </div>
                        <div className="w-full bg-neutral-200 dark:bg-neutral-800 h-1 rounded-full overflow-hidden">
                          <div className="bg-[#ff6b00] h-full" style={{ width: `${item.breakdown.score_spread}%` }}></div>
                        </div>
                      </div>
                    </div>

                    {/* Composite Badge */}
                    <div className="px-4 py-2.5 bg-neutral-100/60 dark:bg-neutral-900/40 rounded-xl border border-neutral-200/50 dark:border-neutral-800 text-center min-w-[90px] shadow-sm shrink-0">
                      <span className="text-xs text-[#ff6b00] uppercase tracking-widest font-bold block mb-0.5">Composite</span>
                      <span className="text-xl font-serif font-black text-[#ff6b00] dark:text-[#ff802b] leading-none">
                        {item.composite_score}
                      </span>
                    </div>

                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* ──────────────────────────────────────────────────────────
          PANEL 4: KIẾN NGHỊ TỒN KHO & CẢNH BÁO
          ────────────────────────────────────────────────────────── */}
      {activeTab === 'inventory' && (
        <div className="space-y-6 animate-fade-in">
          {/* Safety stock trigger bar */}
          <div className="glass-effect p-5 rounded-xl border border-neutral-200/50 dark:border-neutral-800/80 flex flex-col md:flex-row gap-4 items-start md:items-center justify-between">
            <div className="flex items-center gap-2 text-neutral-900 dark:text-white font-extrabold text-sm tracking-wide">
              <Box className="h-4.5 w-4.5 text-[#ff6b00]" />
              {language === 'vi' ? 'CẤU HÌNH THỜI GIAN THỰC SAFETY STOCK' : 'REAL-TIME SAFETY STOCK CALIBRATION'}
            </div>

            <div className="flex items-center gap-3 w-full md:w-auto justify-end">
              <label className="text-xs font-semibold text-neutral-450 dark:text-neutral-500">{language === 'vi' ? 'Ngưỡng an toàn tối thiểu (Tấn):' : 'Safety stock limit (Tons):'}</label>
              <input
                type="number"
                value={safetyThreshold}
                onChange={(e) => setSafetyThreshold(parseFloat(e.target.value) || 200.0)}
                className="w-24 px-3 py-1.5 bg-white dark:bg-[#0f0f0f] border border-neutral-250 dark:border-neutral-800 rounded-xl text-xs font-extrabold text-center focus:outline-none focus:border-[#ff6b00]"
              />
            </div>
          </div>

          {/* Cards Grid */}
          {loading ? (
            <div className="py-20 flex justify-center text-slate-400">
              <RefreshCw className="h-8 w-8 animate-spin" />
            </div>
          ) : inventoryRecs.length === 0 ? (
            <p className="text-center text-slate-400 py-10">
              {language === 'vi' ? 'Không có dữ liệu tồn kho' : 'No inventory records found.'}
            </p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {inventoryRecs.map((item, idx) => (
                <div key={idx} className="glass-effect rounded-2xl p-6 border border-neutral-200/50 dark:border-neutral-800/55 flex flex-col justify-between gap-5 hover:shadow-md transition-all duration-300 relative overflow-hidden group">
                  
                  {/* Subtle color coding on top border */}
                  <div className={`absolute top-0 left-0 right-0 h-1.5 ${
                    item.status === 'SELL' ? 'bg-emerald-500' : item.status === 'HOLD' ? 'bg-amber-500' : 'bg-rose-500'
                  }`}></div>

                  <div className="space-y-4">
                    {/* Header info */}
                    <div className="flex items-center justify-between border-b border-neutral-100 dark:border-neutral-800/60 pb-3">
                      <div>
                        <h4 className="text-base font-extrabold text-neutral-900 dark:text-white my-0">
                          {item.sku_code}
                        </h4>
                        <span className="text-neutral-450 dark:text-neutral-500 text-xs flex items-center gap-1.5 mt-0.5 font-medium">
                          <MapPin className="h-3.5 w-3.5" />
                          {item.warehouse_name} ({item.warehouse_code})
                        </span>
                      </div>

                      {/* Status indicator badge */}
                      <span className={`text-xs font-black px-2.5 py-1 rounded border shadow-sm ${
                        item.status === 'SELL'
                          ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20'
                          : item.status === 'HOLD'
                          ? 'bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20'
                          : item.status === 'REPLENISH'
                          ? 'bg-rose-500/10 text-rose-600 dark:text-rose-400 border-rose-500/20'
                          : 'bg-neutral-200 dark:bg-neutral-750 text-neutral-500 border-neutral-350'
                      }`}>
                        {item.status}
                      </span>
                    </div>

                    {/* Three metric cards */}
                    <div className="grid grid-cols-3 gap-3">
                      <div className="p-3 bg-neutral-50/50 dark:bg-neutral-900/40 rounded-xl text-center border border-neutral-200/20 dark:border-neutral-800/40">
                        <span className="text-xs text-neutral-450 dark:text-neutral-500 font-bold uppercase tracking-wider block">{language === 'vi' ? 'Tồn Kho Thực' : 'Actual Stock'}</span>
                        <span className="text-base font-serif font-black text-neutral-800 dark:text-neutral-200 block mt-1">{item.current_stock} T</span>
                      </div>
                      <div className="p-3 bg-neutral-50/50 dark:bg-neutral-900/40 rounded-xl text-center border border-neutral-200/20 dark:border-neutral-800/40 flex flex-col justify-between">
                        <div>
                          <span className="text-xs text-neutral-450 dark:text-neutral-500 font-bold uppercase tracking-wider block">{language === 'vi' ? 'Ngưỡng An Toàn' : 'Safety Stock'}</span>
                          <span className="text-base font-serif font-black text-neutral-550 dark:text-neutral-400 block mt-1">{item.safety_stock} T</span>
                        </div>
                        {item.statistical_safety_stock && (
                          <span className="text-xs text-[#ff6b00] font-bold block mt-1.5 pt-1 border-t border-neutral-200/20 dark:border-neutral-800/20">
                            {language === 'vi' ? `Thống kê: ${item.statistical_safety_stock}T` : `Stat SS: ${item.statistical_safety_stock}T`}
                          </span>
                        )}
                      </div>
                      <div className="p-3 bg-neutral-50/50 dark:bg-neutral-900/40 rounded-xl text-center border border-neutral-200/20 dark:border-neutral-800/40">
                        <span className="text-xs text-neutral-450 dark:text-neutral-500 font-bold uppercase tracking-wider block">{language === 'vi' ? 'Cầu Ngắn Hạn' : 'Open Bids'}</span>
                        <span className="text-base font-serif font-black text-neutral-550 dark:text-neutral-400 block mt-1">{item.short_term_demand} T</span>
                      </div>
                    </div>

                    {/* Demand surge alerts */}
                    {item.has_demand_surge_signal && (
                      <div className="p-3 bg-yellow-500/10 border border-yellow-500/20 rounded-xl flex items-start gap-2.5">
                        <AlertTriangle className="h-4 w-4 text-yellow-600 dark:text-yellow-450 shrink-0 mt-0.5" />
                        <div>
                          <span className="text-xs font-extrabold text-yellow-600 dark:text-yellow-400 block tracking-wide">
                            {language === 'vi' ? 'TÍN HIỆU CẦU TĂNG ĐỘT BIẾN' : 'DEMAND SURGE DETECTED'}
                          </span>
                          <span className="text-xs text-neutral-600 dark:text-neutral-400 leading-relaxed block mt-0.5">
                            {language === 'vi' 
                              ? 'Cơ chế quét AI phát hiện tin tức Bullish trong vòng 7 ngày qua, báo hiệu lực mua sắp gia tăng.'
                              : 'AI detected bullish events in the past 7 days, signaling upward demand pressure.'}
                          </span>
                        </div>
                      </div>
                    )}
                  </div>

                  {/* Recommendation action text */}
                  <div className="p-4 bg-[#ff6b00]/5 dark:bg-[#ff6b00]/10 border border-[#ff6b00]/15 dark:border-[#ff6b00]/10 rounded-xl relative">
                    <span className="absolute top-0 right-0 p-3 text-[#ff6b00]/20">
                      <Sparkles className="h-5 w-5" />
                    </span>
                    <span className="text-xs text-[#ff6b00] uppercase tracking-widest font-black block mb-1">
                      {language === 'vi' ? 'Hành Động Khuyên Nghị' : 'AI-Prescribed Action'}
                    </span>
                    <p className="text-xs text-neutral-700 dark:text-neutral-300 my-0 leading-relaxed font-semibold">
                      {item.recommendation.reason}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* ──────────────────────────────────────────────────────────
          PANEL 5: CƯỚC BIỂN LOGISTICS
          ────────────────────────────────────────────────────────── */}
      {activeTab === 'freight' && (
        <div className="glass-effect p-6 rounded-2xl border border-neutral-200/50 dark:border-neutral-800/80 shadow-md animate-fade-in space-y-6">
          <div className="border-b border-neutral-100 dark:border-neutral-850 pb-3">
            <h3 className="text-sm font-extrabold text-neutral-900 dark:text-white uppercase tracking-wider my-0 flex items-center gap-2">
              <Ship className="h-4.5 w-4.5 text-[#ff6b00]" />
              {language === 'vi' ? 'Bảng Cước Vận Tải Logistics Theo Tuyến' : 'Ocean Freight Rates Logistics Board'}
            </h3>
          </div>

          {loading ? (
            <div className="py-20 flex justify-center text-slate-400">
              <RefreshCw className="h-8 w-8 animate-spin" />
            </div>
          ) : freightRates.length === 0 ? (
            <p className="text-center text-slate-400 py-10">
              {language === 'vi' ? 'Không tìm thấy thông tin cước.' : 'No freight rates available.'}
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs md:text-sm">
                <thead>
                  <tr className="border-b border-neutral-200 dark:border-neutral-800/80 text-neutral-450 dark:text-neutral-500 font-extrabold uppercase tracking-wider">
                    <th className="pb-3 pl-4">{language === 'vi' ? 'Kho xuất phát' : 'Origin Wh'}</th>
                    <th className="pb-3">{language === 'vi' ? 'Thị Trường Đích' : 'Destination'}</th>
                    <th className="pb-3">{language === 'vi' ? 'Hệ số Freight' : 'BDRY Multiplier'}</th>
                    <th className="pb-3">{language === 'vi' ? 'Ngày Cập Nhật' : 'Last Updated'}</th>
                    <th className="pb-3 text-right pr-4">{language === 'vi' ? 'Cước Quy Đổi (USD/FEU)' : 'Computed Freight (USD/FEU)'}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-neutral-200/50 dark:divide-neutral-800/60">
                  {freightRates.map((rate, idx) => (
                    <tr key={idx} className="text-neutral-700 dark:text-neutral-300 hover:bg-neutral-50/50 dark:hover:bg-neutral-900/30 transition-colors">
                      <td className="py-4 pl-4 font-bold text-neutral-900 dark:text-white flex items-center gap-2">
                        <span className="h-2 w-2 bg-[#ff6b00] rounded-full animate-pulse"></span>
                        {rate.origin_warehouse_code}
                      </td>
                      <td className="py-4 font-bold">{rate.destination_country}</td>
                      <td className="py-4 text-neutral-455 dark:text-neutral-500 font-semibold">{rate.multiplier}</td>
                      <td className="py-4 text-neutral-400">{rate.snapshot_date}</td>
                      <td className="py-4 text-right pr-4 font-serif font-black text-[#ff6b00] text-base">
                        ${formatNumber(rate.computed_rate_usd_per_feu)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* ──────────────────────────────────────────────────────────
          PANEL 6: NGUỒN DỮ LIỆU & PHƯƠNG PHÁP (DATA SOURCES & METHODOLOGY)
          ────────────────────────────────────────────────────────── */}
      {activeTab === 'methodology' && (
        <div className="space-y-6 animate-fade-in">
          {/* Header & Overview */}
          <div className="glass-effect p-6 rounded-2xl border border-neutral-200/50 dark:border-neutral-800/80 shadow-md space-y-4">
            <h3 className="text-lg font-extrabold text-neutral-900 dark:text-white uppercase tracking-wider my-0 flex items-center gap-2">
              <Info className="h-5 w-5 text-[#ff6b00]" />
              {language === 'vi' ? 'Minh Bạch Nguồn Dữ Liệu & Phương Pháp Tính' : 'Data Sources & Calculation Methodology'}
            </h3>
            <p className="text-xs md:text-sm text-neutral-500 dark:text-neutral-400 leading-relaxed my-0 font-medium">
              {language === 'vi'
                ? 'Để đảm bảo tính trung thực và độ tin cậy trong các quyết định mua/bán, hệ thống công khai 100% nguồn gốc dữ liệu đầu vào, tần suất cập nhật, cùng công thức toán học logic được sử dụng.'
                : 'To ensure reliability and trustworthiness in decision making, the system discloses 100% of input data sources, update frequencies, and mathematical logic.'}
            </p>
          </div>

          {/* Real-time Market Snapshot */}
          <div className="glass-effect p-6 rounded-2xl border border-neutral-200/50 dark:border-neutral-800/80 shadow-md space-y-4">
            <div className="flex justify-between items-center border-b border-neutral-150 dark:border-neutral-800/60 pb-3">
              <h4 className="text-sm font-extrabold text-neutral-900 dark:text-white uppercase tracking-wider my-0 flex items-center gap-2">
                <Activity className="h-4.5 w-4.5 text-[#ff6b00]" />
                {language === 'vi' ? 'Dữ Liệu Thị Trường Thực Tế Đang Sử Dụng' : 'Active Real-time Market Snapshot'}
              </h4>
              {marketSnapshot && (
                <span className="text-xs bg-[#ff6b00]/10 text-[#ff6b00] border border-[#ff6b00]/20 font-extrabold px-2.5 py-0.5 rounded">
                  {language === 'vi' ? `Cập cập nhật: ${marketSnapshot.date}` : `Synced Date: ${marketSnapshot.date}`}
                </span>
              )}
            </div>

            {marketSnapshot ? (
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div className="bg-neutral-50/50 dark:bg-neutral-900/40 p-4 rounded-xl border border-neutral-200/20 dark:border-neutral-800/40">
                  <span className="text-xs text-neutral-450 dark:text-neutral-500 font-bold block uppercase tracking-wide">Dầu thô Brent</span>
                  <span className="text-lg font-serif font-black text-neutral-805 dark:text-neutral-200 block mt-1">${formatNumber(marketSnapshot.values.price_brent)} <span className="text-xs font-normal font-sans text-neutral-450">/ bbl</span></span>
                  <span className="text-xs text-neutral-400 block mt-2 leading-tight">Nguồn: {marketSnapshot.sources.price_brent}</span>
                </div>
                <div className="bg-neutral-50/50 dark:bg-neutral-900/40 p-4 rounded-xl border border-neutral-200/20 dark:border-neutral-800/40">
                  <span className="text-xs text-neutral-450 dark:text-neutral-500 font-bold block uppercase tracking-wide">Tỷ giá USD/VND</span>
                  <span className="text-lg font-serif font-black text-neutral-805 dark:text-neutral-200 block mt-1">{formatNumber(marketSnapshot.values.usd_vnd)} <span className="text-xs font-normal font-sans text-neutral-455">VND</span></span>
                  <span className="text-xs text-neutral-400 block mt-2 leading-tight">Nguồn: {marketSnapshot.sources.usd_vnd}</span>
                </div>
                <div className="bg-neutral-50/50 dark:bg-neutral-900/40 p-4 rounded-xl border border-neutral-200/20 dark:border-neutral-800/40">
                  <span className="text-xs text-neutral-450 dark:text-neutral-500 font-bold block uppercase tracking-wide">Giá hạt nhựa PP</span>
                  <span className="text-lg font-serif font-black text-neutral-850 dark:text-neutral-200 block mt-1">${formatNumber(marketSnapshot.values.price_pp)} <span className="text-xs font-normal font-sans text-neutral-450">/ tấn</span></span>
                  <span className="text-xs text-neutral-400 block mt-2 leading-tight">Nguồn: {marketSnapshot.sources.price_pp}</span>
                </div>
                <div className="bg-neutral-50/50 dark:bg-neutral-900/40 p-4 rounded-xl border border-neutral-200/20 dark:border-neutral-800/40">
                  <span className="text-xs text-neutral-455 dark:text-neutral-500 font-bold block uppercase tracking-wide">BDI Freight Index</span>
                  <span className="text-lg font-serif font-black text-neutral-850 dark:text-neutral-200 block mt-1">${formatNumber(marketSnapshot.values.freight_index)} <span className="text-xs font-normal font-sans text-neutral-455">/ FEU</span></span>
                  <span className="text-xs text-neutral-400 block mt-2 leading-tight">Nguồn: {marketSnapshot.sources.freight_index}</span>
                </div>
              </div>
            ) : (
              <p className="text-xs text-neutral-450 text-center py-4">{language === 'vi' ? 'Đang tải snapshot thị trường...' : 'Loading market snapshot...'}</p>
            )}
          </div>

          {/* Logic & Mathematical Disclaimers */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* Logic thresholds */}
            <div className="glass-effect p-6 rounded-2xl border border-neutral-200/50 dark:border-neutral-800/80 shadow-md space-y-4">
              <h4 className="text-sm font-extrabold text-neutral-900 dark:text-white uppercase tracking-wider my-0 flex items-center gap-2 border-b border-neutral-100 dark:border-neutral-800 pb-3">
                <Sliders className="h-4.5 w-4.5 text-[#ff6b00]" />
                {language === 'vi' ? 'Ngưỡng Phân Loại Khuyến Nghị' : 'Recommendation Thresholds & Rules'}
              </h4>
              <div className="space-y-3 text-xs leading-relaxed text-neutral-500 dark:text-neutral-400">
                <div className="p-3 bg-emerald-500/5 rounded-xl border border-emerald-500/10 flex items-start gap-3">
                  <span className="text-xs font-black bg-emerald-500/10 text-emerald-600 border border-emerald-500/20 px-2 py-0.5 rounded">LONG</span>
                  <div>
                    <span className="font-extrabold text-neutral-800 dark:text-neutral-200 block">{language === 'vi' ? 'Khuyến nghị: MUA & TÍCH LŨY (Margin > $50/Tấn)' : 'Action: BUY & ACCUMULATE (Margin > $50/Ton)'}</span>
                    <span className="block mt-0.5">{language === 'vi' ? 'Đề xuất khi giá đích trừ đi chi phí landed cost DDP và chi phí tài chính đem lại lợi nhuận vượt mức kỳ vọng an toàn.' : 'Triggered when target market price minus landed DDP and finance costs exceeds safety margin.'}</span>
                  </div>
                </div>
                <div className="p-3 bg-amber-500/5 rounded-xl border border-amber-500/10 flex items-start gap-3">
                  <span className="text-xs font-black bg-amber-500/10 text-amber-600 border border-amber-500/20 px-2 py-0.5 rounded">HOLD</span>
                  <div>
                    <span className="font-extrabold text-neutral-800 dark:text-neutral-200 block">{language === 'vi' ? 'Khuyến nghị: GIỮ & QUAN SÁT (Margin từ -$20 đến $50/Tấn)' : 'Action: HOLD & OBSERVE (Margin from -$20 to $50/Ton)'}</span>
                    <span className="block mt-0.5">{language === 'vi' ? 'Thị trường cận biên hòa vốn, chưa tối ưu hiệu quả hoặc đang có lực cầu biến động nhẹ.' : 'Marginal performance, near break-even point, or experiencing moderate demand volatility.'}</span>
                  </div>
                </div>
                <div className="p-3 bg-rose-500/5 rounded-xl border border-rose-500/10 flex items-start gap-3">
                  <span className="text-xs font-black bg-rose-500/10 text-rose-600 border border-rose-500/20 px-2 py-0.5 rounded">SHORT</span>
                  <div>
                    <span className="font-extrabold text-neutral-800 dark:text-neutral-200 block">{language === 'vi' ? 'Khuyến nghị: XẢ HÀNG / THU HẸP (Margin < -$20/Tấn)' : 'Action: SELL / LIQUIDATE (Margin < -$20/Ton)'}</span>
                    <span className="block mt-0.5">{language === 'vi' ? 'Chi phí logistics (F), bảo hiểm (I) và thuế nhập khẩu (T) quá cao so với giá đích. Có rủi ro lỗ nặng.' : 'Logistics, insurance, and import tariffs are too high relative to target price. High loss risk.'}</span>
                  </div>
                </div>
              </div>
            </div>

            {/* Disclaimers & Limitations */}
            <div className="glass-effect p-6 rounded-2xl border border-neutral-200/50 dark:border-neutral-800/80 shadow-md space-y-4">
              <h4 className="text-sm font-extrabold text-neutral-900 dark:text-white uppercase tracking-wider my-0 flex items-center gap-2 border-b border-neutral-100 dark:border-neutral-800 pb-3">
                <AlertCircle className="h-4.5 w-4.5 text-[#ff6b00]" />
                {language === 'vi' ? 'Tuyên Bố Miễn Trừ & Hạn Chế' : 'Disclaimers & Limitations'}
              </h4>
              {marketSnapshot ? (
                <div className="space-y-3.5 text-xs text-neutral-450 dark:text-neutral-500 leading-normal font-medium">
                  <div className="flex items-start gap-2.5">
                    <span className="h-1.5 w-1.5 bg-[#ff6b00] rounded-full mt-1.5 shrink-0"></span>
                    <p className="my-0 text-neutral-600 dark:text-neutral-400">
                      <strong>{language === 'vi' ? 'Giá Nhựa DCE Futures: ' : 'DCE Resins Futures: '}</strong>
                      {marketSnapshot.disclaimers.resins}
                    </p>
                  </div>
                  <div className="flex items-start gap-2.5">
                    <span className="h-1.5 w-1.5 bg-[#ff6b00] rounded-full mt-1.5 shrink-0"></span>
                    <p className="my-0 text-neutral-600 dark:text-neutral-400">
                      <strong>{language === 'vi' ? 'Chỉ Chỉ Số Cước Tàu BDRY: ' : 'BDRY Freight Index: '}</strong>
                      {marketSnapshot.disclaimers.freight}
                    </p>
                  </div>
                  <div className="flex items-start gap-2.5">
                    <span className="h-1.5 w-1.5 bg-[#ff6b00] rounded-full mt-1.5 shrink-0"></span>
                    <p className="my-0 text-neutral-600 dark:text-neutral-400">
                      <strong>{language === 'vi' ? 'Nguồn Brent & FRED: ' : 'FRED Oil & Macro: '}</strong>
                      {marketSnapshot.disclaimers.brent}
                    </p>
                  </div>
                </div>
              ) : (
                <p className="text-xs text-neutral-455 text-center py-4">{language === 'vi' ? 'Đang tải thông tin disclaimer...' : 'Loading disclaimers...'}</p>
              )}
            </div>
          </div>
        </div>
      )}

      {/* ──────────────────────────────────────────────────────────
          AI DECISION SUPPORT MODAL (DDP DETAIL & FORECAST ANALYSIS)
          ────────────────────────────────────────────────────────── */}
      {selectedDdpDetail && (() => {
        const { lot, rec } = selectedDdpDetail;
        
        return (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-md animate-fade-in">
            <div className="bg-white dark:bg-neutral-950 rounded-3xl border border-neutral-200 dark:border-neutral-850 shadow-2xl w-full max-w-4xl overflow-hidden flex flex-col max-h-[90vh] relative z-50 animate-scale-up">
              
              {/* Modal Header */}
              <div className="bg-gradient-to-br from-neutral-900 via-neutral-950 to-[#0c0c0c] p-6 text-white border-b border-neutral-800 relative">
                <div className="absolute right-0 top-0 -mr-10 -mt-10 h-40 w-40 rounded-full bg-[#ff6b00]/10 blur-2xl"></div>
                <div className="flex justify-between items-start">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-mono font-black bg-[#ff6b00]/10 text-[#ff802b] px-2.5 py-0.5 rounded border border-[#ff6b00]/20">
                        {lot.lot_number}
                      </span>
                      <span className="text-xs font-mono font-black bg-neutral-800 text-neutral-350 px-2.5 py-0.5 rounded border border-neutral-750">
                        {lot.sku_code}
                      </span>
                    </div>
                    <h2 className="text-xl font-extrabold font-display my-1 text-white">
                      {language === 'vi' ? 'Hệ Thống Trực Quan AI Decision Support' : 'AI Decision Support Dashboard'}
                    </h2>
                    <p className="text-xs text-neutral-450 my-0">
                      {language === 'vi' 
                        ? `Xuất khẩu sang: ${rec.destination_country} | Kho nguồn: ${lot.origin_warehouse_code} | Số lượng: ${lot.quantity_remaining_tons} tấn`
                        : `Export to: ${rec.destination_country} | Origin Wh: ${lot.origin_warehouse_code} | Qty: ${lot.quantity_remaining_tons} Tons`}
                    </p>
                  </div>
                  <button 
                    onClick={() => setSelectedDdpDetail(null)}
                    className="p-2 text-neutral-450 hover:text-white rounded-xl hover:bg-neutral-800/50 transition-colors"
                  >
                    <X className="h-5 w-5" />
                  </button>
                </div>
              </div>

              {/* Modal Body */}
              <div className="p-6 overflow-y-auto space-y-6 flex-1 bg-[#fdfdfd] dark:bg-neutral-950 text-neutral-800 dark:text-neutral-200">
                
                {/* Bento Grid 2 Columns */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  
                  {/* Column Left: DDP Cost Breakdown */}
                  <div className="p-5 rounded-2xl bg-neutral-50/40 dark:bg-neutral-900/20 border border-neutral-200/70 dark:border-neutral-800/50 space-y-4">
                    <h3 className="text-sm font-extrabold uppercase tracking-wider text-[#ff6b00] border-b border-neutral-250 dark:border-neutral-800 pb-2 m-0 flex items-center gap-1.5">
                      <Calculator className="h-4.5 w-4.5" />
                      {language === 'vi' ? 'Phân Rã Chi Phí Landed Cost (DDP)' : 'Landed Cost (DDP) Breakdown'}
                    </h3>

                    <div className="space-y-2.5 text-xs">
                      <div className="flex justify-between items-center py-1 border-b border-neutral-200/30 dark:border-neutral-800/20">
                        <span className="text-neutral-500 font-semibold">{language === 'vi' ? 'Giá vốn FOB gốc (SAP):' : 'Original FOB Cost (SAP):'}</span>
                        <span className="font-extrabold text-neutral-800 dark:text-neutral-200">${formatNumber(rec.fob_cost_usd_per_ton)}</span>
                      </div>
                      <div className="flex justify-between items-center py-1 border-b border-neutral-200/30 dark:border-neutral-800/20">
                        <span className="text-neutral-500 font-semibold">{language === 'vi' ? 'Cước vận chuyển biển (F):' : 'Ocean Freight (F):'}</span>
                        <span className="font-bold text-neutral-700 dark:text-neutral-350">
                          +${formatNumber(rec.ddp - rec.fob_cost_usd_per_ton - 2 - 5 - (rec.tariff_cost_usd_per_ton || 0.0))}
                          <span className="text-[10px] text-neutral-450 font-normal ml-1">[BDRY ETF Proxy]</span>
                        </span>
                      </div>
                      <div className="flex justify-between items-center py-1 border-b border-neutral-200/30 dark:border-neutral-800/20">
                        <span className="text-neutral-500 font-semibold">{language === 'vi' ? 'Bảo hiểm hàng hải (I):' : 'Marine Insurance (I):'}</span>
                        <span className="font-medium text-neutral-600 dark:text-neutral-400">+$2.00 <span className="text-[10px] text-neutral-450 font-normal ml-1">[Fixed]</span></span>
                      </div>
                      <div className="flex justify-between items-center py-1 border-b border-neutral-200/30 dark:border-neutral-800/20">
                        <span className="text-neutral-500 font-semibold">{language === 'vi' ? 'Chi phí nội địa đầu nguồn (Dn):' : 'Domestic Inland Cost (Dn):'}</span>
                        <span className="font-medium text-neutral-600 dark:text-neutral-400">+$5.00 <span className="text-[10px] text-neutral-450 font-normal ml-1">[Fixed]</span></span>
                      </div>
                      <div className="flex justify-between items-center py-1 border-b border-neutral-200/30 dark:border-neutral-800/20">
                        <span className="text-neutral-500 font-semibold">{language === 'vi' ? 'Thuế quan nhập khẩu (T):' : 'Import Tariff (T):'}</span>
                        <span className="font-bold text-neutral-700 dark:text-neutral-350">
                          +${formatNumber(rec.tariff_cost_usd_per_ton || 0.0)} 
                          <span className="text-[10px] text-[#ff6b00] font-bold ml-1">({rec.tariff_pct ? (rec.tariff_pct * 100).toFixed(0) : '0'}%)</span>
                        </span>
                      </div>
                      {rec.financing_cost > 0 && (
                        <div className="flex justify-between items-center py-1 border-b border-neutral-200/30 dark:border-neutral-800/20">
                          <span className="text-neutral-500 font-semibold">{language === 'vi' ? 'Chi phí vốn tài chính:' : 'Financing Capital Cost:'}</span>
                          <span className="font-bold text-[#ff6b00]">+${formatNumber(rec.financing_cost)}</span>
                        </div>
                      )}

                      <div className="flex justify-between items-center py-2 border-t-2 border-neutral-300 dark:border-neutral-800 text-sm font-black mt-2 pt-2 text-neutral-900 dark:text-white">
                        <span>{language === 'vi' ? 'Tổng Landed DDP Cost:' : 'Total Landed DDP Cost:'}</span>
                        <span>${formatNumber(rec.ddp + rec.financing_cost)}</span>
                      </div>

                      <div className="flex justify-between items-center py-2.5 bg-[#ff6b00]/5 dark:bg-[#ff6b00]/10 px-4 rounded-xl border border-[#ff6b00]/15 mt-4">
                        <span className="text-neutral-800 dark:text-neutral-200 font-bold">{language === 'vi' ? 'Giá bán mục tiêu dự kiến:' : 'Expected Target Price:'}</span>
                        <span className="font-serif font-black text-[#ff6b00] text-sm">
                          ${formatNumber(rec.target_price)}
                          <span className="text-[10px] font-sans font-bold text-neutral-450 dark:text-neutral-500 ml-1.5">
                            ({rec.target_price_source === 'customer_bid' ? 'Bids' : rec.target_price_source === 'sales_order' ? 'Orders' : 'DCE'})
                          </span>
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* Column Right: AI Advisor & Prediction */}
                  <div className="space-y-4">
                    
                    {/* Advisory Callout */}
                    <div className="p-5 rounded-2xl bg-neutral-50/40 dark:bg-neutral-900/20 border border-neutral-200/70 dark:border-neutral-800/50 space-y-3.5">
                      <div className="flex justify-between items-center">
                        <span className="text-xs text-neutral-450 font-bold uppercase tracking-wider block">{language === 'vi' ? 'AI Market Recommendation' : 'AI Market Recommendation'}</span>
                        <span className={`text-xs font-black px-3 py-1 rounded-full border shadow-sm ${
                          rec.recommendation === 'LONG'
                            ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20'
                            : rec.recommendation === 'SELL'
                            ? 'bg-emerald-600/10 text-emerald-700 dark:text-emerald-350 border-emerald-600/20'
                            : rec.recommendation === 'HOLD'
                            ? 'bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20'
                            : 'bg-rose-500/10 text-rose-600 dark:text-rose-400 border-rose-500/20'
                        }`}>
                          {rec.recommendation}
                        </span>
                      </div>

                      <div className="flex items-baseline justify-between bg-neutral-50 dark:bg-neutral-900/30 p-3 rounded-xl border border-neutral-200/50 dark:border-neutral-800/50">
                        <span className="text-xs text-neutral-450 dark:text-neutral-500 font-bold">{language === 'vi' ? 'Biên lợi nhuận ròng:' : 'Net Export Margin:'}</span>
                        <span className={`text-xl font-serif font-black ${rec.margin >= 0 ? 'text-emerald-500' : 'text-rose-500'}`}>
                          {rec.margin >= 0 ? '+' : ''}{formatNumber(rec.margin)} USD <span className="text-xs font-semibold text-neutral-400 font-sans">/ tấn</span>
                        </span>
                      </div>

                      <div className="bg-[#ff6b00]/5 dark:bg-[#ff6b00]/10 p-3.5 rounded-xl border border-[#ff6b00]/15 text-xs leading-relaxed text-neutral-700 dark:text-neutral-300 font-semibold space-y-2">
                        <div className="flex items-center gap-1.5 text-[#ff6b00] font-black uppercase text-[10px]">
                          <BrainCircuit className="h-4.5 w-4.5 animate-pulse" />
                          <span>{language === 'vi' ? 'Cố vấn Quyết định AI (Forecast & Advisory):' : 'AI Forecast & Advisory:'}</span>
                        </div>
                        <p className="m-0 leading-relaxed pt-1.5 border-t border-[#ff6b00]/10">
                          {rec.rationale}
                        </p>
                      </div>
                    </div>

                    {/* AI Predict Metrics - Đã tối ưu hóa bố cục lưới để tránh chồng chéo chữ */}
                    <div className="p-5 rounded-2xl bg-neutral-50/40 dark:bg-neutral-900/20 border border-neutral-200/70 dark:border-neutral-800/50 space-y-4">
                      <div className="flex justify-between items-center text-xs text-neutral-450 font-bold uppercase tracking-wider pb-1 border-b border-neutral-200/30">
                        <span>{language === 'vi' ? 'Phân tích Độ nhạy & Độ tin cậy' : 'Sensitivity & Confidence Analysis'}</span>
                        <span className="text-[#ff6b00]">{language === 'vi' ? 'Kiểm định 95% CI' : '95% Confidence Bounds'}</span>
                      </div>

                      <div className="space-y-3 text-xs">
                        <div className="grid grid-cols-12 items-center border-b border-neutral-200/20 dark:border-neutral-800/10 pb-2 gap-2">
                          <span className="col-span-7 text-neutral-500 text-left font-semibold">{language === 'vi' ? 'Biên dao động margin khả thi:' : 'Possible margin range:'}</span>
                          <span className="col-span-5 font-bold text-right text-neutral-850 dark:text-neutral-200">
                            ${formatNumber(rec.margin_ci[0])} đến ${formatNumber(rec.margin_ci[1])} USD
                          </span>
                        </div>
                        {rec.sensitivity && (
                          <>
                            <div className="grid grid-cols-12 items-center border-b border-neutral-200/20 dark:border-neutral-800/10 pb-2 gap-2">
                              <span className="col-span-7 text-neutral-500 text-left font-semibold">{language === 'vi' ? 'Tác động khi cước tàu +10% (F):' : 'Freight sensitivity (+10%):'}</span>
                              <span className="col-span-5 font-bold text-right text-rose-500">
                                {formatNumber(rec.sensitivity.freight_plus_10_pct)} USD/tấn
                              </span>
                            </div>
                            <div className="grid grid-cols-12 items-center pb-1 gap-2">
                              <span className="col-span-7 text-neutral-500 text-left font-semibold">{language === 'vi' ? 'Tác động khi thuế quan +10% (T):' : 'Tariff sensitivity (+10%):'}</span>
                              <span className="col-span-5 font-bold text-right text-rose-500">
                                {formatNumber(rec.sensitivity.tariff_plus_10_pct)} USD/tấn
                              </span>
                            </div>
                          </>
                        )}
                      </div>
                    </div>

                    {/* Chatbot Mini kết nối LLM hỏi thêm */}
                    <DdpChatbotMini lot={lot} rec={rec} language={language} />

                  </div>

                </div>

              </div>

              {/* Modal Footer */}
              <div className="bg-neutral-50 dark:bg-neutral-900/60 p-4 border-t border-neutral-200 dark:border-neutral-850 flex justify-end gap-2.5">
                <button
                  onClick={() => setSelectedDdpDetail(null)}
                  className="px-6 py-2.5 bg-neutral-900 hover:bg-neutral-800 dark:bg-[#f5f4f2] dark:hover:bg-white text-white dark:text-neutral-950 text-xs font-bold rounded-xl transition-all active:scale-95 shadow-md shadow-neutral-950/10"
                >
                  {language === 'vi' ? 'Đóng phân tích' : 'Close Analysis'}
                </button>
              </div>

            </div>
          </div>
        );
      })()}

    </div>
  );
}
