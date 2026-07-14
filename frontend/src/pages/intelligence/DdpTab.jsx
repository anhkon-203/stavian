import React, { useState, useEffect, useMemo } from 'react';
import { Filter, Sparkles, RefreshCw, Info, DollarSign } from 'lucide-react';
import { marketIntelligenceService } from '../../services/api';

export default function DdpTab({ language = 'vi', onSelectLot }) {
  const [ddpRecs, setDdpRecs] = useState([]);
  const [filterDdpWh, setFilterDdpWh] = useState('');
  const [filterDdpSku, setFilterDdpSku] = useState('');
  const [filterDestination, setFilterDestination] = useState('');
  const [minMargin, setMinMargin] = useState('');
  const [sortBy, setSortBy] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const fetchDdp = async () => {
      setLoading(true);
      try {
        const data = await marketIntelligenceService.getDdpRecommendations(filterDdpWh, filterDdpSku);
        setDdpRecs(data || []);
      } catch (err) { console.error(err); }
      setLoading(false);
    };
    fetchDdp();
  }, [filterDdpWh, filterDdpSku]);

  const formatNumber = (num) => num ? num.toLocaleString(undefined, { maximumFractionDigits: 2 }) : '0';

  const displayedLots = useMemo(() => {
    let lots = ddpRecs;

    if (filterDestination) {
      lots = lots.map((lot) => ({
        ...lot,
        recommendations: lot.recommendations.filter((rec) =>
          String(rec.destination_country).toLowerCase().includes(filterDestination.toLowerCase())
        )
      })).filter((lot) => lot.recommendations.length > 0);
    }

    if (minMargin !== '' && !Number.isNaN(Number(minMargin))) {
      const threshold = Number(minMargin);
      lots = lots.map((lot) => ({
        ...lot,
        recommendations: lot.recommendations.filter((rec) => rec.margin >= threshold)
      })).filter((lot) => lot.recommendations.length > 0);
    }

    if (sortBy) {
      lots = [...lots].sort((a, b) => {
        const aVal = sortBy === 'margin-desc' ? Math.max(...a.recommendations.map((r) => r.margin || -Infinity))
          : sortBy === 'margin-asc' ? Math.min(...a.recommendations.map((r) => r.margin || Infinity))
          : sortBy === 'ddp-asc' ? Math.min(...a.recommendations.map((r) => r.ddp || Infinity))
          : sortBy === 'ddp-desc' ? Math.max(...a.recommendations.map((r) => r.ddp || -Infinity))
          : 0;
        const bVal = sortBy === 'margin-desc' ? Math.max(...b.recommendations.map((r) => r.margin || -Infinity))
          : sortBy === 'margin-asc' ? Math.min(...b.recommendations.map((r) => r.margin || Infinity))
          : sortBy === 'ddp-asc' ? Math.min(...b.recommendations.map((r) => r.ddp || Infinity))
          : sortBy === 'ddp-desc' ? Math.max(...b.recommendations.map((r) => r.ddp || -Infinity))
          : 0;

        if (sortBy === 'margin-desc' || sortBy === 'ddp-desc') return bVal - aVal;
        if (sortBy === 'margin-asc' || sortBy === 'ddp-asc') return aVal - bVal;
        return 0;
      });
    }

    return lots;
  }, [ddpRecs, filterDestination, minMargin, sortBy]);

  const matchingRecsCount = useMemo(() => {
    return displayedLots.reduce((sum, lot) => sum + lot.recommendations.length, 0);
  }, [displayedLots]);

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="glass-effect p-5 rounded-2xl border border-slate-200 dark:border-slate-800/80 flex flex-col md:flex-row gap-4 items-start md:items-center justify-between">
        <div className="flex items-center gap-3 text-slate-900 dark:text-white font-extrabold text-sm tracking-wide">
          <Filter className="h-4 w-4 text-indigo-500" />
          {language === 'vi' ? 'BỘ LỌC TỒN KHO & SKU NỘI BỘ' : 'INTERNAL STOCK & SKU FILTERS'}
          <span className="text-[11px] font-bold text-slate-500 bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 px-2 py-0.5 rounded-full">
            {matchingRecsCount} {language === 'vi' ? 'kết quả' : 'results'}
          </span>
        </div>
        <div className="flex flex-wrap gap-3 items-center w-full md:w-auto">
          <select value={filterDdpWh} onChange={(e) => setFilterDdpWh(e.target.value)} className="flex-1 md:flex-none px-4 py-2.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs font-semibold focus:outline-none focus:border-indigo-500">
            <option value="">{language === 'vi' ? 'Tất cả Kho hàng' : 'All Warehouses'}</option>
            <option value="HCM01">HCM01 - Kho Hồ Chí Minh</option>
            <option value="HPH01">HPH01 - Kho Hải Phòng</option>
          </select>
          <select value={filterDdpSku} onChange={(e) => setFilterDdpSku(e.target.value)} className="flex-1 md:flex-none px-4 py-2.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs font-semibold focus:outline-none focus:border-indigo-500">
            <option value="">{language === 'vi' ? 'Tất cả SKU' : 'All SKUs'}</option>
            <option value="PP-J340-HOMO">PP-J340-HOMO</option>
            <option value="PP-K490-COPO">PP-K490-COPO</option>
            <option value="PE-2426H-LD">PE-2426H-LD</option>
            <option value="PE-5502-HD">PE-5502-HD</option>
            <option value="PVC-SG5">PVC-SG5</option>
            <option value="PVC-P440">PVC-P440</option>
          </select>
          <input value={filterDestination} onChange={(e) => setFilterDestination(e.target.value)} placeholder={language === 'vi' ? 'Nước đích' : 'Destination'} className="flex-1 md:flex-none px-4 py-2.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs font-semibold focus:outline-none focus:border-indigo-500" />
          <input value={minMargin} onChange={(e) => setMinMargin(e.target.value)} inputMode="decimal" placeholder={language === 'vi' ? 'Margin tối thiểu' : 'Min margin'} className="flex-1 md:flex-none px-4 py-2.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs font-semibold focus:outline-none focus:border-indigo-500" />
          <select value={sortBy} onChange={(e) => setSortBy(e.target.value)} className="flex-1 md:flex-none px-4 py-2.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs font-semibold focus:outline-none focus:border-indigo-500" defaultValue="">
            <option value="" disabled>{language === 'vi' ? 'Sắp xếp' : 'Sort'}</option>
            <option value="margin-desc">{language === 'vi' ? 'Biên: Cao → Thấp' : 'Margin: High → Low'}</option>
            <option value="margin-asc">{language === 'vi' ? 'Biên: Thấp → Cao' : 'Margin: Low → High'}</option>
            <option value="ddp-asc">{language === 'vi' ? 'DDP: Thấp → Cao' : 'DDP: Low → High'}</option>
            <option value="ddp-desc">{language === 'vi' ? 'DDP: Cao → Thấp' : 'DDP: High → Low'}</option>
          </select>
        </div>
      </div>

      {loading ? (
        <div className="py-20 flex justify-center text-slate-400"><RefreshCw className="h-8 w-8 animate-spin animate-infinite" /></div>
      ) : displayedLots.length === 0 ? (
        <div className="glass-effect rounded-2xl py-16 text-center text-slate-500 border border-dashed border-slate-200 dark:border-slate-700/50"><Info className="h-8 w-8 text-slate-400 mx-auto mb-2" /><p className="font-semibold text-sm">{language === 'vi' ? 'Không có dữ liệu phù hợp.' : 'No matching data.'}</p></div>
      ) : (
        <div className="space-y-6">
          {displayedLots.map((lot) => (
            <div key={lot.lot_number} className="glass-effect rounded-2xl p-6 border border-neutral-200/70 dark:border-neutral-800/50 shadow-md space-y-5">
              <div className="flex flex-col lg:flex-row justify-between items-start lg:items-center gap-4 bg-neutral-50 dark:bg-neutral-900/35 p-4 rounded-xl border border-neutral-100 dark:border-neutral-800/30">
                <div className="space-y-1">
                  <div className="flex items-center gap-2.5">
                    <span className="text-xs font-mono font-black bg-slate-900 dark:bg-slate-100 text-white dark:text-slate-900 px-2.5 py-0.5 rounded shadow-sm">{lot.lot_number}</span>
                    <h4 className="text-base font-extrabold text-neutral-900 dark:text-white my-0">{lot.sku_code}</h4>
                  </div>
                  <div className="text-xs text-neutral-500 dark:text-neutral-400 flex items-center gap-2 mt-1">
                    <span className="font-semibold">{language === 'vi' ? 'Kho nguồn:' : 'Source:'} <span className="text-neutral-700 dark:text-neutral-300 font-bold">{lot.origin_warehouse_code}</span></span>
                    <span>•</span>
                    <span className="font-semibold">{language === 'vi' ? 'Tồn kho khả dụng:' : 'Stock:'} <span className="text-neutral-700 dark:text-neutral-300 font-bold">{lot.quantity_remaining_tons} T</span></span>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-indigo-500 animate-pulse" />
                  <span className="text-xs text-indigo-600 font-extrabold uppercase tracking-wider">{language === 'vi' ? 'AI Margin Optimizer' : 'AI Margin Optimizer'}</span>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
                {lot.recommendations.map((rec) => (
                  <div key={rec.destination_country} onClick={() => onSelectLot?.({ lot, rec })} className={`p-5 rounded-2xl bg-white/45 dark:bg-neutral-900/30 border-t-2 hover:bg-white/75 dark:hover:bg-neutral-900/65 cursor-pointer transition-all duration-300 ${
                    rec.recommendation === 'LONG' ? 'border-t-emerald-500 border-x-neutral-200/60 border-b-neutral-200/60 dark:border-x-neutral-800/40 dark:border-b-neutral-800/40 hover:shadow-[0_8px_20px_rgba(16,185,129,0.04)]'
                      : rec.recommendation === 'HOLD' ? 'border-t-amber-500 border-x-neutral-200/60 border-b-neutral-200/60 dark:border-x-neutral-800/40 dark:border-b-neutral-800/40 hover:shadow-[0_8px_20px_rgba(245,158,11,0.04)]'
                      : 'border-t-rose-500 border-x-neutral-200/60 border-b-neutral-200/60 dark:border-x-neutral-800/40 dark:border-b-neutral-800/40 hover:shadow-[0_8px_20px_rgba(239,68,68,0.04)]'
                  }`}>
                    <div className="space-y-3">
                      <div className="flex items-center justify-between border-b border-neutral-200/50 dark:border-neutral-800/50 pb-2">
                        <span className="text-xs font-bold text-neutral-800 dark:text-neutral-200 flex items-center gap-1.5"><DollarSign className="h-3.5 w-3.5 text-neutral-400" />{rec.destination_country}</span>
                        <span className="text-xs font-black px-2 py-0.5 rounded bg-neutral-100 dark:bg-neutral-800 text-neutral-500 dark:text-neutral-400 border border-neutral-200/20 dark:border-neutral-700/20">#{rec.rank}</span>
                      </div>
                      <div className="space-y-2 text-xs">
                        <div className="flex justify-between items-center"><span className="text-neutral-500 font-semibold">FOB</span><span className="font-extrabold text-neutral-700 dark:text-neutral-300">${formatNumber(rec.fob_cost_usd_per_ton)}</span></div>
                        <div className="flex justify-between items-center"><span className="text-neutral-500 font-semibold">DDP</span><span className="font-extrabold text-neutral-700 dark:text-neutral-300">${formatNumber(rec.ddp)}</span></div>
                        <div className="flex justify-between items-center"><span className="text-neutral-500 font-semibold">Target</span><span className="font-extrabold text-neutral-700 dark:text-slate-300">${formatNumber(rec.target_price)}</span></div>
                      </div>
                    </div>
                  <div className="border-t border-neutral-200/40 dark:border-neutral-800/40 mt-4 pt-3 flex items-center justify-between">
                    <div>
                      <span className="text-xs text-neutral-500 dark:text-neutral-500 font-bold uppercase tracking-wider block">Margin</span>
                      <span className={`text-base font-serif font-black ${rec.margin >= 0 ? 'text-emerald-500' : 'text-rose-500'}`}>{rec.margin >= 0 ? '+' : ''}{formatNumber(rec.margin)} USD</span>
                    </div>
                    <span className={`text-xs font-black px-2.5 py-1 rounded border shadow-sm ${
                      rec.recommendation === 'LONG' ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20'
                        : rec.recommendation === 'SELL' ? 'bg-emerald-600/10 text-emerald-700 dark:text-emerald-300 border-emerald-600/20'
                        : rec.recommendation === 'HOLD' ? 'bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20'
                        : 'bg-rose-500/10 text-rose-600 dark:text-rose-400 border-rose-500/20'
                    }`}>{rec.recommendation}</span>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      onSelectLot?.({ lot, rec });
                    }}
                    className="mt-3 w-full text-center text-xs font-bold text-indigo-500 border-t border-slate-100 dark:border-slate-800/30 pt-2 rounded focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
                  >
                    {language === 'vi' ? 'Xem phân tích' : 'View Analysis'}
                  </button>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
