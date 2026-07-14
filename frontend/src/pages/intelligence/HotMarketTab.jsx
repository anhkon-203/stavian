import React, { useState, useEffect, useRef } from 'react';
import { Sliders, BarChart3, Activity, RefreshCw, MapPin } from 'lucide-react';
import { marketIntelligenceService } from '../../services/api';

export default function HotMarketTab({ language = 'vi' }) {
  const [hotCommodity, setHotCommodity] = useState('pp');
  const [hotRanking, setHotRanking] = useState([]);
  const [hotMomentum, setHotMomentum] = useState(null);
  const [weights, setWeights] = useState({ w_margin: 0.30, w_volatility: 0.15, w_demand: 0.20, w_producer_cost: 0.15, w_spread: 0.20 });
  const [debouncedWeights, setDebouncedWeights] = useState(weights);
  const [loading, setLoading] = useState(false);
  const debounceRef = useRef(null);

  useEffect(() => {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => {
      setDebouncedWeights(weights);
    }, 400);

    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, [weights]);

  useEffect(() => {
    const fetchHot = async () => {
      setLoading(true);
      try {
        const data = await marketIntelligenceService.getHotMarketRanking(hotCommodity, debouncedWeights);
        setHotRanking(data.ranking || []);
        setHotMomentum(data.market_momentum || null);
      } catch (err) { console.error(err); }
      setLoading(false);
    };
    fetchHot();
  }, [hotCommodity, debouncedWeights]);

  return (
    <div className="grid grid-cols-1 xl:grid-cols-4 gap-6 animate-fade-in">
      <div className="glass-effect p-6 rounded-2xl border border-neutral-200/70 dark:border-neutral-800/50 shadow-md space-y-6 h-fit">
        <div>
          <h3 className="text-sm font-extrabold text-neutral-900 dark:text-white uppercase tracking-wider flex items-center gap-2 m-0 pb-3 border-b border-neutral-200/50 dark:border-neutral-800/50">
            <Sliders className="h-4.5 w-4.5 text-indigo-500" />
            {language === 'vi' ? 'Cấu Hình Trọng Số' : 'Weight Config'}
          </h3>
          <p className="text-xs text-neutral-400 mt-1">{language === 'vi' ? 'Hiệu chuẩn tiêu chí tính điểm Composite.' : 'Calibrate composite scoring criteria.'}</p>
        </div>
        <div className="space-y-1.5">
          <label className="text-xs font-bold text-neutral-400 uppercase tracking-widest">{language === 'vi' ? 'Hạt nhựa phân tích' : 'Resin Commodity'}</label>
          <select value={hotCommodity} onChange={(e) => setHotCommodity(e.target.value)} className="w-full px-3 py-2.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs font-semibold focus:outline-none focus:border-indigo-500">
            <option value="pp">PP Resin</option>
            <option value="pe">PE Resin</option>
            <option value="pvc">PVC Resin</option>
          </select>
        </div>
        <div className="space-y-5">
          {[{key:'w_margin',label:language==='vi'?'Biên Lợi Nhuận (Margin)':'Margin'},{key:'w_volatility',label:language==='vi'?'Biến Động Cước (Volatility)':'Volatility'},{key:'w_demand',label:language==='vi'?'Cầu Đột Biến (Demand)':'Demand'},{key:'w_producer_cost',label:language==='vi'?'Cost Nhà Sản Xuất (Producer)':'Producer Cost'},{key:'w_spread',label:language==='vi'?'Spread Giá (Spread)':'Spread'}].map(item => (
            <div key={item.key} className="space-y-1">
              <div className="flex justify-between text-xs font-bold text-neutral-700 dark:text-neutral-300">
                <span>{item.label}</span>
                <span className="text-indigo-500">{Math.round(weights[item.key] * 100)}%</span>
              </div>
              <input type="range" min="0" max="1" step="0.05" value={weights[item.key]} onChange={(e) => setWeights(prev => ({ ...prev, [item.key]: parseFloat(e.target.value) }))} className="w-full accent-indigo-500 cursor-pointer h-1 bg-slate-200 dark:bg-neutral-800 rounded-lg appearance-none" />
            </div>
          ))}
        </div>
        <div className="p-3 bg-slate-50 dark:bg-slate-800/50 rounded-2xl flex items-center justify-between text-xs">
          <span className="text-slate-400 font-semibold">{language === 'vi' ? 'Tổng tỷ trọng:' : 'Total Weights:'}</span>
          <span className={`font-black px-2.5 py-0.5 rounded-full ${Math.abs((weights.w_margin + weights.w_volatility + weights.w_demand + weights.w_producer_cost + weights.w_spread) - 1.0) <= 0.01 ? 'bg-emerald-500/10 text-emerald-500' : 'bg-rose-500/10 text-rose-500'}`}>
            {Math.round((weights.w_margin + weights.w_volatility + weights.w_demand + weights.w_producer_cost + weights.w_spread) * 100)}%
          </span>
        </div>
        <button onClick={() => setWeights({ w_margin: 0.30, w_volatility: 0.15, w_demand: 0.20, w_producer_cost: 0.15, w_spread: 0.20 })} className="w-full py-3 bg-indigo-600 hover:bg-indigo-700 text-white rounded-2xl text-xs font-bold transition-all shadow-md shadow-indigo-600/10 active:scale-95">
          {language === 'vi' ? 'Reset Trọng Số' : 'Reset Weights'}
        </button>
      </div>

      <div className="xl:col-span-3 glass-effect p-6 rounded-2xl border border-neutral-200/70 dark:border-neutral-800/50 shadow-md space-y-6">
        <div className="border-b border-neutral-200/50 dark:border-neutral-800/50 pb-3 flex items-center justify-between">
          <h3 className="text-sm font-extrabold text-neutral-900 dark:text-white uppercase tracking-wider my-0 flex items-center gap-2">
            <BarChart3 className="h-4.5 w-4.5 text-indigo-500" />
            {language === 'vi' ? 'Bảng Phân Tích Điểm Số Thị Trường Hot' : 'Hot Market Composite Matrix'}
          </h3>
        </div>

        {hotMomentum && (
          <div className="flex flex-wrap gap-4 items-center bg-neutral-50/50 dark:bg-neutral-900/35 p-3 rounded-xl border border-neutral-200/20 dark:border-neutral-800/30 text-xs">
            <div className="flex items-center gap-1.5 font-bold text-neutral-600 dark:text-neutral-300">
              <Activity className="h-4 w-4 text-indigo-500 animate-pulse" />
              <span>{language === 'vi' ? 'Xung lượng Thị trường (14d RSI):' : 'Market Momentum (14d RSI):'}</span>
            </div>
            <div className="flex items-center gap-2.5">
              <span className="font-serif font-extrabold text-indigo-500 text-sm">{hotMomentum.rsi_14}%</span>
              <span className={`text-xs font-black px-2 py-0.5 rounded border shadow-sm ${
                hotMomentum.trend_signal.includes('BULLISH') ? 'bg-emerald-500/10 text-emerald-500 border-emerald-500/20' : hotMomentum.trend_signal.includes('BEARISH') ? 'bg-rose-500/10 text-rose-500 border-rose-500/20' : 'bg-neutral-100 dark:bg-neutral-800 text-neutral-500 border-neutral-200/10'
              }`}>{hotMomentum.trend_signal}</span>
            </div>
          </div>
        )}

        {loading ? (
          <div className="py-20 flex justify-center text-slate-400"><RefreshCw className="h-8 w-8 animate-spin" /></div>
        ) : hotRanking.length === 0 ? (
          <p className="text-center text-slate-400 py-10">{language === 'vi' ? 'Thiếu thông tin bảng xếp hạng' : 'No ranking matrix calculated.'}</p>
        ) : (
          <div className="space-y-4">
            {hotRanking.map((item) => {
              const isAsean = ['Philippines', 'Indonesia', 'Thailand', 'Vietnam', 'Singapore', 'Malaysia', 'Brunei', 'Cambodia', 'Laos', 'Myanmar'].includes(item.destination_country);
              return (
                <div key={item.destination_country} className="p-4 bg-neutral-50/40 dark:bg-neutral-900/25 hover:bg-neutral-100/40 dark:hover:bg-neutral-850/35 border border-neutral-200/40 dark:border-neutral-800/50 rounded-xl flex flex-col md:flex-row md:items-center justify-between gap-4 transition-all duration-300">
                  <div className="flex items-center gap-3">
                    <div className={`h-10 w-10 rounded flex items-center justify-center font-black text-sm shrink-0 border ${
                      item.rank === 1 ? 'bg-yellow-500/10 text-yellow-600 dark:text-yellow-400 border-yellow-500/20' : item.rank === 2 ? 'bg-neutral-400/10 text-neutral-500 dark:text-neutral-400 border-neutral-450/20' : 'bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 border-indigo-500/20'
                    }`}>#{item.rank}</div>
                    <div>
                      <h4 className="text-sm font-extrabold text-neutral-900 dark:text-white my-0 flex items-center gap-1.5">{item.destination_country}<MapPin className="h-3.5 w-3.5 text-neutral-400" /></h4>
                      <div className="flex items-center gap-2 mt-0.5">
                        <span className="text-xs text-neutral-400 uppercase tracking-widest font-semibold block">
                          {isAsean 
                            ? (language === 'vi' ? 'Thành viên ASEAN' : 'ASEAN destination') 
                            : (language === 'vi' ? 'Thị trường xuất khẩu' : 'Export destination')}
                        </span>
                        {item.percentile_rank && (<><span className="text-neutral-300 dark:text-neutral-700 text-xs">•</span><span className="text-xs font-bold text-indigo-500 bg-indigo-500/5 px-1.5 py-0.2 rounded border border-indigo-500/15">{language === 'vi' ? `Phân vị: ${item.percentile_rank}%` : `Percentile: ${item.percentile_rank}%`}</span></>)}
                      </div>
                    </div>
                  </div>
                  <div className="grid grid-cols-5 gap-3 flex-1 max-w-xl">
                    {[{label:'Margin',value:item.breakdown.score_margin},{label:'Volat',value:item.breakdown.score_volatility},{label:'Demand',value:item.breakdown.score_demand},{label:'Producer',value:item.breakdown.score_producer_cost},{label:'Spread',value:item.breakdown.score_spread}].map(bar => (
                      <div key={bar.label} className="space-y-1">
                        <div className="flex justify-between text-xs font-bold text-neutral-400 uppercase"><span>{bar.label}</span><span>{bar.value}</span></div>
                        <div className="w-full bg-neutral-200 dark:bg-neutral-800 h-1 rounded-full overflow-hidden"><div className="bg-indigo-500 h-full" style={{ width: `${bar.value}%` }} /></div>
                      </div>
                    ))}
                  </div>
                  <div className="px-4 py-2.5 bg-neutral-100/60 dark:bg-neutral-900/40 rounded-xl border border-neutral-200/50 dark:border-neutral-800 text-center min-w-[90px] shadow-sm shrink-0">
                    <span className="text-xs text-indigo-500 uppercase tracking-widest font-bold block mb-0.5">Composite</span>
                    <span className="text-xl font-serif font-black text-indigo-600 dark:text-indigo-400 leading-none">{item.composite_score}</span>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
