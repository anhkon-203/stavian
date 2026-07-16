/**
 * DataLakeTab.jsx — Sprint 4 rebuild
 *
 * Tab mới để xem trực quan "glass box" data lake:
 * - Thống kê records theo source/commodity/basis.
 * - Bảng prices với filter (commodity, basis, source, date range).
 * - YQN scraper status card.
 *
 * Mục tiêu: tăng trust cho POC — người dùng thấy dữ liệu từ đâu đến.
 */
import React, { useState, useEffect, useMemo } from 'react';
import {
  Database, Filter, RefreshCw, ExternalLink, Info,
  TrendingUp, TrendingDown, AlertCircle, CheckCircle2,
  ChevronDown, ChevronUp, BarChart3
} from 'lucide-react';

const API = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api';

async function apiGet(path, params = {}) {
  const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v != null));
  const url = qs.size ? `${API}${path}?${qs}` : `${API}${path}`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${path}: ${res.status}`);
  return res.json();
}

const SOURCE_COLORS = {
  internal: 'bg-emerald-500/10 text-emerald-600 border-emerald-500/20',
  icis:     'bg-indigo-500/10  text-indigo-600 border-indigo-500/20',
  platt:    'bg-amber-500/10   text-amber-600  border-amber-500/20',
  rss:      'bg-cyan-500/10   text-cyan-600   border-cyan-500/20',
  manual:   'bg-slate-500/10  text-slate-600  border-slate-500/20',
};
const SOURCE_LABELS = {
  internal: 'Internal (Book2)',
  icis:    'ICIS Report',
  platt:   'Platts/Polymerscan',
  rss:     'RSS Feed',
  manual:  'Manual',
};

function SourceBadge({ source }) {
  const cls = SOURCE_COLORS[source] || SOURCE_COLORS.manual;
  return (
    <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded border ${cls}`}>
      {SOURCE_LABELS[source] || source}
    </span>
  );
}

function OutlierBadge({ flagged }) {
  if (!flagged) return null;
  return (
    <span className="text-[9px] font-bold px-1.5 py-0.5 rounded bg-rose-500/10 text-rose-600 border border-rose-500/20">
      OUTLIER
    </span>
  );
}

export default function DataLakeTab({ language = 'vi' }) {
  const [summary, setSummary] = useState(null);
  const [prices, setPrices] = useState([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(false);
  const [fetchError, setFetchError] = useState(null);

  // Filters
  const [fCommodity, setFCommodity] = useState('');
  const [fBasis, setFBasis] = useState('');
  const [fSource, setFSource] = useState('');
  const [fMinDate, setFMinDate] = useState('');
  const [fMaxDate, setFMaxDate] = useState('');
  const [LIMIT] = useState(50);

  const [showSummary, setShowSummary] = useState(true);

  const fetchSummary = async () => {
    try {
      const data = await apiGet('/data-lake/summary');
      setSummary(data);
    } catch (e) {
      console.error(e);
    }
  };

  const fetchPrices = async (off = 0) => {
    setLoading(true);
    setFetchError(null);
    try {
      const data = await apiGet('/data-lake/prices', {
        commodity: fCommodity || undefined,
        basis: fBasis || undefined,
        source: fSource || undefined,
        min_date: fMinDate || undefined,
        max_date: fMaxDate || undefined,
        limit: LIMIT,
        offset: off,
      });
      setPrices(data.prices || []);
      setTotal(data.total || 0);
    } catch (e) {
      setFetchError(e.message);
    }
    setLoading(false);
  };

  useEffect(() => {
    fetchSummary();
  }, []);

  useEffect(() => {
    setOffset(0);
    fetchPrices(0);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fCommodity, fBasis, fSource, fMinDate, fMaxDate]);

  const totalPages = Math.ceil(total / LIMIT);

  return (
    <div className="space-y-6 animate-fade-in">
      {/* ── Header ─────────────────────────────────────────────── */}
      <div className="glass-effect p-5 rounded-2xl border border-slate-200 dark:border-slate-800/80 flex items-center justify-between">
        <div className="flex items-center gap-3 text-slate-900 dark:text-white font-extrabold text-sm tracking-wide">
          <Database className="h-4 w-4 text-indigo-500" />
          {language === 'vi' ? 'DATA LAKE' : 'DATA LAKE'}
          <span className="text-[11px] font-bold text-slate-500 bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 px-2 py-0.5 rounded-full">
            {total.toLocaleString()} {language === 'vi' ? 'dòng' : 'rows'}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => { fetchSummary(); fetchPrices(0); }}
            className="p-2 rounded-xl bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 text-slate-600 transition"
            title={language === 'vi' ? 'Làm mới' : 'Refresh'}
          >
            <RefreshCw className="h-4 w-4" />
          </button>
          <button
            onClick={() => setShowSummary(v => !v)}
            className="flex items-center gap-1.5 px-3 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 text-xs font-bold text-slate-600 transition"
          >
            <BarChart3 className="h-3.5 w-3.5" />
            {language === 'vi' ? 'Tóm tắt' : 'Summary'}
            {showSummary ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
          </button>
        </div>
      </div>

      {/* ── Summary Cards ──────────────────────────────────────── */}
      {showSummary && summary && (
        <div className="animate-fade-in">
          {/* Total row */}
          <div className="flex items-center gap-3 p-4 bg-indigo-50 dark:bg-indigo-500/10 rounded-xl border border-indigo-200 dark:border-indigo-500/20 mb-4">
            <Database className="h-5 w-5 text-indigo-500 shrink-0" />
            <span className="text-sm font-extrabold text-indigo-700 dark:text-indigo-300">
              {language === 'vi'
                ? `Tổng cộng ${summary.total_records.toLocaleString()} dòng từ ${(summary.breakdown || []).length} nguồn/commodity/basis`
                : `Total ${summary.total_records.toLocaleString()} rows from ${(summary.breakdown || []).length} source/commodity/basis combinations`}
            </span>
          </div>

          {/* Breakdown grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {(summary.breakdown || []).map((row, idx) => (
              <div key={idx} className="glass-effect rounded-xl p-4 border border-slate-200/60 dark:border-slate-800/50 hover:shadow-sm transition">
                <div className="flex items-center justify-between mb-3">
                  <SourceBadge source={row.source} />
                  <span className="text-2xl font-black text-slate-700 dark:text-slate-200">
                    {row.record_count.toLocaleString()}
                  </span>
                </div>
                <div className="space-y-1">
                  <div className="text-[11px] text-slate-500 font-semibold">
                    {row.commodity} <span className="text-slate-400">·</span> {row.basis}
                  </div>
                  <div className="text-[10px] text-slate-400">
                    {language === 'vi' ? 'Dòng' : 'Rows'}: {row.record_count.toLocaleString()}
                  </div>
                </div>
              </div>
            ))}
            {(summary.breakdown || []).length === 0 && (
              <div className="col-span-full text-center py-10 text-slate-400 text-sm border border-dashed border-slate-200 rounded-xl">
                {language === 'vi' ? 'Chưa có dữ liệu trong price_unified. Chạy script import để nạp dữ liệu.' : 'No data in price_unified. Run ingestion scripts to populate data.'}
              </div>
            )}
          </div>
        </div>
      )}

      {/* ── Filters ────────────────────────────────────────────── */}
      <div className="glass-effect p-4 rounded-2xl border border-slate-200 dark:border-slate-800/80">
        <div className="flex items-center gap-2 mb-3 text-xs font-bold text-slate-500 uppercase tracking-wider">
          <Filter className="h-3.5 w-3.5" />
          {language === 'vi' ? 'Bộ lọc' : 'Filters'}
        </div>
        <div className="flex flex-wrap gap-3">
          <input
            value={fCommodity}
            onChange={e => setFCommodity(e.target.value)}
            placeholder={language === 'vi' ? 'Commodity (e.g. pp_raffia)' : 'Commodity'}
            className="px-3 py-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs font-semibold focus:outline-none focus:border-indigo-500 w-40"
          />
          <input
            value={fBasis}
            onChange={e => setFBasis(e.target.value)}
            placeholder={language === 'vi' ? 'Basis (e.g. CFR FE Asia)' : 'Basis'}
            className="px-3 py-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs font-semibold focus:outline-none focus:border-indigo-500 w-40"
          />
          <select
            value={fSource}
            onChange={e => setFSource(e.target.value)}
            className="px-3 py-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs font-semibold focus:outline-none focus:border-indigo-500"
          >
            <option value="">{language === 'vi' ? 'Mọi nguồn' : 'All sources'}</option>
            {Object.entries(SOURCE_LABELS).map(([k, v]) => (
              <option key={k} value={k}>{v}</option>
            ))}
          </select>
          <input
            type="date"
            value={fMinDate}
            onChange={e => setFMinDate(e.target.value)}
            className="px-3 py-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs font-semibold focus:outline-none focus:border-indigo-500"
          />
          <span className="text-slate-400 self-center text-xs">→</span>
          <input
            type="date"
            value={fMaxDate}
            onChange={e => setFMaxDate(e.target.value)}
            className="px-3 py-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs font-semibold focus:outline-none focus:border-indigo-500"
          />
        </div>
      </div>

      {/* ── Table ───────────────────────────────────────────── */}
      <div className="glass-effect rounded-2xl border border-slate-200 dark:border-slate-800/80 overflow-hidden">
        {loading ? (
          <div className="py-20 flex justify-center text-slate-400">
            <RefreshCw className="h-6 w-6 animate-spin" />
          </div>
        ) : fetchError ? (
          <div className="py-10 text-center text-rose-500 text-sm flex items-center justify-center gap-2">
            <AlertCircle className="h-4 w-4" />
            {language === 'vi' ? 'Lỗi kết nối backend:' : 'Backend connection error:'} {fetchError}
          </div>
        ) : prices.length === 0 ? (
          <div className="py-10 text-center text-slate-400 text-sm">
            {language === 'vi' ? 'Không có dòng nào phù hợp bộ lọc.' : 'No rows match the current filters.'}
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="bg-slate-50 dark:bg-slate-900/50 border-b border-slate-200 dark:border-slate-800">
                    {['Date', language === 'vi' ? 'Hàng hóa' : 'Commodity', 'Grade', 'Basis', 'Origin',
                      language === 'vi' ? 'Giá thấp' : 'Low', language === 'vi' ? 'Giá cao' : 'High',
                      language === 'vi' ? 'Giá giữa' : 'Mid', language === 'vi' ? 'Nguồn' : 'Source',
                      'Outlier'].map(h => (
                      <th key={h} className="px-3 py-2.5 text-left font-bold text-slate-500 uppercase tracking-widest whitespace-nowrap">
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {prices.map((row, i) => (
                    <tr key={row.id} className={`border-b border-slate-100 dark:border-slate-800/50 hover:bg-slate-50/50 transition ${i % 2 === 0 ? '' : 'bg-slate-50/30 dark:bg-slate-900/10'}`}>
                      <td className="px-3 py-2 font-mono font-medium text-slate-700 dark:text-slate-300 whitespace-nowrap">
                        {row.assess_date}
                      </td>
                      <td className="px-3 py-2 font-bold text-slate-700 dark:text-slate-200">
                        {row.commodity}
                      </td>
                      <td className="px-3 py-2 text-slate-500">
                        {row.grade || '—'}
                      </td>
                      <td className="px-3 py-2 text-slate-600 dark:text-slate-400 max-w-[140px] truncate" title={row.basis}>
                        {row.basis}
                      </td>
                      <td className="px-3 py-2 text-slate-500">
                        {row.origin || '—'}
                      </td>
                      <td className="px-3 py-2 font-mono text-slate-700 dark:text-slate-200 whitespace-nowrap">
                        {row.price_low != null ? `$${row.price_low.toLocaleString()}` : '—'}
                      </td>
                      <td className="px-3 py-2 font-mono text-slate-700 dark:text-slate-200 whitespace-nowrap">
                        {row.price_high != null ? `$${row.price_high.toLocaleString()}` : '—'}
                      </td>
                      <td className="px-3 py-2">
                        {row.price_mid != null ? (
                          <span className="font-black text-indigo-600 dark:text-indigo-400 font-mono">
                            ${row.price_mid.toLocaleString()}
                          </span>
                        ) : '—'}
                      </td>
                      <td className="px-3 py-2">
                        <SourceBadge source={row.source} />
                      </td>
                      <td className="px-3 py-2">
                        <OutlierBadge flagged={row.is_outlier_flagged} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Pagination */}
            {totalPages > 1 && (
              <div className="flex items-center justify-between px-4 py-3 border-t border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/30">
                <span className="text-[11px] text-slate-500 font-semibold">
                  {offset + 1}–{Math.min(offset + LIMIT, total)} / {total.toLocaleString()}
                </span>
                <div className="flex items-center gap-2">
                  <button
                    disabled={offset === 0}
                    onClick={() => { const n = Math.max(0, offset - LIMIT); setOffset(n); fetchPrices(n); }}
                    className="px-3 py-1.5 rounded-lg bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-xs font-bold disabled:opacity-30 hover:bg-slate-100 transition"
                  >
                    {language === 'vi' ? '← Trước' : '← Prev'}
                  </button>
                  <span className="text-xs text-slate-500 font-semibold">
                    {Math.floor(offset / LIMIT) + 1} / {totalPages}
                  </span>
                  <button
                    disabled={offset + LIMIT >= total}
                    onClick={() => { const n = offset + LIMIT; setOffset(n); fetchPrices(n); }}
                    className="px-3 py-1.5 rounded-lg bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-xs font-bold disabled:opacity-30 hover:bg-slate-100 transition"
                  >
                    {language === 'vi' ? 'Sau →' : 'Next →'}
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </div>

      {/* ── Legend / Info ───────────────────────────────────── */}
      <div className="flex flex-wrap gap-4 items-start text-[11px] text-slate-400">
        <div className="flex items-center gap-1.5">
          <Info className="h-3 w-3 shrink-0" />
          <span>{language === 'vi' ? 'Data Lake = bảng price_unified, ghi nhận giá từ nhiều nguồn.' : 'Data Lake = price_unified table, records from multiple sources.'}</span>
        </div>
        {Object.entries(SOURCE_LABELS).map(([k, label]) => (
          <div key={k} className="flex items-center gap-1.5">
            <SourceBadge source={k} />
            <span>{label}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
