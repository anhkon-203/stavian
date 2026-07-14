import React, { useState, useEffect } from 'react';
import { Ship, RefreshCw } from 'lucide-react';
import { marketIntelligenceService } from '../../services/api';

export default function FreightTab({ language = 'vi' }) {
  const [freightRates, setFreightRates] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const fetchFreight = async () => {
      setLoading(true);
      try {
        const data = await marketIntelligenceService.getFreightRates();
        setFreightRates(data);
      } catch (err) { console.error(err); }
      setLoading(false);
    };
    fetchFreight();
  }, []);

  const formatNumber = (num) => num ? num.toLocaleString(undefined, { maximumFractionDigits: 2 }) : '0';

  return (
    <div className="glass-effect p-6 rounded-2xl border border-neutral-200/50 dark:border-neutral-800/80 shadow-md animate-fade-in space-y-6">
      <div className="border-b border-neutral-100 dark:border-neutral-850 pb-3">
        <h3 className="text-sm font-extrabold text-neutral-900 dark:text-white uppercase tracking-wider my-0 flex items-center gap-2">
          <Ship className="h-4.5 w-4.5 text-indigo-500" />
          {language === 'vi' ? 'Bảng Cước Vận Tải Logistics Theo Tuyến' : 'Ocean Freight Rates Logistics Board'}
        </h3>
      </div>
      {loading ? (
        <div className="py-20 flex justify-center text-slate-400"><RefreshCw className="h-8 w-8 animate-spin" /></div>
      ) : freightRates.length === 0 ? (
        <p className="text-center text-slate-400 py-10">{language === 'vi' ? 'Không tìm thấy thông tin cước.' : 'No freight rates available.'}</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs md:text-sm">
            <thead>
              <tr className="border-b border-neutral-200 dark:border-neutral-800/80 text-neutral-500 dark:text-neutral-500 font-extrabold uppercase tracking-wider">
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
                  <td className="py-4 pl-4 font-bold text-neutral-900 dark:text-white flex items-center gap-2"><span className="h-2 w-2 bg-indigo-500 rounded-full"></span>{rate.origin_warehouse_code}</td>
                  <td className="py-4 font-bold">{rate.destination_country}</td>
                  <td className="py-4 text-neutral-500 dark:text-neutral-400 font-semibold">{rate.multiplier}</td>
                  <td className="py-4 text-neutral-400">{rate.snapshot_date}</td>
                  <td className="py-4 text-right pr-4 font-serif font-black text-indigo-600 dark:text-indigo-400 text-base">${formatNumber(rate.computed_rate_usd_per_feu)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
