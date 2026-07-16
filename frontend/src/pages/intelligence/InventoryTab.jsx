import React, { useState, useEffect, useMemo } from 'react';
import {
  Box, RefreshCw, AlertTriangle, MapPin, Info, Clock, TrendingUp, TrendingDown, Sparkles, CheckCircle2, HelpCircle, DollarSign, Package, ArrowUpRight
} from 'lucide-react';
import { marketIntelligenceService, forecastService } from '../../services/api';
import EvidenceTrail, { ReasoningRenderer } from '../../components/EvidenceTrail';

/**
 * Nhãn tiếng Việt cho từng hành động AI trong module Tồn Kho.
 * Logic này ĐÃ ĐƯỢC chuyển từ "Tình Báo Thị Trường" → về đúng tab Tồn Kho,
 * vì các quyết định SELL_NOW / HOLD_NOW / REPLENISH_NOW là quyết định vận hành kho hàng.
 */
const ACTION_META = {
  SELL_NOW: {
    vi: 'Bán ngay',
    en: 'Sell Now',
    icon: TrendingUp,
    badge: 'bg-emerald-500 text-white border-emerald-600 shadow-sm shadow-emerald-500/25',
    tooltip: {
      vi: 'Giá dự báo tăng, tồn kho đủ bán. Khuyến nghị bán ngay để khóa biên lợi nhuận cao.',
      en: 'Forecast price rising, stock sufficient. Recommend selling now to lock in high margins.',
    },
  },
  HOLD_NOW: {
    vi: 'Giữ hàng',
    en: 'Hold',
    icon: Clock,
    badge: 'bg-amber-500 text-white border-amber-600 shadow-sm shadow-amber-500/25',
    tooltip: {
      vi: 'Thị trường chưa rõ ràng hoặc tín hiệu còn yếu. Giữ hàng chờ thời điểm tốt hơn.',
      en: 'Market unclear or signals weak. Hold stock waiting for better timing.',
    },
  },
  HOLD_WINDOW: {
    vi: 'Giữ trong cửa sổ',
    en: 'Hold in Window',
    icon: Clock,
    badge: 'bg-amber-500 text-white border-amber-600 shadow-sm shadow-amber-500/25',
    tooltip: {
      vi: 'Giá dự báo tăng nhẹ nhưng chưa đủ mạnh. Giữ hàng và bán trong cửa sổ thời gian tối ưu.',
      en: 'Forecast price rising slightly but not strong enough. Hold and sell within optimal window.',
    },
  },
  REPLENISH_NOW: {
    vi: 'Nhập thêm',
    en: 'Replenish Now',
    icon: AlertTriangle,
    badge: 'bg-rose-500 text-white border-rose-600 shadow-sm shadow-rose-500/25',
    tooltip: {
      vi: 'Tồn kho thấp hơn ngưỡng an toàn. Cần nhập thêm hàng ngay để tránh hết hàng.',
      en: 'Stock below safety threshold. Need to replenish immediately to avoid stockout.',
    },
  },
  MONITOR: {
    vi: 'Theo dõi',
    en: 'Monitor',
    icon: Info,
    badge: 'bg-slate-500 text-white border-slate-600',
    tooltip: {
      vi: 'Tồn kho ổn định, không cần hành động ngay. Tiếp tục theo dõi thị trường.',
      en: 'Stock stable, no immediate action needed. Continue monitoring market.',
    },
  },
};

function getActionKey(action) {
  if (!action) return 'MONITOR';
  if (action === 'SELL_NOW' || action === 'HOLD_NOW') return action;
  if (action.startsWith('HOLD_')) return 'HOLD_WINDOW';
  if (action === 'REPLENISH_NOW') return 'REPLENISH_NOW';
  return 'MONITOR';
}

/**
 * Trình bày một thẻ "Tín hiệu AI" kèm % tăng/giảm giá dự báo 30 ngày.
 * Số % được lấy từ `forecastService.getForecast()` qua API /forecast/predict.
 */
function AiSignalCard({ commodity, language, changePct, direction, currentPrice, targetPrice }) {
  const isUp = changePct >= 0;
  const ArrowIcon = isUp ? TrendingUp : TrendingDown;
  const tone = isUp
    ? 'border-emerald-500/30 bg-gradient-to-br from-emerald-500/10 via-emerald-500/5 to-transparent'
    : 'border-rose-500/30 bg-gradient-to-br from-rose-500/10 via-rose-500/5 to-transparent';
  const labelColor = isUp ? 'text-emerald-600' : 'text-rose-600';
  const arrowColor = isUp ? 'text-emerald-500' : 'text-rose-500';

  const formattedPct = changePct == null
    ? '–'
    : `${isUp ? '+' : ''}${changePct.toFixed(2)}%`;
  const formattedDirection = direction === 'up'
    ? (language === 'vi' ? 'Tăng giá' : 'Bullish')
    : direction === 'down'
      ? (language === 'vi' ? 'Giảm giá' : 'Bearish')
      : (language === 'vi' ? 'Đi ngang' : 'Stable');

  return (
    <div className={`p-3.5 rounded-xl border ${tone} flex flex-col gap-1.5`}>
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5">
          <div className={`p-1 rounded-md ${isUp ? 'bg-emerald-500/15' : 'bg-rose-500/15'}`}>
            <ArrowIcon className={`h-3.5 w-3.5 ${arrowColor}`} />
          </div>
          <span className={`text-[10px] font-black uppercase tracking-widest ${labelColor}`}>
            {language === 'vi' ? 'Tín hiệu AI' : 'AI Signal'}
          </span>
        </div>
        <span className="text-[9px] text-slate-400 font-semibold uppercase tracking-widest">
          30d · {commodity.toUpperCase()}
        </span>
      </div>
      <div className="flex items-baseline gap-2">
        <span className={`text-2xl font-serif font-black leading-none ${labelColor}`}>
          {formattedPct}
        </span>
        <span className="text-[11px] font-bold text-slate-500">
          {formattedDirection}
        </span>
      </div>
      {currentPrice && targetPrice && (
        <div className="text-[10px] text-slate-500 font-semibold">
          {language === 'vi' ? 'Hiện tại' : 'Spot'}:{' '}
          <span className="text-slate-700">${currentPrice.toFixed(2)}</span>
          {' → '}{language === 'vi' ? 'Dự báo 30d' : '30d target'}:{' '}
          <span className={`${labelColor}`}>${targetPrice.toFixed(2)}</span>
        </div>
      )}
      {!changePct && changePct !== 0 && (
        <div className="text-[10px] text-slate-400 italic">
          {language === 'vi' ? 'Đang tính toán tín hiệu...' : 'Computing signal...'}
        </div>
      )}
    </div>
  );
}

export default function InventoryTab({ language = 'vi' }) {
  const [inventoryRecs, setInventoryRecs] = useState([]);
  const [safetyThreshold, setSafetyThreshold] = useState(200.0);
  const [loading, setLoading] = useState(false);
  const [aiSignals, setAiSignals] = useState({}); // sku_code -> { changePct, direction, currentPrice, targetPrice }

  const fetchInv = async () => {
    setLoading(true);
    try {
      const data = await marketIntelligenceService.getInventoryRecommendations('', '', safetyThreshold);
      setInventoryRecs(data);
    } catch (err) { console.error(err); }
    setLoading(false);
  };

  useEffect(() => {
    fetchInv();
  }, [safetyThreshold]);

  /**
   * Tải tín hiệu AI riêng cho từng commodity xuất hiện trong tồn kho.
   * Sử dụng ensemble forecast chính là nguồn số liệu % tăng giá cụ thể
   * (đã được tính bởi backend ở module forecast).
   */
  useEffect(() => {
    if (!inventoryRecs.length) return;
    const commodities = Array.from(new Set(inventoryRecs.map((it) => (it.commodity || '').toLowerCase()).filter(Boolean)));
    let cancelled = false;
    (async () => {
      const next = {};
      for (const c of commodities) {
        try {
          const fc = await forecastService.getForecast(c, language);
          const formatted = fc?.forecast || [];
          if (!formatted.length) continue;
          const first = formatted[0]?.base;
          const last = formatted[formatted.length - 1]?.base;
          if (!first || !last) continue;
          const changePct = ((last - first) / first) * 100;
          const direction = changePct > 0.5 ? 'up' : changePct < -0.5 ? 'down' : 'flat';
          next[c] = {
            changePct,
            direction,
            currentPrice: first,
            targetPrice: last,
          };
        } catch (e) {
          // ignore individual failures
        }
      }
      if (!cancelled) setAiSignals(next);
    })();
    return () => { cancelled = true; };
  }, [inventoryRecs, language]);

  const grouped = useMemo(() => {
    const map = new Map();
    for (const item of inventoryRecs) {
      const commodity = (item.commodity || 'khác').toLowerCase();
      if (!map.has(commodity)) map.set(commodity, []);
      map.get(commodity).push(item);
    }
    return map;
  }, [inventoryRecs]);

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header with Info Tooltip */}
      <div className="glass-effect p-5 rounded-xl border border-neutral-200/50 dark:border-neutral-800/80">
        <div className="flex items-center justify-between gap-4 mb-3">
          <div className="flex items-center gap-2 text-neutral-900 dark:text-white font-extrabold text-sm tracking-wide">
            <Box className="h-4.5 w-4.5 text-indigo-500" />
            {language === 'vi' ? 'CẤU HÌNH SAFETY STOCK' : 'SAFETY STOCK CALIBRATION'}
          </div>
          <div className="relative group">
            <HelpCircle className="h-4 w-4 text-slate-400 cursor-help" />
            <div className="absolute right-0 top-6 w-64 p-3 bg-white dark:bg-slate-800 rounded-xl shadow-lg border border-slate-200 dark:border-slate-700 opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all z-50 text-xs">
              <p className="font-bold text-slate-800 dark:text-white mb-2">
                {language === 'vi' ? 'Căn cứ đề xuất:' : 'Recommendation basis:'}
              </p>
              <ul className="space-y-1.5 text-slate-600 dark:text-slate-300">
                <li>• <span className="font-semibold">{language === 'vi' ? 'Tồn kho vs ngưỡng:' : 'Stock vs threshold'}</span> {language === 'vi' ? 'đủ bán khi tồn ≥ ngưỡng' : 'sell when stock ≥ threshold'}</li>
                <li>• <span className="font-semibold">{language === 'vi' ? 'Biên lợi nhuận:' : 'Margin'}</span> {language === 'vi' ? '≥50 USD/tấn thì khuyến nghị bán' : '≥50 USD/ton triggers sell'}</li>
                <li>• <span className="font-semibold">{language === 'vi' ? 'Dự báo 30 ngày:' : '30-day forecast'}</span> {language === 'vi' ? 'xu hướng giá từ AI' : 'AI price trend signal'}</li>
                <li>• <span className="font-semibold">{language === 'vi' ? 'Độ tin cậy:' : 'Confidence'}</span> {language === 'vi' ? 'mức chắc chắn của AI' : 'AI certainty level'}</li>
              </ul>
            </div>
          </div>
        </div>
        <div className="flex items-center gap-3 w-full md:w-auto">
          <label className="text-xs font-semibold text-neutral-500 dark:text-neutral-400">
            {language === 'vi' ? 'Ngưỡng an toàn (Tấn):' : 'Safety stock limit (Tons):'}
          </label>
          <input
            type="number"
            value={safetyThreshold}
            onChange={(e) => setSafetyThreshold(parseFloat(e.target.value) || 200.0)}
            className="w-24 px-3 py-1.5 bg-white dark:bg-slate-900 border border-neutral-200 dark:border-neutral-800 rounded-xl text-xs font-extrabold text-center focus:outline-none focus:border-indigo-500"
          />
        </div>
      </div>

      {loading ? (
        <div className="py-20 flex justify-center text-slate-400">
          <RefreshCw className="h-8 w-8 animate-spin" />
        </div>
      ) : inventoryRecs.length === 0 ? (
        <p className="text-center text-slate-400 py-10">
          {language === 'vi' ? 'Không có dữ liệu tồn kho' : 'No inventory records found.'}
        </p>
      ) : (
        <div className="space-y-8">
          {Array.from(grouped.entries()).map(([commodity, items]) => {
            const aiSignal = aiSignals[commodity];
            return (
              <section key={commodity} className="space-y-4">
                <header className="flex items-center justify-between gap-3 border-b border-neutral-200/60 pb-2">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-mono font-black bg-slate-900 text-white px-2.5 py-0.5 rounded">
                      {commodity.toUpperCase()}
                    </span>
                    <span className="text-xs text-neutral-500 font-semibold">
                      {language === 'vi'
                        ? `Phần tồn kho · ${items.length} SKU`
                        : `Inventory section · ${items.length} SKUs`}
                    </span>
                  </div>
                  <span className="text-[10px] uppercase tracking-widest text-indigo-500 font-black">
                    {language === 'vi' ? 'Quyết định AI thuộc phần Tồn Kho' : 'AI actions belong to Inventory'}
                  </span>
                </header>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  {items.map((item, idx) => {
                    const timing = item.timing || {};
                    const window = Array.isArray(timing.recommended_window_days) ? timing.recommended_window_days : [0, 14];
                    const actionKey = getActionKey(timing.timing_action);
                    const meta = ACTION_META[actionKey];
                    const ActionIcon = meta.icon;
                    const stockDiff = (item.current_stock || 0) - (item.safety_stock || 0);

                    return (
                      <div
                        key={`${commodity}-${idx}`}
                        className="glass-effect rounded-2xl p-6 border border-neutral-200/50 dark:border-neutral-800/55 flex flex-col gap-5 hover:shadow-md transition-all duration-300 relative overflow-hidden group"
                      >
                        <div
                          className={`absolute top-0 left-0 right-0 h-1.5 ${
                            item.status === 'SELL' ? 'bg-emerald-500'
                              : item.status === 'HOLD' ? 'bg-amber-500'
                                : item.status === 'REPLENISH' ? 'bg-rose-500'
                                  : 'bg-slate-400'
                          }`}
                        />

                        {/* HEADER: SKU */}
                        <div className="flex items-start justify-between gap-3">
                          <div className="space-y-1">
                            <h4 className="text-base font-extrabold text-neutral-900 dark:text-white my-0">
                              {item.sku_code}
                            </h4>
                            <span className="text-neutral-500 text-xs flex items-center gap-1.5 mt-0.5 font-medium">
                              <MapPin className="h-3.5 w-3.5" />
                              {item.warehouse_name} ({item.warehouse_code})
                            </span>
                          </div>
                        </div>

                        {/* AI TIMING ACTION - Recommendation Box */}
                        <div
                          className={`rounded-2xl px-4 py-3 border ${meta.badge} flex items-start gap-3`}
                        >
                          <div className="p-1.5 rounded-lg bg-white/20 shrink-0">
                            <ActionIcon className="h-4 w-4 text-white" />
                          </div>
                          <div className="flex-1 space-y-1">
                            <div className="flex items-center gap-2">
                              <span className="text-xs font-black uppercase tracking-widest text-white/85">
                                {language === 'vi' ? 'Khuyến nghị AI' : 'AI Recommendation'}
                              </span>
                              <span className="text-[10px] text-white/70 bg-white/15 rounded px-1.5 py-0.5 font-bold">
                                {timing.timing_action || 'MONITOR'}
                              </span>
                            </div>
                            <h5 className="text-sm font-black text-white tracking-wide">
                              {language === 'vi' ? meta.vi : meta.en}
                            </h5>
                            <p className="text-[11px] text-white/90 leading-snug font-medium">
                              {item.recommendation?.reason || meta.tooltip?.[language] || ''}
                            </p>
                          </div>
                        </div>

                        {/* Quick Stats - Simplified */}
                        <div className="grid grid-cols-3 gap-3">
                          <div className="p-3 bg-neutral-50/50 dark:bg-neutral-900/40 rounded-xl text-center border border-neutral-200/20 dark:border-neutral-800/40">
                            <div className="flex items-center justify-center gap-1 mb-1">
                              <Package className="h-3 w-3 text-slate-400" />
                              <span className="text-[10px] text-neutral-500 font-bold uppercase tracking-wider">
                                {language === 'vi' ? 'Tồn kho' : 'Stock'}
                              </span>
                            </div>
                            <span className={`text-lg font-serif font-black block ${(item.current_stock || 0) >= (item.safety_stock || 0) ? 'text-emerald-600' : 'text-rose-600'}`}>
                              {item.current_stock}
                            </span>
                            <span className="text-[10px] text-slate-400">Tấn</span>
                          </div>
                          <div className="p-3 bg-neutral-50/50 dark:bg-neutral-900/40 rounded-xl text-center border border-neutral-200/20 dark:border-neutral-800/40">
                            <div className="flex items-center justify-center gap-1 mb-1">
                              <DollarSign className="h-3 w-3 text-slate-400" />
                              <span className="text-[10px] text-neutral-500 font-bold uppercase tracking-wider">
                                {language === 'vi' ? 'Biên' : 'Margin'}
                              </span>
                            </div>
                            <span className="text-lg font-serif font-black text-neutral-700 dark:text-neutral-200 block">
                              {aiSignal?.changePct != null ? `${aiSignal.changePct >= 0 ? '+' : ''}${aiSignal.changePct.toFixed(1)}%` : '–'}
                            </span>
                            <span className="text-[10px] text-slate-400">30d</span>
                          </div>
                          <div className="p-3 bg-neutral-50/50 dark:bg-neutral-900/40 rounded-xl text-center border border-neutral-200/20 dark:border-neutral-800/40">
                            <div className="flex items-center justify-center gap-1 mb-1">
                              <ArrowUpRight className="h-3 w-3 text-slate-400" />
                              <span className="text-[10px] text-neutral-500 font-bold uppercase tracking-wider">
                                {language === 'vi' ? 'Hành động' : 'Action'}
                              </span>
                            </div>
                            <span className={`text-lg font-black block ${item.status === 'SELL' ? 'text-emerald-600' : item.status === 'HOLD' ? 'text-amber-600' : item.status === 'REPLENISH' ? 'text-rose-600' : 'text-slate-600'}`}>
                              {item.status === 'SELL' ? (language === 'vi' ? 'Bán' : 'Sell') : item.status === 'HOLD' ? (language === 'vi' ? 'Giữ' : 'Hold') : item.status === 'REPLENISH' ? (language === 'vi' ? 'Nhập' : 'Buy') : (language === 'vi' ? 'Theo dõi' : 'Monitor')}
                            </span>
                            <span className="text-[10px] text-slate-400">{timing.confidence ? `${Math.round(timing.confidence * 100)}%` : ''}</span>
                          </div>
                        </div>

                        {/* AI derivation / methodology */}
                        <div className="p-3 rounded-xl border border-indigo-500/15 bg-indigo-500/5 dark:bg-indigo-500/10 flex items-start gap-2.5">
                          <Sparkles className="h-3.5 w-3.5 text-indigo-500 mt-0.5 shrink-0" />
                          <div className="flex-1">
                            <span className="text-[10px] font-black text-indigo-600 dark:text-indigo-300 uppercase tracking-wider block">
                              {language === 'vi' ? 'Căn cứ quyết định AI' : 'AI Reasoning Basis'}
                            </span>
                            {timing.rationale && (
                              <div className="mt-1">
                                <ReasoningRenderer content={timing.rationale} language={language} />
                              </div>
                            )}
                          </div>
                        </div>

                        <EvidenceTrail bundle={timing.evidence} language={language} />

                        {/* Window hint */}
                        <div className="flex items-center gap-2 text-[10px] text-slate-500 border-t border-neutral-200/40 pt-3">
                          <Clock className="h-3 w-3 text-slate-400" />
                          <span className="font-bold uppercase tracking-widest">
                            {language === 'vi' ? 'Thời điểm tốt nhất' : 'Best Timing'}
                          </span>
                          <span className="font-bold text-slate-700">
                            {language === 'vi'
                              ? `Ngày ${window[0]} → ${window[1]}`
                              : `Day ${window[0]} → ${window[1]}`}
                          </span>
                          {timing.confidence && (
                            <>
                              <span className="text-slate-300">·</span>
                              <span className="font-bold text-indigo-500">
                                {Math.round(timing.confidence * 100)}%
                                {language === 'vi' ? ' độ tin cậy' : ' confidence'}
                              </span>
                            </>
                          )}
                        </div>

                        {item.has_demand_surge_signal && (
                          <div className="p-3 bg-amber-50 border border-amber-200 rounded-xl flex items-start gap-2.5">
                            <TrendingUp className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />
                            <div className="flex-1">
                              <span className="text-xs font-extrabold text-amber-700 block tracking-wide">
                                {language === 'vi' ? 'TÍN HIỆU CẦU TĂNG ĐỘT BIẾN' : 'DEMAND SURGE SIGNAL DETECTED'}
                              </span>
                              <div className="mt-1.5 space-y-1.5">
                                {(() => {
                                  const stockStatus = stockDiff > 0
                                    ? (language === 'vi' ? `Dư ${stockDiff.toFixed(0)}T` : `+${stockDiff.toFixed(0)}T`)
                                    : stockDiff < 0
                                      ? (language === 'vi' ? `Thiếu ${Math.abs(stockDiff).toFixed(0)}T` : `-${Math.abs(stockDiff).toFixed(0)}T`)
                                      : (language === 'vi' ? 'Bằng ngưỡng' : 'At threshold');
                                  return (
                                    <>
                                      <div className="flex items-center gap-2 text-[11px] text-amber-800">
                                        <Package className="h-3 w-3" />
                                        <span>{language === 'vi' ? 'Tồn kho:' : 'Stock:'}</span>
                                        <strong>{(item.current_stock || 0).toFixed(0)}T</strong>
                                        <span className="text-amber-600">({stockStatus})</span>
                                      </div>
                                      <div className="flex items-center gap-2 text-[11px] text-amber-800">
                                        <DollarSign className="h-3 w-3" />
                                        <span>{language === 'vi' ? 'Ngưỡng an toàn:' : 'Safety threshold:'}</span>
                                        <strong>{(item.safety_stock || 0).toFixed(0)}T</strong>
                                      </div>
                                      <div className="flex items-center gap-2 text-[11px] text-amber-800">
                                        <AlertTriangle className="h-3 w-3" />
                                        <span>{language === 'vi' ? 'Nhu cầu ngắn hạn:' : 'Short-term demand:'}</span>
                                        <strong>{(item.short_term_demand || 0).toFixed(0)}T</strong>
                                      </div>
                                    </>
                                  );
                                })()}
                              </div>
                              <p className="text-[10px] text-amber-700 leading-relaxed mt-2 font-medium">
                                {aiSignal?.direction === 'up'
                                  ? (language === 'vi'
                                    ? `AI dự báo giá tăng ${aiSignal?.changePct?.toFixed(1)}% trong 30 ngày. `
                                      + `Với tồn kho ${stockDiff > 0 ? 'dư' : stockDiff < 0 ? 'thiếu' : 'bằng'} ngưỡng, khuyến nghị GIỮ để chờ giá đạt đỉnh.`
                                    : `AI forecasts price up ${aiSignal?.changePct?.toFixed(1)}% in 30 days. `
                                      + `With stock ${stockDiff > 0 ? 'excess' : stockDiff < 0 ? 'below' : 'at'} threshold, recommend HOLD to capture peak prices.`)
                                  : (language === 'vi'
                                    ? 'Tin tức thị trường hỗ trợ cầu tăng. Theo dõi để xác nhận xu hướng.'
                                    : 'Market news supports demand increase. Monitor to confirm trend.')}
                              </p>
                            </div>
                          </div>
                        )}

                        <div className="p-3 bg-indigo-500/5 dark:bg-indigo-500/10 border border-indigo-500/15 dark:border-indigo-500/10 rounded-xl flex items-start gap-2.5">
                          <CheckCircle2 className="h-4 w-4 text-indigo-500 mt-0.5 shrink-0" />
                          <div>
                            <span className="text-xs text-indigo-500 uppercase tracking-widest font-black block mb-0.5">
                              {language === 'vi' ? 'Hành động khuyến nghị' : 'Recommended Action'}
                            </span>
                            <p className="text-xs text-neutral-700 dark:text-neutral-300 my-0 leading-relaxed font-semibold">
                              {item.recommendation?.reason || (language === 'vi' ? 'Đang xử lý...' : 'Processing...')}
                            </p>
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </section>
            );
          })}
        </div>
      )}
    </div>
  );
}
