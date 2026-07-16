import React, { useState, useEffect, useRef } from 'react';
import {
  Sliders, BarChart3, Activity, RefreshCw, MapPin, Info,
  ChevronDown, ChevronUp, Sparkles, BookOpen, ExternalLink
} from 'lucide-react';
import { marketIntelligenceService } from '../../services/api';

// Tooltip component
function Tooltip({ content, children }) {
  const [show, setShow] = useState(false);
  const ref = useRef();

  return (
    <span className="relative inline-flex items-center" ref={ref}>
      <span
        onMouseEnter={() => setShow(true)}
        onMouseLeave={() => setShow(false)}
        className="cursor-help"
      >
        {children}
      </span>
      {show && (
        <div className="absolute z-50 bottom-full left-1/2 -translate-x-1/2 mb-2 w-72 p-3 bg-slate-900 text-white text-xs rounded-lg shadow-xl border border-slate-700">
          <div className="absolute top-full left-1/2 -translate-x-1/2 border-4 border-transparent border-t-slate-900"></div>
          <div className="space-y-1.5">
            {content.map((item, idx) => (
              <div key={idx}>{item}</div>
            ))}
          </div>
        </div>
      )}
    </span>
  );
}

const COMPONENT_DEFS = [
  { key: 'score_margin', labelVi: 'Biên lợi nhuận', labelEn: 'Margin', rationaleKey: 'margin' },
  { key: 'score_volatility', labelVi: 'Biến động cước', labelEn: 'Volatility', rationaleKey: 'volatility' },
  { key: 'score_demand', labelVi: 'Cầu đột biến', labelEn: 'Demand', rationaleKey: 'demand' },
  { key: 'score_producer_cost', labelVi: 'Cost NSX', labelEn: 'Producer', rationaleKey: 'producer_cost' },
  { key: 'score_spread', labelVi: 'Spread giá', labelEn: 'Spread', rationaleKey: 'spread' },
];

const SOURCE_REFS = [
  { label: 'TimesFM + XGBoost + LightGBM (Dự báo AI)', url: '#' },
  { label: 'Drewry WCI — Freight proxy', url: 'https://www.drewry.co.uk/supply-chain-advisors/supply-chain-expertise/world-container-index-assessed-by-drewry' },
  { label: 'EIA Brent Crude', url: 'https://www.eia.gov/dnav/pet/hist/RBRTED.htm' },
  { label: 'DCE PP Futures (China)', url: 'https://finance.sina.com.cn/futures/quotes/PP0.shtml' },
];

export default function HotMarketTab({ language = 'vi' }) {
  const [hotCommodity, setHotCommodity] = useState('pp');
  const [hotRanking, setHotRanking] = useState([]);
  const [hotMomentum, setHotMomentum] = useState(null);
  const [hotWeights, setHotWeights] = useState(null);
  const [expandedRow, setExpandedRow] = useState(null);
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
        setHotWeights(data.weights || null);
      } catch (err) { console.error(err); }
      setLoading(false);
    };
    fetchHot();
  }, [hotCommodity, debouncedWeights]);

  const weightsSum = (weights.w_margin + weights.w_volatility + weights.w_demand + weights.w_producer_cost + weights.w_spread);
  const weightsValid = Math.abs(weightsSum - 1.0) <= 0.01;

  return (
    <div className="grid grid-cols-1 xl:grid-cols-4 gap-6 animate-fade-in">
      {/* ============ LEFT — Weights & Methodology ============ */}
      <div className="glass-effect p-6 rounded-2xl border border-neutral-200/70 dark:border-neutral-800/50 shadow-md space-y-6 h-fit">
        <div>
          <h3 className="text-sm font-extrabold text-neutral-900 dark:text-white uppercase tracking-wider flex items-center gap-2 m-0 pb-3 border-b border-neutral-200/50 dark:border-neutral-800/50">
            <Sliders className="h-4.5 w-4.5 text-indigo-500" />
            {language === 'vi' ? 'Cấu hình trọng số' : 'Weight Config'}
          </h3>
          <p className="text-xs text-neutral-400 mt-1">
            {language === 'vi'
              ? 'Hiệu chuẩn tiêu chí chấm điểm composite. Bảng điểm cập nhật lại sau 400ms.'
              : 'Calibrate composite scoring criteria. Table re-runs after 400ms.'}
          </p>
        </div>
        <div className="space-y-1.5">
          <label className="text-xs font-bold text-neutral-400 uppercase tracking-widest">
            {language === 'vi' ? 'Hạt nhựa phân tích' : 'Resin Commodity'}
          </label>
          <select
            value={hotCommodity}
            onChange={(e) => setHotCommodity(e.target.value)}
            className="w-full px-3 py-2.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs font-semibold focus:outline-none focus:border-indigo-500"
          >
            <option value="pp">PP Resin</option>
            <option value="pe">PE Resin</option>
            <option value="pvc">PVC Resin</option>
          </select>
        </div>
        <div className="space-y-5">
          {COMPONENT_DEFS.map((item) => (
            <div key={item.key} className="space-y-1">
              <div className="flex justify-between text-xs font-bold text-neutral-700 dark:text-neutral-300">
                <Tooltip content={[
                  <span key="title" className="font-bold text-emerald-300 block mb-1">{language === 'vi' ? item.labelVi : item.labelEn}</span>,
                  item.key === 'score_margin' && (language === 'vi'
                    ? <span key="desc" className="text-slate-300 block">Trung bình biên lợi nhuận từ khuyến nghị DDP. Biên càng cao → Điểm càng cao.</span>
                    : <span key="desc" className="text-slate-300 block">Average DDP-recommended net margin. Higher margin = Higher score.</span>),
                  item.key === 'score_volatility' && (language === 'vi'
                    ? <span key="desc" className="text-slate-300 block">Độ lệch chuẩn cước tàu 30 ngày (USD/FEU). Biến động cao = Cơ hội arbi lớn.</span>
                    : <span key="desc" className="text-slate-300 block">Std dev of 30-day freight rate (USD/FEU). High volatility = Big arbi opportunity.</span>),
                  item.key === 'score_demand' && (language === 'vi'
                    ? <span key="desc" className="text-slate-300 block">Số sự kiện Bullish trong 7 ngày qua. Nhiều tin tốt → Cầu mạnh.</span>
                    : <span key="desc" className="text-slate-300 block">Bullish events in past 7 days. More good news = Strong demand.</span>),
                  item.key === 'score_producer_cost' && (language === 'vi'
                    ? <span key="desc" className="text-slate-300 block">Thay đổi % giá Brent 30 ngày. Dầu tăng → Chi phí NSX tăng → Có thể đẩy giá.</span>
                    : <span key="desc" className="text-slate-300 block">30-day Brent price change %. Oil up = NSX cost up = Can push prices.</span>),
                  item.key === 'score_spread' && (language === 'vi'
                    ? <span key="desc" className="text-slate-300 block">Target Price - FOB nội bộ. Spread càng rộng → Lợi nhuận càng lớn.</span>
                    : <span key="desc" className="text-slate-300 block">Target Price - Internal FOB. Wider spread = More profit.</span>)
                ]}>
                  <span>{language === 'vi' ? item.labelVi : item.labelEn}</span>
                </Tooltip>
                <span className="text-indigo-500">{Math.round(weights[item.key.replace('score_', 'w_')] * 100)}%</span>
              </div>
              <input
                type="range"
                min="0"
                max="1"
                step="0.05"
                value={weights[item.key.replace('score_', 'w_')]}
                onChange={(e) => setWeights(prev => ({ ...prev, [item.key.replace('score_', 'w_')]: parseFloat(e.target.value) }))}
                className="w-full accent-indigo-500 cursor-pointer h-1 bg-slate-200 dark:bg-neutral-800 rounded-lg appearance-none"
              />
            </div>
          ))}
        </div>
        <Tooltip content={[
          <span key="title" className="font-bold text-cyan-300 block mb-1">{language === 'vi' ? 'Tổng tỷ trọng' : 'Total Weights'}</span>,
          language === 'vi'
            ? <span key="desc" className="text-slate-300 block">Tổng trọng số phải = 100% để kết quả chính xác. Nếu khác 100%, bảng điểm sẽ bị sai lệch.</span>
            : <span key="desc" className="text-slate-300 block">Sum must equal 100% for accurate results. Different values will skew the scoring.</span>,
          <span key="current" className="text-slate-400 block mt-1">Hiện tại: {Math.round(weightsSum * 100)}%</span>
        ]}>
          <div className="p-3 bg-slate-50 dark:bg-slate-800/50 rounded-2xl flex items-center justify-between text-xs">
            <span className="text-slate-400 font-semibold">
              {language === 'vi' ? 'Tổng tỷ trọng:' : 'Total Weights:'}
            </span>
            <span className={`font-black px-2.5 py-0.5 rounded-full ${weightsValid ? 'bg-emerald-500/10 text-emerald-500' : 'bg-rose-500/10 text-rose-500'}`}>
              {Math.round(weightsSum * 100)}%
            </span>
          </div>
        </Tooltip>
        <button
          onClick={() => setWeights({ w_margin: 0.30, w_volatility: 0.15, w_demand: 0.20, w_producer_cost: 0.15, w_spread: 0.20 })}
          className="w-full py-3 bg-indigo-600 hover:bg-indigo-700 text-white rounded-2xl text-xs font-bold transition-all shadow-md shadow-indigo-600/10 active:scale-95"
        >
          {language === 'vi' ? 'Reset trọng số' : 'Reset Weights'}
        </button>

        {/* Methodology / Nguồn dữ liệu */}
        <div className="border-t border-neutral-200/60 dark:border-neutral-800/60 pt-4 space-y-3">
          <div className="flex items-center gap-2">
            <BookOpen className="h-4 w-4 text-indigo-500" />
            <h4 className="text-xs font-black uppercase tracking-widest text-neutral-700 dark:text-neutral-200 my-0">
              {language === 'vi' ? 'Nguồn dữ liệu' : 'Methodology & Sources'}
            </h4>
          </div>
          <p className="text-[11px] leading-relaxed text-neutral-500 dark:text-neutral-400">
            {language === 'vi'
              ? 'Điểm composite được tính trên 5 thành phần có trọng số. Mỗi thành phần được đo từ nguồn dữ liệu thực tế, được MinMaxScaler chuẩn hoá về khoảng [40, 95] để so sánh công bằng giữa các thị trường.'
              : 'Composite score is computed from 5 weighted components measured from real data feeds, normalised via MinMaxScaler to [40, 95] for fair cross-market comparison.'}
          </p>
          <ol className="text-[11px] leading-relaxed text-neutral-600 dark:text-neutral-300 space-y-1 list-decimal pl-4">
            <li>
              <span className="font-bold">Margin</span>: {' '}
              {language === 'vi' ? 'Trung bình biên kỳ vọng từ khuyến nghị DDP.' : 'Average DDP-recommended net margin.'}
            </li>
            <li>
              <span className="font-bold">Volatility</span>: {' '}
              {language === 'vi' ? 'Độ lệch chuẩn cước tàu 30d (USD/FEU).' : 'Std dev of 30-day freight rate snapshots.'}
            </li>
            <li>
              <span className="font-bold">Demand</span>: {' '}
              {language === 'vi' ? 'Số sự kiện Bullish 7 ngày qua chứa từ khoá cầu.' : 'Bullish events in past 7 days with demand keywords.'}
            </li>
            <li>
              <span className="font-bold">Producer Cost</span>: {' '}
              {language === 'vi' ? 'Δ% giá Brent 30d → chi phí NSX tác động giá.' : '30d Brent Δ% impact on producer cost.'}
            </li>
            <li>
              <span className="font-bold">Spread</span>: {' '}
              {language === 'vi' ? 'Target − FOB nội bộ (USD/tấn).' : 'Target price minus internal FOB (USD/ton).'}
            </li>
          </ol>
          <div className="flex flex-wrap gap-1.5 pt-1">
            {SOURCE_REFS.map((src, i) => (
              src.url && src.url !== '#'
                ? (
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
                )
                : (
                  <span key={i} className="flex items-center gap-1 text-[10px] text-slate-600 bg-slate-100 border border-slate-200 px-2 py-0.5 rounded-full">
                    <Sparkles className="h-2.5 w-2.5 text-indigo-500" />
                    {src.label}
                  </span>
                )
            ))}
          </div>
        </div>
      </div>

      {/* ============ RIGHT — Composite Matrix ============ */}
      <div className="xl:col-span-3 glass-effect p-6 rounded-2xl border border-neutral-200/70 dark:border-neutral-800/50 shadow-md space-y-6">
        <div className="border-b border-neutral-200/50 dark:border-neutral-800/50 pb-3 flex items-center justify-between">
          <h3 className="text-sm font-extrabold text-neutral-900 dark:text-white uppercase tracking-wider my-0 flex items-center gap-2">
            <BarChart3 className="h-4.5 w-4.5 text-indigo-500" />
            {language === 'vi' ? 'Bảng phân tích điểm số thị trường hot' : 'Hot Market Composite Matrix'}
          </h3>
          {hotWeights && (
            <span className="text-[10px] text-neutral-400 font-bold uppercase tracking-widest">
              {language === 'vi' ? 'Trọng số hiện dùng' : 'Weights in use'}:{' '}
              M{Math.round(hotWeights.margin * 100)}·V{Math.round(hotWeights.volatility * 100)}·D{Math.round(hotWeights.demand * 100)}·P{Math.round(hotWeights.producer_cost * 100)}·S{Math.round(hotWeights.spread * 100)}
            </span>
          )}
        </div>

        {/* Momentum card */}
        {hotMomentum && (
          <Tooltip content={[
            <span key="title" className="font-bold text-indigo-300 block mb-1">{language === 'vi' ? 'Market Momentum (RSI 14 ngày)' : 'Market Momentum (14-day RSI)'}</span>,
            language === 'vi'
              ? <span key="desc" className="text-slate-300 block">RSI (Relative Strength Index) đo độ mạnh yếu của xu hướng giá trong 14 ngày. Cao hơn 70 = Quá mua (BULLISH), Thấp hơn 30 = Quá bán (BEARISH).</span>
              : <span key="desc" className="text-slate-300 block">RSI measures price trend strength over 14 days. Above 70 = Overbought (BULLISH), Below 30 = Oversold (BEARISH).</span>,
            <span key="calc" className="text-slate-400 block mt-1">{language === 'vi' ? 'Tính bằng: ta.momentum.rsi(14) trên chuỗi giá 90 ngày' : 'Computed via ta.momentum.rsi(14) on 90-day price series'}</span>
          ]}>
            <div className="flex flex-wrap gap-4 items-center bg-neutral-50/50 dark:bg-neutral-900/35 p-3 rounded-xl border border-neutral-200/20 dark:border-neutral-800/30 text-xs cursor-help">
              <div className="flex items-center gap-1.5 font-bold text-neutral-600 dark:text-neutral-300">
                <Activity className="h-4 w-4 text-indigo-500 animate-pulse" />
                <span>{language === 'vi' ? 'Xung lượng (14d RSI):' : 'Market Momentum (14d RSI):'}</span>
              </div>
              <div className="flex items-center gap-2.5">
                <span className="font-serif font-extrabold text-indigo-500 text-sm">{hotMomentum.rsi_14}</span>
                <span className={`text-xs font-black px-2 py-0.5 rounded border shadow-sm ${
                  hotMomentum.trend_signal.includes('BULLISH') ? 'bg-emerald-500/10 text-emerald-500 border-emerald-500/20'
                    : hotMomentum.trend_signal.includes('BEARISH') ? 'bg-rose-500/10 text-rose-500 border-rose-500/20'
                      : 'bg-neutral-100 dark:bg-neutral-800 text-neutral-500 border-neutral-200/10'
                }`}>{hotMomentum.trend_signal}</span>
              </div>
              <span className="text-[10px] text-neutral-400 ml-auto italic">
                {language === 'vi'
                  ? 'Tính bằng ta.momentum.rsi(14) trên chuỗi giá 90 ngày.'
                  : 'Computed via ta.momentum.rsi(14) on a 90-day price series.'}
              </span>
            </div>
          </Tooltip>
        )}

        {loading ? (
          <div className="py-20 flex justify-center text-slate-400"><RefreshCw className="h-8 w-8 animate-spin" /></div>
        ) : hotRanking.length === 0 ? (
          <p className="text-center text-slate-400 py-10">
            {language === 'vi' ? 'Thiếu thông tin bảng xếp hạng' : 'No ranking matrix calculated.'}
          </p>
        ) : (
          <div className="space-y-4">
            {hotRanking.map((item) => {
              const isAsean = ['Philippines', 'Indonesia', 'Thailand', 'Vietnam', 'Singapore', 'Malaysia', 'Brunei', 'Cambodia', 'Laos', 'Myanmar'].includes(item.destination_country);
              const isOpen = expandedRow === item.destination_country;
              const bd = item.breakdown || {};
              const evidence = item.evidence || {};
              const rationale = item.rationale || {};
              return (
                <div
                  key={item.destination_country}
                  className={`rounded-xl border transition-all duration-300 ${
                    isOpen
                      ? 'border-indigo-400 bg-indigo-50/30 shadow-md dark:bg-indigo-500/5 dark:border-indigo-500/40'
                      : 'border-neutral-200/40 dark:border-neutral-800/50 bg-neutral-50/40 dark:bg-neutral-900/25 hover:bg-neutral-100/40 dark:hover:bg-neutral-900/35'
                  }`}
                >
                  <button
                    onClick={() => setExpandedRow(isOpen ? null : item.destination_country)}
                    className="w-full p-4 flex flex-col md:flex-row md:items-center justify-between gap-4 text-left focus:outline-none"
                    aria-expanded={isOpen}
                  >
                    <div className="flex items-center gap-3">
                      <Tooltip content={[
                        <span key="title" className="font-bold text-cyan-300 block mb-1">{language === 'vi' ? 'Xếp hạng' : 'Ranking'}</span>,
                        item.rank === 1 ? (language === 'vi'
                          ? <span key="desc" className="text-yellow-400 block">🥇 Thị trường HÀNG ĐẦU - Nên ưu tiên bán hàng</span>
                          : <span key="desc" className="text-yellow-400 block">Top market - Prioritize selling here</span>)
                          : item.rank === 2 ? (language === 'vi'
                            ? <span key="desc" className="text-neutral-400 block">🥈 Thị trường TỐT - Có thể bán</span>
                            : <span key="desc" className="text-neutral-400 block">Good market - Can sell here</span>)
                            : (language === 'vi'
                              ? <span key="desc" className="text-indigo-400 block">Thị trường TIỀM NĂNG - Có thể cân nhắc</span>
                              : <span key="desc" className="text-indigo-400 block">Potential market - Can consider</span>)
                      ]}>
                        <div className={`h-10 w-10 rounded flex items-center justify-center font-black text-sm shrink-0 border cursor-help ${
                          item.rank === 1 ? 'bg-yellow-500/10 text-yellow-600 dark:text-yellow-400 border-yellow-500/20'
                            : item.rank === 2 ? 'bg-neutral-400/10 text-neutral-500 dark:text-neutral-400 border-neutral-450/20'
                              : 'bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 border-indigo-500/20'
                        }`}>#{item.rank}</div>
                      </Tooltip>
                      <div>
                        <h4 className="text-sm font-extrabold text-neutral-900 dark:text-white my-0 flex items-center gap-1.5">
                          {item.destination_country}<MapPin className="h-3.5 w-3.5 text-neutral-400" />
                        </h4>
                        <div className="flex items-center gap-2 mt-0.5 flex-wrap">
                          <span className="text-xs text-neutral-400 uppercase tracking-widest font-semibold block">
                            {isAsean
                              ? (language === 'vi' ? 'Thành viên ASEAN' : 'ASEAN destination')
                              : (language === 'vi' ? 'Thị trường xuất khẩu' : 'Export destination')}
                          </span>
                          {item.percentile_rank && (
                            <>
                              <span className="text-neutral-300 dark:text-neutral-700 text-xs">•</span>
                              <Tooltip content={[
                                <span key="title" className="font-bold text-indigo-300 block mb-1">{language === 'vi' ? 'Phân vị (Percentile Rank)' : 'Percentile Rank'}</span>,
                                language === 'vi'
                                  ? <span key="desc" className="text-slate-300 block">Thị trường này xếp hạng cao hơn {item.percentile_rank}% so với tất cả thị trường khác. Ví dụ: 90% = Tốt hơn 90% thị trường.</span>
                                  : <span key="desc" className="text-slate-300 block">This market ranks higher than {item.percentile_rank}% of all markets. Example: 90% = Better than 90% of markets.</span>
                              ]}>
                                <span className="text-xs font-bold text-indigo-500 bg-indigo-500/5 px-1.5 py-0.2 rounded border border-indigo-500/15 cursor-help">
                                  {language === 'vi' ? `Phân vị: ${item.percentile_rank}%` : `Percentile: ${item.percentile_rank}%`}
                                </span>
                              </Tooltip>
                            </>
                          )}
                          {evidence.price_30d_change_pct != null && (
                            <>
                              <span className="text-neutral-300 dark:text-neutral-700 text-xs">•</span>
                              <Tooltip content={[
                                <span key="title" className="font-bold text-amber-300 block mb-1">{language === 'vi' ? 'Biến động giá 30 ngày' : '30-day Price Change'}</span>,
                                language === 'vi'
                                  ? <span key="desc" className="text-slate-300 block">Thay đổi giá trong 30 ngày qua. Dương (+) = Giá tăng, Âm (-) = Giá giảm.</span>
                                  : <span key="desc" className="text-slate-300 block">Price change over past 30 days. Positive (+) = Price up, Negative (-) = Price down.</span>
                              ]}>
                                <span className={`text-xs font-black px-1.5 py-0.2 rounded border cursor-help ${
                                  evidence.price_30d_change_pct >= 0
                                    ? 'text-emerald-600 bg-emerald-500/5 border-emerald-500/20'
                                    : 'text-rose-600 bg-rose-500/5 border-rose-500/20'
                                }`}>
                                  Δ30d {evidence.price_30d_change_pct >= 0 ? '+' : ''}{evidence.price_30d_change_pct}%
                                </span>
                              </Tooltip>
                            </>
                          )}
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center gap-2 shrink-0">
                      <Tooltip content={[
                        <span key="title" className="font-bold text-indigo-300 block mb-1">{language === 'vi' ? 'Điểm Composite' : 'Composite Score'}</span>,
                        language === 'vi'
                          ? <span key="desc" className="text-slate-300 block">Điểm tổng hợp 5 tiêu chí, đã chuẩn hóa về thang 40-95.</span>
                          : <span key="desc" className="text-slate-300 block">Weighted sum of 5 criteria, normalized to 40-95 scale.</span>
                      ]}>
                        <div className="px-4 py-2.5 bg-neutral-100/60 dark:bg-neutral-900/40 rounded-xl border border-neutral-200/50 dark:border-neutral-800 text-center min-w-[90px] shadow-sm cursor-help">
                          <span className="text-[9px] text-indigo-500 uppercase tracking-widest font-bold block mb-0.5">Composite</span>
                          <span className="text-xl font-serif font-black text-indigo-600 dark:text-indigo-400 leading-none">{item.composite_score}</span>
                        </div>
                      </Tooltip>
                      {isOpen ? <ChevronUp className="h-4 w-4 text-neutral-400" /> : <ChevronDown className="h-4 w-4 text-neutral-400" />}
                    </div>
                  </button>

                  {/* Expanded detail - Evidence-backed analysis */}
                  {isOpen && (
                    <div className="px-4 pb-4 pt-2 animate-fade-in space-y-3">
                      {/* Header with composite score breakdown */}
                      <div className="flex items-center justify-between p-3 bg-indigo-50/50 dark:bg-indigo-500/10 rounded-xl border border-indigo-200/40 dark:border-indigo-500/30">
                        <div className="flex items-center gap-3">
                          <div className="text-center">
                            <span className="text-[10px] text-indigo-500/70 uppercase tracking-wider font-bold block">Composite</span>
                            <span className="text-2xl font-black text-indigo-600 dark:text-indigo-400">{item.composite_score}</span>
                          </div>
                          <div className="h-8 w-px bg-indigo-200/50 dark:bg-indigo-700/50" />
                          <div className="text-[10px] text-indigo-600/70">
                            <span className="font-bold">{language === 'vi' ? 'Trọng số:' : 'Weights:'}</span>{' '}
                            M{hotWeights ? Math.round(hotWeights.margin * 100) : 30}% · V{hotWeights ? Math.round(hotWeights.volatility * 100) : 15}% · D{hotWeights ? Math.round(hotWeights.demand * 100) : 20}% · P{hotWeights ? Math.round(hotWeights.producer_cost * 100) : 15}% · S{hotWeights ? Math.round(hotWeights.spread * 100) : 20}%
                          </div>
                        </div>
                        {item.percentile_rank && (
                          <div className="text-right">
                            <span className="text-[10px] text-indigo-500/70 uppercase tracking-wider block">{language === 'vi' ? 'Phân vị' : 'Percentile'}</span>
                            <span className="text-lg font-black text-indigo-600 dark:text-indigo-400">{item.percentile_rank}%</span>
                          </div>
                        )}
                      </div>

                      {/* 5 Component Scores - Compact evidence cards */}
                      <div className="grid grid-cols-5 gap-2">
                        {COMPONENT_DEFS.map((bar) => {
                          const score = Math.round(bd[bar.key] ?? 0);
                          const scoreColor = score >= 75 ? 'emerald' : score >= 50 ? 'indigo' : 'amber';
                          return (
                            <div key={bar.key} className="p-2 rounded-lg border border-neutral-200/50 dark:border-neutral-800/50 bg-white/60 dark:bg-neutral-900/30 text-center">
                              <div className="text-[9px] uppercase tracking-wider text-neutral-400 font-bold mb-1 truncate">
                                {language === 'vi' ? bar.labelVi : bar.labelEn}
                              </div>
                              <div className={`text-lg font-black text-${scoreColor}-500`}>
                                {score}
                              </div>
                              <div className="w-full bg-neutral-200 dark:bg-neutral-700 h-1 rounded-full mt-1 overflow-hidden">
                                <div className={`bg-${scoreColor}-500 h-full rounded-full`} style={{ width: `${score}%` }} />
                              </div>
                            </div>
                          );
                        })}
                      </div>

                      {/* Evidence justification - Concise */}
                      <div className="p-3 rounded-xl border border-neutral-200/50 dark:border-neutral-800/50 bg-white/60 dark:bg-neutral-900/30 space-y-2">
                        <div className="text-[10px] font-bold text-neutral-400 uppercase tracking-wider mb-2">
                          {language === 'vi' ? '📋 Căn cứ điểm số' : '📋 Score Evidence'}
                        </div>
                        
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-[11px]">
                          {/* Margin evidence */}
                          <div className="flex items-start gap-2">
                            <span className="text-emerald-500 mt-0.5">•</span>
                            <div>
                              <span className="font-semibold text-emerald-600 dark:text-emerald-400">{language === 'vi' ? 'Biên lợi nhuận:' : 'Margin:'}</span>{' '}
                              <span className="text-neutral-600 dark:text-neutral-300">{evidence.avg_margin_usd_per_ton > 0 ? `${evidence.avg_margin_usd_per_ton.toFixed(0)} USD/tấn` : language === 'vi' ? 'Chưa có DDP khả thi' : 'No viable DDP'}</span>
                            </div>
                          </div>
                          
                          {/* Volatility evidence */}
                          <div className="flex items-start gap-2">
                            <span className="text-indigo-500 mt-0.5">•</span>
                            <div>
                              <span className="font-semibold text-indigo-600 dark:text-indigo-400">{language === 'vi' ? 'Biến động cước:' : 'Volatility:'}</span>{' '}
                              <span className="text-neutral-600 dark:text-neutral-300">{evidence.stdev_freight_usd_per_feu > 0 ? `σ = ${evidence.stdev_freight_usd_per_feu} USD/FEU` : language === 'vi' ? 'Thiếu dữ liệu cước' : 'No freight data'}</span>
                            </div>
                          </div>
                          
                          {/* Demand evidence */}
                          <div className="flex items-start gap-2">
                            <span className="text-amber-500 mt-0.5">•</span>
                            <div>
                              <span className="font-semibold text-amber-600 dark:text-amber-400">{language === 'vi' ? 'Tín hiệu cầu:' : 'Demand signals:'}</span>{' '}
                              <span className="text-neutral-600 dark:text-neutral-300">{evidence.demand_event_count > 0 ? `${evidence.demand_event_count} sự kiện (7 ngày)` : language === 'vi' ? 'Không phát hiện' : 'None detected'}</span>
                            </div>
                          </div>
                          
                          {/* Spread evidence */}
                          <div className="flex items-start gap-2">
                            <span className="text-rose-500 mt-0.5">•</span>
                            <div>
                              <span className="font-semibold text-rose-600 dark:text-rose-400">{language === 'vi' ? 'Spread giá:' : 'Price spread:'}</span>{' '}
                              <span className="text-neutral-600 dark:text-neutral-300">
                                {evidence.target_price_usd_per_ton > 0 
                                  ? `${evidence.spread_usd > 0 ? '+' : ''}${evidence.spread_usd?.toFixed(0)} USD/t (Target ${evidence.target_price_usd_per_ton?.toFixed(0)} - FOB ${evidence.fob_avg_usd_per_ton?.toFixed(0)})`
                                  : language === 'vi' ? 'Chưa có dữ liệu' : 'No data'}
                              </span>
                            </div>
                          </div>
                        </div>

                        {/* Producer cost - Brent */}
                        {evidence.brent_delta_pct != null && (
                          <div className="pt-2 border-t border-neutral-200/40 dark:border-neutral-800/40">
                            <div className="flex items-center gap-2 text-[11px]">
                              <span className="text-slate-400">⛽</span>
                              <span className="font-semibold text-slate-600 dark:text-slate-400">{language === 'vi' ? 'Giá dầu Brent:' : 'Brent crude:'}</span>
                              <span className={`font-bold ${evidence.brent_delta_pct >= 0 ? 'text-emerald-500' : 'text-rose-500'}`}>
                                {evidence.brent_delta_pct >= 0 ? '+' : ''}{evidence.brent_delta_pct?.toFixed(1)}%
                              </span>
                              <span className="text-neutral-400">{language === 'vi' ? '(30 ngày)' : '(30 days)'}</span>
                            </div>
                          </div>
                        )}
                      </div>

                      {/* Demand events - if any */}
                      {evidence.demand_event_count > 0 && (
                        <div className="p-2.5 rounded-lg border border-amber-500/20 bg-amber-500/5">
                          <div className="flex items-center gap-2 mb-2">
                            <span className="text-[10px] font-bold text-amber-600 uppercase tracking-wider">
                              {language === 'vi' ? `📈 ${evidence.demand_event_count} tín hiệu cầu thực` : `📈 ${evidence.demand_event_count} real demand signals`}
                            </span>
                          </div>
                          <div className="space-y-1">
                            {(evidence.demand_event_samples || []).map((s, i) => (
                              <div key={i} className="flex items-start gap-2 text-[10px]">
                                <span className="text-amber-500 shrink-0">→</span>
                                <span className="text-neutral-600 dark:text-neutral-300">
                                  <span className="font-semibold text-amber-700 dark:text-amber-400">{s[0]}</span>: {s[1]?.substring(0, 80)}{s[1]?.length > 80 ? '...' : ''}
                                </span>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Data source badge */}
                      <div className="flex items-center gap-2 text-[9px] text-neutral-400">
                        <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                        <span>{language === 'vi' ? 'Dữ liệu cập nhật:' : 'Data updated:'} {new Date().toLocaleDateString('vi-VN')}</span>
                        <span className="text-neutral-300">•</span>
                        <span>{language === 'vi' ? 'Nguồn: DDP, Drewry WCI, EIA Brent' : 'Sources: DDP, Drewry WCI, EIA Brent'}</span>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}

        {!loading && hotRanking.length > 0 && (
          <p className="text-[10px] text-neutral-400 italic flex items-center gap-1.5">
            <Info className="h-3 w-3" />
            {language === 'vi'
              ? 'Bấm vào dòng để xem chi tiết phân tích và tín hiệu cầu.'
              : 'Click on a row to view analysis details and demand signals.'}
          </p>
        )}
      </div>
    </div>
  );
}
