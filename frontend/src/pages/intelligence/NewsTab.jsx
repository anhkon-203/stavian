import React, { useState, useEffect, useRef } from 'react';
import {
  UploadCloud, Search, Filter, FileText, Calendar, MapPin,
  CheckCircle, AlertCircle, Info, RefreshCw
} from 'lucide-react';
import { documentService } from '../../services/api';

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

export default function NewsTab({ language = 'vi' }) {
  const [events, setEvents] = useState([]);
  const [searchTerm, setSearchTerm] = useState('');
  const [filterCommodity, setFilterCommodity] = useState('All');
  const [filterImpact, setFilterImpact] = useState('All');
  const [filterSeverity, setFilterSeverity] = useState('All');
  const [showFilters, setShowFilters] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [uploadState, setUploadState] = useState('idle');
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadedFileName, setUploadedFileName] = useState('');
  const [loading, setLoading] = useState(false);
  const fileInputRef = useRef(null);

  useEffect(() => {
    const fetchNews = async () => {
      setLoading(true);
      try {
        const data = await documentService.getEvents();
        setEvents(data.sort((a, b) => new Date(b.date) - new Date(a.date)));
      } catch (err) {
        console.error(err);
      }
      setLoading(false);
    };
    fetchNews();
  }, []);

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') setDragActive(true);
    else if (e.type === 'dragleave') setDragActive(false);
  };

  const handleDrop = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      const file = e.dataTransfer.files[0];
      if (file.type === 'application/pdf') await uploadFile(file);
      else alert(language === 'vi' ? 'Vui lòng chỉ tải lên tệp PDF.' : 'Please upload a PDF file only.');
    }
  };

  const handleFileInput = async (e) => {
    if (e.target.files && e.target.files[0]) await uploadFile(e.target.files[0]);
  };

  const uploadFile = async (file) => {
    setUploadedFileName(file.name);
    setUploadState('uploading');
    setUploadProgress(10);
    const interval = setInterval(() => {
      setUploadProgress(prev => {
        if (prev >= 90) { clearInterval(interval); return 90; }
        return prev + 15;
      });
    }, 300);
    try {
      const res = await documentService.uploadPdf(file);
      clearInterval(interval);
      setUploadProgress(100);
      setUploadState('success');
      if (res.event) setEvents(prev => [res.event, ...prev]);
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
    if (evDate < cutoffDate || evDate > today) return false;

    const matchesSearch =
      ev.summary.toLowerCase().includes(searchTerm.toLowerCase()) ||
      ev.commodity.toLowerCase().includes(searchTerm.toLowerCase()) ||
      ev.region.toLowerCase().includes(searchTerm.toLowerCase()) ||
      ev.eventType.toLowerCase().includes(searchTerm.toLowerCase());

    const matchesCommodity =
      filterCommodity === 'All' ||
      ev.commodity.toLowerCase().includes(filterCommodity.toLowerCase()) ||
      (filterCommodity === 'All Polymers' && ev.commodity.toLowerCase().includes('polymer'));

    const matchesImpact = filterImpact === 'All' || ev.impact.toLowerCase() === filterImpact.toLowerCase();
    const matchesSeverity = filterSeverity === 'All' || ev.severity.toLowerCase() === filterSeverity.toLowerCase();
    return matchesSearch && matchesCommodity && matchesImpact && matchesSeverity;
  });

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="glass-effect rounded-2xl p-6 border border-slate-200 dark:border-slate-800/80">
        <h3 className="text-sm font-extrabold text-slate-400 dark:text-slate-500 uppercase tracking-widest mb-4">
          {language === 'vi' ? 'Nạp Tài Liệu Phân Tích' : 'Ingest Analytics Report'}
        </h3>
        <div
          onDragEnter={handleDrag}
          onDragOver={handleDrag}
          onDragLeave={handleDrag}
          onDrop={handleDrop}
          onClick={() => fileInputRef.current?.click()}
          className={`border-2 border-dashed rounded-2xl p-10 flex flex-col items-center justify-center cursor-pointer transition-all ${
            dragActive ? 'border-indigo-500 bg-indigo-500/5' : 'border-slate-300 dark:border-slate-700/60 hover:border-indigo-500 dark:hover:border-indigo-500/50 hover:bg-slate-50/50 dark:hover:bg-slate-800/10'
          }`}
        >
          <input type="file" ref={fileInputRef} onChange={handleFileInput} accept=".pdf" className="hidden" />
          {uploadState === 'idle' && (
            <>
              <div className="p-4 bg-indigo-500/10 rounded-full text-indigo-500 mb-4 animate-bounce"><FileText className="h-8 w-8" /></div>
              <p className="text-slate-700 dark:text-slate-200 font-semibold text-sm text-center">
                {language === 'vi' ? 'Kéo thả file báo cáo PDF vào đây, hoặc' : 'Drag and drop your PDF market report here, or'} <span className="text-indigo-500 hover:underline">{language === 'vi' ? 'chọn tệp' : 'browse'}</span>
              </p>
              <p className="text-slate-400 dark:text-slate-500 text-xs mt-2">PDF (max 25MB)</p>
            </>
          )}
          {uploadState === 'uploading' && (
            <div className="w-full max-w-md flex flex-col items-center py-4">
              <FileText className="h-10 w-10 text-indigo-500 animate-pulse mb-3" />
              <p className="text-sm font-semibold text-slate-700 dark:text-slate-300 text-center">{language === 'vi' ? 'Đang phân tích' : 'Processing'} {uploadedFileName}...</p>
              <div className="w-full bg-slate-200 dark:bg-slate-700 rounded-full h-1.5 mt-4 overflow-hidden">
                <div className="bg-indigo-600 h-1.5 rounded-full transition-all duration-300" style={{ width: `${uploadProgress}%` }} />
              </div>
              <p className="text-xs text-slate-400 dark:text-slate-500 mt-2">{language === 'vi' ? 'AI đang trích xuất sự kiện...' : 'AI is extracting events...'}</p>
            </div>
          )}
          {uploadState === 'success' && (
            <div className="flex flex-col items-center py-4 text-center">
              <div className="p-3 bg-emerald-500/10 rounded-full text-emerald-500 mb-3"><CheckCircle className="h-8 w-8" /></div>
              <p className="text-sm font-bold text-slate-800 dark:text-emerald-400">{language === 'vi' ? 'Nạp tài liệu thành công!' : 'Extracted Successfully!'}</p>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 max-w-sm">{language === 'vi' ? 'Các sự kiện mới đã được thêm vào timeline.' : 'New events added to your timeline.'}</p>
            </div>
          )}
          {uploadState === 'error' && (
            <div className="flex flex-col items-center py-4 text-center">
              <div className="p-3 bg-rose-500/10 rounded-full text-rose-500 mb-3"><AlertCircle className="h-8 w-8" /></div>
              <p className="text-sm font-bold text-rose-500">{language === 'vi' ? 'Xử lý thất bại' : 'Upload Failed'}</p>
              <p className="text-xs text-slate-400 mt-1">{language === 'vi' ? 'Vui lòng thử lại sau.' : 'Please try again later.'}</p>
            </div>
          )}
        </div>
      </div>

      <div className="space-y-4">
        <div className="glass-effect p-4 rounded-2xl border border-slate-200 dark:border-slate-800/80">
          <div className="flex flex-col xl:flex-row xl:items-center justify-between gap-4">
            <div className="relative w-full xl:w-96 flex items-center gap-2">
              <Search className="absolute left-3.5 top-3 h-4.5 w-4.5 text-slate-400" />
              <input type="text" placeholder={language === 'vi' ? 'Tìm kiếm sự kiện...' : 'Search events...'} value={searchTerm} onChange={(e) => setSearchTerm(e.target.value)} className="flex-1 pl-10 pr-4 py-2 text-sm bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-slate-950 dark:text-white focus:outline-none focus:border-indigo-500" />
              <button onClick={() => setShowFilters(v => !v)} className="xl:hidden ml-2 p-2 rounded-xl bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 flex items-center gap-1 text-xs font-semibold"><Filter className="h-3.5 w-3.5" />Lọc</button>
            </div>
            <div className={`${showFilters ? 'flex' : 'hidden xl:flex'} flex-wrap items-center gap-3`}>
              <div className="flex items-center gap-1 text-xs text-slate-400 font-bold mr-1"><Filter className="h-3.5 w-3.5" />{language === 'vi' ? 'BỘ LỌC:' : 'FILTERS:'}</div>
              {[{value: filterCommodity, set: setFilterCommodity, options: commodityOptions}, {value: filterImpact, set: setFilterImpact, options: impactOptions}, {value: filterSeverity, set: setFilterSeverity, options: severityOptions}].map(({value, set, options}) => (
                <select key={value} value={value} onChange={(e) => set(e.target.value)} className="px-3 py-1.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-850 rounded-xl text-xs font-semibold focus:outline-none focus:border-indigo-500">
                  {options.map(opt => <option key={opt.value} value={opt.value}>{opt.label}</option>)}
                </select>
              ))}
            </div>
          </div>
        </div>

        {loading ? (
          <div className="py-20 flex justify-center text-slate-400"><RefreshCw className="h-8 w-8 animate-spin" /></div>
        ) : filteredEvents.length === 0 ? (
          <div className="glass-effect rounded-2xl py-16 text-center text-slate-500 border border-dashed border-slate-200 dark:border-slate-700/50"><Info className="h-8 w-8 text-slate-400 mx-auto mb-2" /><p className="font-semibold text-sm">{language === 'vi' ? 'Không tìm thấy dữ liệu phù hợp.' : 'No matching data.'}</p></div>
        ) : (
          <div className="space-y-4">
            {filteredEvents.map((ev) => (
              <div key={ev.id} className={`glass-effect rounded-2xl p-5 hover-scale border border-slate-200 dark:border-slate-800 transition-all ${getBorderColor(ev.impact)}`}>
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 mb-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-bold text-xs text-indigo-600 dark:text-indigo-400 bg-indigo-500/10 px-2.5 py-0.5 rounded-lg border border-indigo-500/20">{ev.commodity}</span>
                    <span className="text-slate-400 text-xs flex items-center gap-1"><MapPin className="h-3.5 w-3.5" />{ev.region}</span>
                    <span className="text-slate-400 text-xs flex items-center gap-1"><Calendar className="h-3.5 w-3.5" />{ev.date}</span>
                  </div>
                  <div className="flex items-center gap-2">{getSeverityBadge(ev.severity)}{getImpactBadge(ev.impact)}</div>
                </div>
                <div className="flex items-start gap-3">
                  <div className="p-2 bg-slate-100 dark:bg-slate-800 rounded-xl text-slate-500 dark:text-slate-400 shrink-0"><FileText className="h-4.5 w-4.5" /></div>
                  <div>
                    <h4 className="text-sm font-bold text-slate-900 dark:text-white my-0">{ev.eventType}</h4>
                    <p className="text-xs md:text-sm text-slate-600 dark:text-slate-400 mt-1 leading-relaxed">{ev.summary}</p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
