import React, { useState, useEffect, useMemo, useCallback } from 'react';
import { Filter, Sparkles, RefreshCw, Info, DollarSign, ArrowRight, TrendingUp } from 'lucide-react';
import { marketIntelligenceService } from '../../services/api';

export default function ArbitrageTab({ language = 'vi', onSelectLot }) {
  const [arbitrageRecs, setArbitrageRecs] = useState([]);
  const [filterCommodity, setFilterCommodity] = useState('');
  const [filterSourceType, setFilterSourceType] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const fetchArbitrage = async () => {
      setLoading(true);
      try {
        const data = await marketIntelligenceService.getArbitrageRecommendations(filterCommodity);
        setArbitrageRecs(data || []);
      } catch (err) {
        console.error(err);
      }
      setLoading(false);
    };
    fetchArbitrage();
  }, [filterCommodity]);

  const formatNumber = (num) => num ? num.toLocaleString(undefined, { maximumFractionDigits: 2 }) : '0';

  const filteredRecs = useMemo(() => {
    return arbitrageRecs.filter((item) => {
      if (filterSourceType && item.source_type !== filterSourceType) {
        return false;
      }
      return true;
    });
  }, [arbitrageRecs, filterSourceType]);

  const handleViewAnalysis = useCallback((item) => {
    const lot = {
      lot_number: item.source_name,
      sku_code: item.sku_code,
      origin_warehouse_code: item.transit_warehouse,
      quantity_remaining_tons: item.source_type === 'spot' ? 1000 : 500,
      fob_cost_usd_per_ton: item.source_price
    };
    const rec = {
      destination_country: item.destination_country,
      fob_cost_usd_per_ton: item.source_price,
      ddp: item.ddp,
      financing_cost: item.financing_cost,
      margin: item.net_margin,
      recommendation: item.status === 'RECOMMENDED' ? 'LONG' : item.status === 'FEASIBLE' ? 'SELL' : item.status === 'MARGINAL' ? 'HOLD' : 'SHORT',
      rationale: item.rationale,
      margin_ci: [item.net_margin - 15, item.net_margin + 15],
      sensitivity: {
        freight_plus_10_pct: -(item.freight_cost * 0.1),
        tariff_plus_10_pct: -(item.tariff_cost * 0.1)
      },
      tariff_pct: item.tariff_pct,
      tariff_cost_usd_per_ton: item.tariff_cost,
      ai_forecast_direction: item.ai_forecast_direction,
      ai_forecast_trend: item.ai_forecast_trend,
      target_price: item.target_price,
      target_price_source: item.target_price_source
    };
    onSelectLot?.({ lot, rec });
  }, [onSelectLot]);

  const getSourceBadgeColor = (type) => {
    switch (type) {
      case 'inventory': return 'bg-sky-500/10 text-sky-600 dark:text-sky-400 border-sky-500/20';
      case 'contract': return 'bg-purple-500/10 text-purple-600 dark:text-purple-400 border-purple-500/20';
      case 'spot': return 'bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20';
      default: return 'bg-slate-500/10 text-slate-600 border-slate-500/20';
    }
  };

  const getSourceLabel = (type) => {
    if (language === 'vi') {
      return type === 'inventory' ? 'Tồn Kho' : type === 'contract' ? 'Hợp Đồng' : 'Giao Ngay (Spot)';
    } else {
      return type === 'inventory' ? 'Inventory' : type === 'contract' ? 'Contract' : 'Spot Market';
    }
  };

  const getStatusBadge = (status, actionText) => {
    switch (status) {
      case 'RECOMMENDED':
        return <span className="text-[10px] font-black px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-600 border border-emerald-500/25 shadow-sm">RECOMMENDED</span>;
      case 'FEASIBLE':
        return <span className="text-[10px] font-black px-2 py-0.5 rounded bg-indigo-500/10 text-indigo-600 border border-indigo-500/25 shadow-sm">FEASIBLE</span>;
      case 'MARGINAL':
        return <span className="text-[10px] font-black px-2 py-0.5 rounded bg-amber-500/10 text-amber-600 border border-amber-500/25 shadow-sm">MARGINAL</span>;
      default:
        return <span className="text-[10px] font-black px-2 py-0.5 rounded bg-rose-500/10 text-rose-600 border border-rose-500/25 shadow-sm">REJECT</span>;
    }
  };

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Filters */}
      <div className="glass-effect p-5 rounded-2xl border border-slate-200 dark:border-slate-800/80 flex flex-col md:flex-row gap-4 items-start md:items-center justify-between">
        <div className="flex items-center gap-3 text-slate-900 dark:text-white font-extrabold text-sm tracking-wide">
          <Filter className="h-4 w-4 text-indigo-500" />
          {language === 'vi' ? 'BỘ LỌC CHÊNH LỆCH GIÁ (ARBITRAGE)' : 'CROSS-MARKET ARBITRAGE FILTERS'}
          <span className="text-[11px] font-bold text-slate-500 bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 px-2 py-0.5 rounded-full">
            {filteredRecs.length} {language === 'vi' ? 'kết quả' : 'results'}
          </span>
        </div>
        <div className="flex flex-wrap gap-3 items-center w-full md:w-auto">
          <select
            value={filterCommodity}
            onChange={(e) => setFilterCommodity(e.target.value)}
            className="px-4 py-2.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs font-semibold focus:outline-none focus:border-indigo-500"
          >
            <option value="">{language === 'vi' ? 'Tất cả Mặt hàng' : 'All Commodities'}</option>
            <option value="pp">PP Resin</option>
            <option value="pe">PE Resin</option>
            <option value="pvc">PVC Resin</option>
          </select>
          <select
            value={filterSourceType}
            onChange={(e) => setFilterSourceType(e.target.value)}
            className="px-4 py-2.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs font-semibold focus:outline-none focus:border-indigo-500"
          >
            <option value="">{language === 'vi' ? 'Tất cả Nguồn mua' : 'All Sourcing Types'}</option>
            <option value="inventory">{language === 'vi' ? 'Hàng Tồn Kho' : 'Inventory Lots'}</option>
            <option value="contract">{language === 'vi' ? 'Hợp Đồng' : 'Contracts'}</option>
            <option value="spot">{language === 'vi' ? 'Giao Ngay (Spot)' : 'Spot Market'}</option>
          </select>
          <select
            onChange={(e) => {
              const value = e.target.value;
              const sorted = [...filteredRecs].sort((a, b) => {
                if (value === 'margin-desc') return b.net_margin - a.net_margin;
                if (value === 'margin-asc') return a.net_margin - b.net_margin;
                if (value === 'ddp-asc') return a.ddp - b.ddp;
                if (value === 'ddp-desc') return b.ddp - a.ddp;
                if (value === 'source') return String(a.source_name).localeCompare(String(b.source_name));
                return 0;
              });
              setArbitrageRecs(sorted);
            }}
            className="px-4 py-2.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs font-semibold focus:outline-none focus:border-indigo-500"
            defaultValue=""
          >
            <option value="" disabled>{language === 'vi' ? 'Sắp xếp' : 'Sort'}</option>
            <option value="margin-desc">{language === 'vi' ? 'Biên: Cao → Thấp' : 'Margin: High → Low'}</option>
            <option value="margin-asc">{language === 'vi' ? 'Biên: Thấp → Cao' : 'Margin: Low → High'}</option>
            <option value="ddp-asc">{language === 'vi' ? 'DDP: Thấp → Cao' : 'DDP: Low → High'}</option>
            <option value="ddp-desc">{language === 'vi' ? 'DDP: Cao → Thấp' : 'DDP: High → Low'}</option>
            <option value="source">{language === 'vi' ? 'Nguồn mua: A → Z' : 'Source: A → Z'}</option>
          </select>
        </div>
      </div>

      {loading ? (
        <div className="py-20 flex justify-center text-slate-400">
          <RefreshCw className="h-8 w-8 animate-spin" />
        </div>
      ) : filteredRecs.length === 0 ? (
        <div className="glass-effect rounded-2xl py-16 text-center text-slate-500 border border-dashed border-slate-200 dark:border-slate-700/50">
          <Info className="h-8 w-8 text-slate-400 mx-auto mb-2" />
          <p className="font-semibold text-sm">{language === 'vi' ? 'Không có cơ hội Arbitrage nào phù hợp bộ lọc.' : 'No matching Arbitrage opportunities found.'}</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {filteredRecs.map((item) => (
            <div
              key={`${item.source_name}-${item.destination_country}-${item.commodity}`}
              className={`glass-effect rounded-2xl p-5 border shadow-md space-y-4 hover:shadow-lg transition-all duration-300 ${
                item.status === 'RECOMMENDED' 
                  ? 'border-l-4 border-l-emerald-500 border-y-slate-200 border-r-slate-200 dark:border-y-slate-800 dark:border-r-slate-800' 
                  : item.status === 'FEASIBLE'
                  ? 'border-l-4 border-l-indigo-500 border-y-slate-200 border-r-slate-200 dark:border-y-slate-800 dark:border-r-slate-800'
                  : 'border-l-4 border-l-slate-400 border-y-slate-200 border-r-slate-200 dark:border-y-slate-800 dark:border-r-slate-800'
              }`}
            >
              {/* Header inside Card */}
              <div className="flex justify-between items-start">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-[10px] font-black uppercase tracking-wider bg-slate-900 text-white px-2 py-0.5 rounded">
                      {item.commodity.toUpperCase()}
                    </span>
                    <span className={`text-[10px] font-bold px-2 py-0.5 rounded border ${getSourceBadgeColor(item.source_type)}`}>
                      {getSourceLabel(item.source_type)}
                    </span>
                    {getStatusBadge(item.status, item.action_text)}
                  </div>
                  <div className="flex items-center gap-2 mt-2">
                    <h4 className="text-xs font-black text-slate-500 dark:text-slate-400 truncate max-w-[200px] my-0" title={item.source_name}>
                      {item.source_name}
                    </h4>
                    <ArrowRight className="h-3 w-3 text-slate-400" />
                    <h4 className="text-xs font-black text-indigo-600 dark:text-indigo-400 my-0">
                      {item.destination_country}
                    </h4>
                  </div>
                </div>
                <div className="text-right">
                  <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest block">{language === 'vi' ? 'BIÊN RÒNG' : 'NET MARGIN'}</span>
                  <span className={`text-lg font-serif font-black ${item.net_margin >= 0 ? 'text-emerald-500' : 'text-rose-500'}`}>
                    {item.net_margin >= 0 ? '+' : ''}{formatNumber(item.net_margin)} USD/T
                  </span>
                </div>
              </div>

              {/* Data Breakdown */}
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4 bg-slate-50/50 dark:bg-slate-900/35 p-3.5 rounded-xl border border-slate-100 dark:border-slate-800/30 text-xs">
                <div>
                  <span className="text-slate-400 font-bold tracking-wider block mb-0.5">{language === 'vi' ? 'Giá Mua' : 'Buy Price'}</span>
                  <span className="font-extrabold text-slate-850 dark:text-slate-200">${formatNumber(item.source_price)}</span>
                </div>
                <div>
                  <span className="text-slate-400 font-bold tracking-wider block mb-0.5">{language === 'vi' ? 'Landed DDP' : 'Landed DDP'}</span>
                  <span className="font-extrabold text-slate-850 dark:text-slate-200">${formatNumber(item.ddp)}</span>
                </div>
                <div>
                  <span className="text-slate-400 font-bold tracking-wider block mb-0.5">{language === 'vi' ? 'Giá Bán' : 'Sell Price'}</span>
                  <span className="font-extrabold text-slate-850 dark:text-slate-200">${formatNumber(item.target_price)}</span>
                </div>
                <div>
                  <span className="text-slate-400 font-bold tracking-wider block mb-0.5">{language === 'vi' ? 'Trung chuyển' : 'Transit Port'}</span>
                  <span className="font-black text-indigo-500 uppercase">{item.transit_warehouse}</span>
                </div>
              </div>

              {/* Ocean Freight & Tariffs info */}
              <div className="flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-slate-400 font-semibold border-b border-dashed border-slate-200/50 pb-3">
                <span>Freight: <strong className="text-slate-600 dark:text-slate-300">${formatNumber(item.freight_cost)}/T</strong></span>
                <span>Tariff: <strong className="text-slate-600 dark:text-slate-300">${formatNumber(item.tariff_cost)}/T ({item.tariff_pct * 100}%)</strong></span>
                {item.financing_cost > 0 && <span>Financing: <strong className="text-slate-600 dark:text-slate-300">${formatNumber(item.financing_cost)}/T</strong></span>}
                {item.ai_forecast_direction && (
                  <span className="flex items-center gap-1">
                    AI Trend (30d): 
                    <strong className={`font-black ${item.ai_forecast_direction === 'up' ? 'text-emerald-500' : item.ai_forecast_direction === 'down' ? 'text-rose-500' : 'text-slate-500'}`}>
                      {item.ai_forecast_direction === 'up' ? '▲' : item.ai_forecast_direction === 'down' ? '▼' : '■'} {item.ai_forecast_trend}
                    </strong>
                  </span>
                )}
              </div>

              {/* Action and Button */}
              <div className="flex justify-between items-center pt-1">
                <div className="flex items-center gap-1 text-[11px] font-semibold text-slate-500 dark:text-slate-400">
                  <Sparkles className="h-3.5 w-3.5 text-indigo-500 animate-pulse" />
                  <span>{item.action_text}</span>
                </div>
                <button
                  onClick={() => handleViewAnalysis(item)}
                  className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-bold transition-all shadow-md active:scale-95 flex items-center gap-1.5 focus:outline-none"
                >
                  <TrendingUp className="h-3.5 w-3.5" />
                  {language === 'vi' ? 'Xem phân tích AI' : 'View AI Analysis'}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
