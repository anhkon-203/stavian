import React, { useState, useEffect } from 'react';
import { Info, Activity, Sliders, AlertCircle } from 'lucide-react';
import { marketIntelligenceService } from '../../services/api';

export default function MethodologyTab({ language = 'vi' }) {
  const [marketSnapshot, setMarketSnapshot] = useState(null);

  useEffect(() => {
    const fetchSnapshot = async () => {
      try {
        const data = await marketIntelligenceService.getMarketSnapshot();
        setMarketSnapshot(data);
      } catch (err) { console.error(err); }
    };
    fetchSnapshot();
  }, []);

  const formatNumber = (num) => num ? num.toLocaleString(undefined, { maximumFractionDigits: 2 }) : '0';

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="glass-effect p-6 rounded-2xl border border-neutral-200/50 dark:border-neutral-800/80 shadow-md space-y-4">
        <h3 className="text-lg font-extrabold text-neutral-900 dark:text-white uppercase tracking-wider my-0 flex items-center gap-2">
          <Info className="h-5 w-5 text-indigo-500" />
          {language === 'vi' ? 'Minh Bạch Nguồn Dữ Liệu & Phương Pháp Tính' : 'Data Sources & Calculation Methodology'}
        </h3>
        <p className="text-xs md:text-sm text-neutral-500 dark:text-neutral-400 leading-relaxed my-0 font-medium">
          {language === 'vi' ? 'Để đảm bảo tính trung thực và độ tin cậy trong các quyết định mua/bán, hệ thống công khai nguồn gốc dữ liệu đầu vào, tần suất cập nhật, cùng công thức toán học logic được sử dụng.' : 'To ensure reliability and trustworthiness in decision making, the system discloses input data sources, update frequencies, and mathematical logic.'}
        </p>
      </div>

      <div className="glass-effect p-6 rounded-2xl border border-neutral-200/50 dark:border-neutral-800/80 shadow-md space-y-4">
        <div className="flex justify-between items-center border-b border-neutral-150 dark:border-neutral-800/60 pb-3">
          <h4 className="text-sm font-extrabold text-neutral-900 dark:text-white uppercase tracking-wider my-0 flex items-center gap-2">
            <Activity className="h-4.5 w-4.5 text-indigo-500" />
            {language === 'vi' ? 'Dữ Liệu Thị Trường Thực Tế' : 'Active Real-time Market Snapshot'}
          </h4>
          {marketSnapshot && <span className="text-xs bg-indigo-500/10 text-indigo-600 border border-indigo-500/20 font-extrabold px-2.5 py-0.5 rounded">{language === 'vi' ? `Cập nhật: ${marketSnapshot.date}` : `Synced Date: ${marketSnapshot.date}`}</span>}
        </div>
        {marketSnapshot ? (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-neutral-50/50 dark:bg-neutral-900/40 p-4 rounded-xl border border-neutral-200/20 dark:border-neutral-800/40">
              <span className="text-xs text-neutral-500 font-bold block uppercase tracking-wide">Dầu thô Brent</span>
              <span className="text-lg font-serif font-black text-neutral-800 dark:text-neutral-200 block mt-1">${formatNumber(marketSnapshot.values.price_brent)} <span className="text-xs font-normal font-sans text-neutral-400">/ bbl</span></span>
              <span className="text-xs text-neutral-400 block mt-2">{language === 'vi' ? 'Nguồn:' : 'Source:'} {marketSnapshot.sources.price_brent}</span>
            </div>
            <div className="bg-neutral-50/50 dark:bg-neutral-900/40 p-4 rounded-xl border border-neutral-200/20 dark:border-neutral-800/40">
              <span className="text-xs text-neutral-500 font-bold block uppercase tracking-wide">USD/VND</span>
              <span className="text-lg font-serif font-black text-neutral-800 dark:text-neutral-200 block mt-1">{formatNumber(marketSnapshot.values.usd_vnd)} <span className="text-xs font-normal font-sans text-neutral-400">VND</span></span>
              <span className="text-xs text-neutral-400 block mt-2">{language === 'vi' ? 'Nguồn:' : 'Source:'} {marketSnapshot.sources.usd_vnd}</span>
            </div>
            <div className="bg-neutral-50/50 dark:bg-neutral-900/40 p-4 rounded-xl border border-neutral-200/20 dark:border-neutral-800/40">
              <span className="text-xs text-neutral-500 font-bold block uppercase tracking-wide">PP</span>
              <span className="text-lg font-serif font-black text-neutral-800 dark:text-neutral-200 block mt-1">${formatNumber(marketSnapshot.values.price_pp)} <span className="text-xs font-normal font-sans text-neutral-400">/ tấn</span></span>
              <span className="text-xs text-neutral-400 block mt-2">{language === 'vi' ? 'Nguồn:' : 'Source:'} {marketSnapshot.sources.price_pp}</span>
            </div>
            <div className="bg-neutral-50/50 dark:bg-neutral-900/40 p-4 rounded-xl border border-neutral-200/20 dark:border-neutral-800/40">
              <span className="text-xs text-neutral-500 font-bold block uppercase tracking-wide">Freight</span>
              <span className="text-lg font-serif font-black text-neutral-800 dark:text-neutral-200 block mt-1">${formatNumber(marketSnapshot.values.freight_index)} <span className="text-xs font-normal font-sans text-neutral-400">/ FEU</span></span>
              <span className="text-xs text-neutral-400 block mt-2">{language === 'vi' ? 'Nguồn:' : 'Source:'} {marketSnapshot.sources.freight_index}</span>
            </div>
          </div>
        ) : <p className="text-xs text-neutral-500 text-center py-4">{language === 'vi' ? 'Đang tải snapshot thị trường...' : 'Loading market snapshot...'}</p>}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="glass-effect p-6 rounded-2xl border border-neutral-200/50 dark:border-neutral-800/80 shadow-md space-y-4">
          <h4 className="text-sm font-extrabold text-neutral-900 dark:text-white uppercase tracking-wider my-0 flex items-center gap-2 border-b border-neutral-100 dark:border-neutral-800 pb-3"><Sliders className="h-4.5 w-4.5 text-indigo-500" />{language === 'vi' ? 'Ngưỡng Phân Loại' : 'Recommendation Thresholds'}</h4>
          <div className="space-y-3 text-xs leading-relaxed text-neutral-500 dark:text-neutral-400">
            <div className="p-3 bg-emerald-500/5 rounded-xl border border-emerald-500/10"><span className="text-xs font-black bg-emerald-500/10 text-emerald-600 border border-emerald-500/20 px-2 py-0.5 rounded">LONG</span><span className="font-extrabold text-neutral-800 dark:text-neutral-200 block mt-1">{language === 'vi' ? 'MUA & TÍCH LŨY (Margin > $50/Tấn)' : 'BUY & ACCUMULATE (Margin > $50/Ton)'}</span></div>
            <div className="p-3 bg-amber-500/5 rounded-xl border border-amber-500/10"><span className="text-xs font-black bg-amber-500/10 text-amber-600 border border-amber-500/20 px-2 py-0.5 rounded">HOLD</span><span className="font-extrabold text-neutral-800 dark:text-neutral-200 block mt-1">{language === 'vi' ? 'GIỮ & QUAN SÁT (Margin -$20 đến $50/Tấn)' : 'HOLD & OBSERVE (Margin -$20 to $50/Ton)'}</span></div>
            <div className="p-3 bg-rose-500/5 rounded-xl border border-rose-500/10"><span className="text-xs font-black bg-rose-500/10 text-rose-600 border border-rose-500/20 px-2 py-0.5 rounded">SHORT</span><span className="font-extrabold text-neutral-800 dark:text-neutral-200 block mt-1">{language === 'vi' ? 'XẢ HÀNG / THU HẸP (Margin < -$20/Tấn)' : 'SELL / LIQUIDATE (Margin < -$20/Ton)'}</span></div>
          </div>
        </div>
        <div className="glass-effect p-6 rounded-2xl border border-neutral-200/50 dark:border-neutral-800/80 shadow-md space-y-4">
          <h4 className="text-sm font-extrabold text-neutral-900 dark:text-white uppercase tracking-wider my-0 flex items-center gap-2 border-b border-neutral-100 dark:border-neutral-800 pb-3"><AlertCircle className="h-4.5 w-4.5 text-indigo-500" />{language === 'vi' ? 'Tuyên Bố Miễn Trừ' : 'Disclaimers'}</h4>
          {marketSnapshot ? (
            <div className="space-y-3.5 text-xs text-neutral-500 dark:text-neutral-400 leading-normal font-medium">
              <div className="flex items-start gap-2.5"><span className="h-1.5 w-1.5 bg-indigo-500 rounded-full mt-1.5 shrink-0"></span><p className="my-0 text-neutral-600 dark:text-neutral-400"><strong>{language === 'vi' ? 'Giá Nhựa DCE Futures:' : 'DCE Resins Futures:'}</strong> {marketSnapshot.disclaimers.resins}</p></div>
              <div className="flex items-start gap-2.5"><span className="h-1.5 w-1.5 bg-indigo-500 rounded-full mt-1.5 shrink-0"></span><p className="my-0 text-neutral-600 dark:text-neutral-400"><strong>{language === 'vi' ? 'Chỉ Chỉ Số Cước Tàu BDRY:' : 'BDRY Freight Index:'}</strong> {marketSnapshot.disclaimers.freight}</p></div>
              <div className="flex items-start gap-2.5"><span className="h-1.5 w-1.5 bg-indigo-500 rounded-full mt-1.5 shrink-0"></span><p className="my-0 text-neutral-600 dark:text-neutral-400"><strong>{language === 'vi' ? 'Nguồn Brent & FRED:' : 'FRED Oil & Macro:'}</strong> {marketSnapshot.disclaimers.brent}</p></div>
            </div>
          ) : <p className="text-xs text-neutral-500 text-center py-4">{language === 'vi' ? 'Đang tải thông tin disclaimer...' : 'Loading disclaimers...'}</p>}
        </div>
      </div>
    </div>
  );
}
