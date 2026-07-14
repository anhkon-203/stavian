import React, { useState, useEffect } from 'react';
import { Box, RefreshCw, AlertTriangle, MapPin, Info, Clock } from 'lucide-react';
import { marketIntelligenceService } from '../../services/api';

export default function InventoryTab({ language = 'vi' }) {
  const [inventoryRecs, setInventoryRecs] = useState([]);
  const [safetyThreshold, setSafetyThreshold] = useState(200.0);
  const [loading, setLoading] = useState(false);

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

  const timingBadge = (action) => {
    const label = action || 'MONITOR';
    const color =
      label.includes('SELL_NOW')
        ? 'bg-emerald-500/10 text-emerald-600 border-emerald-500/20'
        : label.includes('REPLENISH_NOW')
          ? 'bg-rose-500/10 text-rose-600 border-rose-500/20'
          : label.includes('HOLD_')
            ? 'bg-amber-500/10 text-amber-600 border-amber-500/20'
            : 'bg-slate-500/10 text-slate-600 border-slate-500/20';
    return <span className={`text-[10px] font-black px-2.5 py-1 rounded border ${color}`}>{label}</span>;
  };

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="glass-effect p-5 rounded-xl border border-neutral-200/50 dark:border-neutral-800/80 flex flex-col md:flex-row gap-4 items-start md:items-center justify-between">
        <div className="flex items-center gap-2 text-neutral-900 dark:text-white font-extrabold text-sm tracking-wide">
          <Box className="h-4.5 w-4.5 text-indigo-500" />
          {language === 'vi' ? 'CẤU HÌNH SAFETY STOCK' : 'SAFETY STOCK CALIBRATION'}
        </div>
        <div className="flex items-center gap-3 w-full md:w-auto justify-end">
          <label className="text-xs font-semibold text-neutral-500 dark:text-neutral-400">{language === 'vi' ? 'Ngưỡng an toàn (Tấn):' : 'Safety stock limit (Tons):'}</label>
          <input type="number" value={safetyThreshold} onChange={(e) => setSafetyThreshold(parseFloat(e.target.value) || 200.0)} className="w-24 px-3 py-1.5 bg-white dark:bg-slate-900 border border-neutral-200 dark:border-neutral-800 rounded-xl text-xs font-extrabold text-center focus:outline-none focus:border-indigo-500" />
        </div>
      </div>

      {loading ? (
        <div className="py-20 flex justify-center text-slate-400"><RefreshCw className="h-8 w-8 animate-spin" /></div>
      ) : inventoryRecs.length === 0 ? (
        <p className="text-center text-slate-400 py-10">{language === 'vi' ? 'Không có dữ liệu tồn kho' : 'No inventory records found.'}</p>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {inventoryRecs.map((item, idx) => {
            const timing = item.timing || {};
            const window = Array.isArray(timing.recommended_window_days) ? timing.recommended_window_days : [0, 14];
            return (
              <div key={idx} className="glass-effect rounded-2xl p-6 border border-neutral-200/50 dark:border-neutral-800/55 flex flex-col justify-between gap-5 hover:shadow-md transition-all duration-300 relative overflow-hidden group">
                <div className={`absolute top-0 left-0 right-0 h-1.5 ${item.status === 'SELL' ? 'bg-emerald-500' : item.status === 'HOLD' ? 'bg-amber-500' : 'bg-rose-500'}`}></div>
                <div className="space-y-4">
                  <div className="flex items-center justify-between border-b border-neutral-100 dark:border-neutral-800/60 pb-3">
                    <div>
                      <h4 className="text-base font-extrabold text-neutral-900 dark:text-white my-0">{item.sku_code}</h4>
                      <span className="text-neutral-500 dark:text-neutral-500 text-xs flex items-center gap-1.5 mt-0.5 font-medium"><MapPin className="h-3.5 w-3.5" />{item.warehouse_name} ({item.warehouse_code})</span>
                    </div>
                    <div className="flex items-center gap-2">
                      {timingBadge(timing.timing_action)}
                      <span className={`text-xs font-black px-2.5 py-1 rounded border shadow-sm ${
                        item.status === 'SELL' ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20'
                          : item.status === 'HOLD' ? 'bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20'
                          : item.status === 'REPLENISH' ? 'bg-rose-500/10 text-rose-600 dark:text-rose-400 border-rose-500/20'
                          : 'bg-neutral-200 dark:bg-neutral-800 text-neutral-500 border-neutral-300'
                      }`}>{item.status}</span>
                    </div>
                  </div>
                  <div className="grid grid-cols-3 gap-3">
                    <div className="p-3 bg-neutral-50/50 dark:bg-neutral-900/40 rounded-xl text-center border border-neutral-200/20 dark:border-neutral-800/40">
                      <span className="text-xs text-neutral-500 font-bold uppercase tracking-wider block">{language === 'vi' ? 'Tồn Kho Thực' : 'Actual Stock'}</span>
                      <span className="text-base font-serif font-black text-neutral-800 dark:text-neutral-200 block mt-1">{item.current_stock} T</span>
                    </div>
                    <div className="p-3 bg-neutral-50/50 dark:bg-neutral-900/40 rounded-xl text-center border border-neutral-200/20 dark:border-neutral-800/40">
                      <span className="text-xs text-neutral-500 font-bold uppercase tracking-wider block">{language === 'vi' ? 'Ngưỡng An Toàn' : 'Safety Stock'}</span>
                      <span className="text-base font-serif font-black text-neutral-500 dark:text-neutral-400 block mt-1">{item.safety_stock} T</span>
                      {item.statistical_safety_stock && <span className="text-xs text-indigo-500 font-bold block mt-1.5 pt-1 border-t border-neutral-200/20 dark:border-neutral-800/20">{language === 'vi' ? `Thống kê: ${item.statistical_safety_stock}T` : `Stat SS: ${item.statistical_safety_stock}T`}</span>}
                    </div>
                    <div className="p-3 bg-neutral-50/50 dark:bg-neutral-900/40 rounded-xl text-center border border-neutral-200/20 dark:border-neutral-800/40">
                      <span className="text-xs text-neutral-500 font-bold uppercase tracking-wider block">{language === 'vi' ? 'Cầu Ngắn Hạn' : 'Open Bids'}</span>
                      <span className="text-base font-serif font-black text-neutral-500 dark:text-neutral-400 block mt-1">{item.short_term_demand} T</span>
                    </div>
                  </div>
                  <div className="p-3 rounded-xl border border-indigo-500/15 bg-indigo-500/5 dark:bg-indigo-500/10">
                    <div className="flex items-center gap-2 mb-1.5">
                      <Clock className="h-3.5 w-3.5 text-indigo-500" />
                      <span className="text-[10px] font-black text-indigo-600 dark:text-indigo-300 uppercase tracking-wider">{language === 'vi' ? 'Cửa Sổ Tối Ưu' : 'Best Timing Window'}</span>
                      <span className="text-[10px] font-bold text-slate-500">{language === 'vi' ? `Ngày ${window[0]} -> ${window[1]}` : `Day ${window[0]} -> ${window[1]}`}</span>
                      <span className="text-[10px] font-bold text-slate-500">{timing.confidence ? `${Math.round(timing.confidence * 100)}% confidence` : ''}</span>
                    </div>
                    <p className="text-xs text-neutral-700 dark:text-neutral-300 leading-relaxed">{timing.rationale}</p>
                  </div>
                  {item.has_demand_surge_signal && (
                    <div className="p-3 bg-yellow-500/10 border border-yellow-500/20 rounded-xl flex items-start gap-2.5">
                      <AlertTriangle className="h-4 w-4 text-yellow-600 dark:text-yellow-400 shrink-0 mt-0.5" />
                      <div>
                        <span className="text-xs font-extrabold text-yellow-600 dark:text-yellow-400 block tracking-wide">{language === 'vi' ? 'TÍN HIỆU CẦU TĂNG ĐỘT BIẾN' : 'DEMAND SURGE DETECTED'}</span>
                        <span className="text-xs text-neutral-600 dark:text-neutral-400 leading-relaxed block mt-0.5">{language === 'vi' ? 'AI phát hiện tin tức Bullish trong 7 ngày qua.' : 'AI detected bullish events in past 7 days.'}</span>
                      </div>
                    </div>
                  )}
                </div>
                <div className="p-4 bg-indigo-500/5 dark:bg-indigo-500/10 border border-indigo-500/15 dark:border-indigo-500/10 rounded-xl">
                  <span className="text-xs text-indigo-500 uppercase tracking-widest font-black block mb-1">{language === 'vi' ? 'Hành Động Khuyên Nghị' : 'AI-Prescribed Action'}</span>
                  <p className="text-xs text-neutral-700 dark:text-neutral-300 my-0 leading-relaxed font-semibold">{item.recommendation.reason}</p>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
