import { useState, useEffect } from 'react';
import { Upload, Plus, Table, CheckCircle, AlertCircle, Bell, Trash2, FileSpreadsheet, FileText, Download } from 'lucide-react';
import { dataService, alertService } from '../services/api';

const FIELDS = [
  { key: 'price_pp', label: 'PP Resin (USD/ton)' },
  { key: 'price_pe', label: 'PE Resin (USD/ton)' },
  { key: 'price_pvc', label: 'PVC Resin (USD/ton)' },
  { key: 'price_brent', label: 'Brent Crude (USD/bbl)' },
  { key: 'price_naphtha', label: 'Naphtha (USD/ton)' },
  { key: 'freight_index', label: 'Freight Index (USD/FEU)' },
  { key: 'usd_vnd', label: 'USD/VND' },
  { key: 'usd_cny', label: 'USD/CNY' },
  { key: 'price_resin_idx', label: 'Resin Index' },
];

export default function DataEntry({ language = 'vi' }) {
  const [date, setDate] = useState(new Date().toISOString().split('T')[0]);
  const [formValues, setFormValues] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [formResult, setFormResult] = useState(null);

  const [uploadFile, setUploadFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState(null);

  const [history, setHistory] = useState([]);
  const [historyLoaded, setHistoryLoaded] = useState(false);

  const [alerts, setAlerts] = useState([]);
  const [alertForm, setAlertForm] = useState({ commodity: 'pp', alert_type: 'above', threshold_value: '', label: '' });
  const [alertSaveStatus, setAlertSaveStatus] = useState(null);

  const loadHistory = async () => {
    try {
      // Fixed: use /data/recent (all commodities) instead of hard-coded PP
      const data = await dataService.getRecentPrices(20);
      setHistory(data);
      setHistoryLoaded(true);
    } catch (e) {
      console.error(e);
    }
  };

  const loadAlerts = async () => {
    try {
      const data = await alertService.listAlerts();
      setAlerts(data.alerts || []);
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => {
    loadHistory();
    loadAlerts();
  }, []);

  const handleFormSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setFormResult(null);
    try {
      const payload = { date };
      let hasNaN = false;
      FIELDS.forEach(({ key }) => {
        const v = formValues[key];
        if (v !== undefined && v !== '') {
          const parsed = parseFloat(v);
          if (isNaN(parsed)) {
            hasNaN = true;
          } else {
            payload[key] = parsed;
          }
        }
      });
      if (hasNaN) {
        setFormResult({ success: false, message: language === 'vi' ? 'Giá trị không hợp lệ — chỉ nhập số' : 'Invalid values — numbers only' });
        setSubmitting(false);
        return;
      }
      const res = await dataEntryService.upsertPrice(payload);
      setFormResult({ success: true, message: `${res.status === 'created' ? 'Đã thêm' : 'Đã cập nhật'} ngày ${res.date}` });
      setFormValues({});
      loadHistory();
      
      // Auto check alerts
      alertService.checkAlerts().catch(console.error);
    } catch (e) {
      setFormResult({ success: false, message: e?.response?.data?.detail || 'Lỗi khi lưu dữ liệu' });
    } finally {
      setSubmitting(false);
    }
  };

  const handleUpload = async () => {
    if (!uploadFile) return;
    setUploading(true);
    setUploadResult(null);
    try {
      const res = await dataService.uploadFile(uploadFile);
      setUploadResult({
        success: true,
        message: `Nhập thành công: ${res.inserted} mới, ${res.updated} cập nhật${res.errors?.length ? `, ${res.errors.length} lỗi` : ''}`,
        errors: res.errors || [],
      });
      setUploadFile(null);
      loadHistory();
      alertService.checkAlerts().catch(console.error);
    } catch (e) {
      setUploadResult({ success: false, message: e?.response?.data?.detail || 'Lỗi khi upload file' });
    } finally {
      setUploading(false);
    }
  };

  const [downloading, setDownloading] = useState(null); // 'excel' | 'pdf' | null

  const handleDownloadSample = async (format) => {
    setDownloading(format);
    try {
      await dataService.downloadExport(format, 'all', 90);
    } catch (e) {
      console.error('Download failed:', e);
    } finally {
      setDownloading(null);
    }
  };

  const handleCreateAlert = async (e) => {
    e.preventDefault();
    if (!alertForm.threshold_value) return;
    setAlertSaveStatus('saving');
    try {
      await alertService.createAlert({
        commodity: alertForm.commodity,
        alert_type: alertForm.alert_type,
        threshold_value: parseFloat(alertForm.threshold_value),
        label: alertForm.label || undefined,
      });
      await loadAlerts();
      setAlertForm({ commodity: 'pp', alert_type: 'above', threshold_value: '', label: '' });
      setAlertSaveStatus('success');
      setTimeout(() => setAlertSaveStatus(null), 3000);
    } catch (err) {
      console.error(err);
      setAlertSaveStatus('error');
      setTimeout(() => setAlertSaveStatus(null), 3000);
    }
  };

  const handleDeleteAlert = async (id) => {
    try {
      await alertService.deleteAlert(id);
      setAlerts(prev => prev.filter(a => a.id !== id));
    } catch (err) {
      console.error(err);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-gray-900">
          {language === 'vi' ? 'Nhập dữ liệu giá' : 'Price Data Entry'}
        </h1>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Manual Form */}
        <div className="glass-effect rounded-2xl p-6 border border-gray-200">
          <div className="flex items-center gap-2 mb-4">
            <Plus className="h-5 w-5 text-indigo-600" />
            <h2 className="font-semibold text-gray-900">
              {language === 'vi' ? 'Nhập thủ công' : 'Manual Entry'}
            </h2>
          </div>

          <form onSubmit={handleFormSubmit} className="space-y-3">
            <div>
              <label className="text-xs text-gray-500 font-medium block mb-1">
                {language === 'vi' ? 'Ngày' : 'Date'} *
              </label>
              <input
                type="date"
                value={date}
                onChange={(e) => setDate(e.target.value)}
                required
                className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:border-indigo-400 bg-white"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              {FIELDS.map(({ key, label }) => (
                <div key={key}>
                  <label className="text-xs text-gray-500 font-medium block mb-1">{label}</label>
                  <input
                    type="number"
                    step="0.01"
                    placeholder="—"
                    value={formValues[key] ?? ''}
                    onChange={(e) => setFormValues(prev => ({ ...prev, [key]: e.target.value }))}
                    className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:border-indigo-400 bg-white"
                  />
                </div>
              ))}
            </div>

            {formResult && (
              <div className={`flex items-center gap-2 text-sm p-3 rounded-lg ${formResult.success ? 'bg-emerald-50 text-emerald-700' : 'bg-rose-50 text-rose-700'}`}>
                {formResult.success ? <CheckCircle className="h-4 w-4" /> : <AlertCircle className="h-4 w-4" />}
                {formResult.message}
              </div>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold rounded-lg transition-colors disabled:opacity-50 cursor-pointer"
            >
              {submitting ? (language === 'vi' ? 'Đang lưu...' : 'Saving...') : (language === 'vi' ? 'Lưu dữ liệu' : 'Save Data')}
            </button>
          </form>
        </div>

        {/* File Upload */}
        <div className="glass-effect rounded-2xl p-6 border border-gray-200">
          <div className="flex items-center gap-2 mb-4">
            <Upload className="h-5 w-5 text-indigo-600" />
            <h2 className="font-semibold text-gray-900">
              {language === 'vi' ? 'Import file CSV/Excel' : 'Import CSV/Excel File'}
            </h2>
          </div>

          {/* Download sample buttons */}
          <div className="flex flex-wrap gap-2 mb-4 p-3 bg-indigo-50/60 rounded-xl border border-indigo-100">
            <span className="text-xs text-gray-500 font-medium self-center shrink-0">
              {language === 'vi' ? 'Tải file mẫu:' : 'Download sample:'}
            </span>
            <button
              id="download-excel"
              onClick={() => handleDownloadSample('excel')}
              disabled={!!downloading}
              className="flex items-center gap-1.5 px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold rounded-lg transition disabled:opacity-50 cursor-pointer"
            >
              <FileSpreadsheet className="h-3.5 w-3.5" />
              {downloading === 'excel' ? '...' : 'Excel (.xlsx)'}
            </button>
            <button
              id="download-pdf"
              onClick={() => handleDownloadSample('pdf')}
              disabled={!!downloading}
              className="flex items-center gap-1.5 px-3 py-1.5 bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold rounded-lg transition disabled:opacity-50 cursor-pointer"
            >
              <FileText className="h-3.5 w-3.5" />
              {downloading === 'pdf' ? '...' : 'PDF Report'}
            </button>
          </div>

          <div className="space-y-4">
            <div
              onClick={() => document.getElementById('fileInput').click()}
              className="border-2 border-dashed border-gray-200 rounded-xl p-8 text-center cursor-pointer hover:border-indigo-300 hover:bg-indigo-50/30 transition-colors"
            >
              <Upload className="h-8 w-8 text-gray-400 mx-auto mb-2" />
              <p className="text-sm text-gray-500">
                {uploadFile ? uploadFile.name : (language === 'vi' ? 'Chọn file CSV hoặc Excel (.xlsx)' : 'Choose CSV or Excel (.xlsx) file')}
              </p>
              <p className="text-xs text-gray-400 mt-1">
                {language === 'vi' ? 'Cột: date, price_pp, price_pe, price_pvc, price_brent, freight_index, ...' : 'Columns: date, price_pp, price_pe, price_pvc, price_brent, freight_index, ...'}
              </p>
              <input
                id="fileInput"
                type="file"
                accept=".csv,.xlsx,.xls"
                className="hidden"
                onChange={(e) => { setUploadFile(e.target.files[0]); setUploadResult(null); }}
              />
            </div>

            {uploadResult && (
              <div className={`text-sm p-3 rounded-lg ${uploadResult.success ? 'bg-emerald-50 text-emerald-700' : 'bg-rose-50 text-rose-700'}`}>
                <div className="flex items-center gap-2">
                  {uploadResult.success ? <CheckCircle className="h-4 w-4" /> : <AlertCircle className="h-4 w-4" />}
                  {uploadResult.message}
                </div>
                {uploadResult.errors?.length > 0 && (
                  <ul className="mt-2 text-xs space-y-0.5 text-rose-600">
                    {uploadResult.errors.slice(0, 5).map((e, i) => <li key={i}>• {e}</li>)}
                  </ul>
                )}
              </div>
            )}

            <button
              onClick={handleUpload}
              disabled={!uploadFile || uploading}
              className="w-full py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold rounded-lg transition-colors disabled:opacity-50 cursor-pointer"
            >
              {uploading ? (language === 'vi' ? 'Đang import...' : 'Importing...') : (language === 'vi' ? 'Import dữ liệu' : 'Import Data')}
            </button>
          </div>
        </div>
      </div>

      {/* Alert Management */}
      <div className="glass-effect rounded-2xl p-6 border border-gray-200">
        <div className="flex items-center gap-2 mb-4">
          <Bell className="h-5 w-5 text-indigo-600" />
          <h2 className="font-semibold text-gray-900">
            {language === 'vi' ? 'Cấu hình cảnh báo giá' : 'Price Alert Configuration'}
          </h2>
        </div>

        <form onSubmit={handleCreateAlert} className="grid grid-cols-1 md:grid-cols-4 gap-3 mb-6">
          <div>
            <label className="text-xs text-gray-500 font-medium block mb-1">{language === 'vi' ? 'Hạt nhựa' : 'Resin'}</label>
            <select
              value={alertForm.commodity}
              onChange={e => setAlertForm(f => ({ ...f, commodity: e.target.value }))}
              className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:border-indigo-400 bg-white"
            >
              <option value="pp">PP</option>
              <option value="pe">PE</option>
              <option value="pvc">PVC</option>
            </select>
          </div>
          <div>
            <label className="text-xs text-gray-500 font-medium block mb-1">{language === 'vi' ? 'Loại cảnh báo' : 'Alert Type'}</label>
            <select
              value={alertForm.alert_type}
              onChange={e => setAlertForm(f => ({ ...f, alert_type: e.target.value }))}
              className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:border-indigo-400 bg-white"
            >
              <option value="above">{language === 'vi' ? 'Giá vượt' : 'Price above'}</option>
              <option value="below">{language === 'vi' ? 'Giá dưới' : 'Price below'}</option>
              <option value="change_pct">{language === 'vi' ? '% thay đổi 7 ngày' : '7-day % change'}</option>
            </select>
          </div>
          <div>
            <label className="text-xs text-gray-500 font-medium block mb-1">
              {alertForm.alert_type === 'change_pct' ? (language === 'vi' ? 'Phần trăm (%)' : 'Percentage (%)') : (language === 'vi' ? 'Giá trị (USD/tấn)' : 'Value (USD/ton)')}
            </label>
            <input
              type="number"
              placeholder={alertForm.alert_type === 'change_pct' ? 'VD: 5' : 'VD: 1400'}
              value={alertForm.threshold_value}
              onChange={e => setAlertForm(f => ({ ...f, threshold_value: e.target.value }))}
              className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:border-indigo-400 bg-white"
              required
            />
          </div>
          <div className="flex items-end">
            <button
              type="submit"
              disabled={alertSaveStatus === 'saving'}
              className="w-full py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold rounded-lg transition-colors disabled:opacity-50 flex items-center justify-center gap-1.5 cursor-pointer"
            >
              <Plus className="h-4 w-4" />
              {alertSaveStatus === 'saving' ? (language === 'vi' ? 'Đang tạo...' : 'Creating...') : (language === 'vi' ? 'Tạo cảnh báo' : 'Create Alert')}
            </button>
          </div>
        </form>

        {/* List of alerts */}
        <div className="space-y-2">
          <h3 className="text-sm font-semibold text-gray-700 mb-2">
            {language === 'vi' ? 'Cảnh báo đang hoạt động' : 'Active Alerts'}
          </h3>
          {alerts.length === 0 ? (
            <p className="text-xs text-gray-400 text-center py-6 border border-dashed border-gray-200 rounded-xl">
              {language === 'vi' ? 'Chưa có cảnh báo nào. Hãy cấu hình ở trên để nhận thông báo.' : 'No alerts configured yet.'}
            </p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
              {alerts.map(a => (
                <div key={a.id} className="flex items-center justify-between px-3 py-2 bg-indigo-50/50 border border-indigo-100/50 rounded-lg">
                  <span className="text-xs text-gray-700">
                    <span className="font-semibold uppercase text-indigo-700">{a.commodity}</span>
                    {' '}
                    {a.alert_type === 'above' ? (language === 'vi' ? 'vượt ngưỡng' : 'above') : a.alert_type === 'below' ? (language === 'vi' ? 'dưới ngưỡng' : 'below') : (language === 'vi' ? 'thay đổi 7 ngày ±' : '7-day change ±')}{' '}
                    <span className="font-bold">{a.threshold_value}</span>
                    {a.alert_type === 'change_pct' ? '%' : ' USD/ton'}
                  </span>
                  <button
                    onClick={() => handleDeleteAlert(a.id)}
                    className="p-1 hover:bg-rose-100 rounded text-gray-400 hover:text-rose-600 transition cursor-pointer"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* History table — fixed: uses /data/recent → all commodity columns */}
      <div className="glass-effect rounded-2xl p-6 border border-gray-200">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <Table className="h-5 w-5 text-indigo-600" />
            <h2 className="font-semibold text-gray-900">
              {language === 'vi' ? 'Dữ liệu gần đây' : 'Recent Data'}
            </h2>
            <span className="text-[10px] text-gray-400 bg-gray-100 px-2 py-0.5 rounded-full">
              {history.length} {language === 'vi' ? 'dòng' : 'rows'}
            </span>
          </div>
          <div className="flex items-center gap-2">
            <button
              id="export-excel-history"
              onClick={() => handleDownloadSample('excel')}
              disabled={!!downloading}
              className="flex items-center gap-1 text-xs text-emerald-600 hover:text-emerald-800 font-medium cursor-pointer disabled:opacity-50"
            >
              <Download className="h-3.5 w-3.5" />
              Excel
            </button>
            <button
              onClick={loadHistory}
              className="text-xs text-indigo-600 hover:text-indigo-800 font-medium cursor-pointer"
            >
              {language === 'vi' ? 'Tải lại' : 'Refresh'}
            </button>
          </div>
        </div>

        {!historyLoaded ? (
          <button
            onClick={loadHistory}
            className="w-full py-3 text-sm text-gray-500 hover:text-indigo-600 border border-dashed border-gray-200 rounded-xl transition-colors cursor-pointer"
          >
            {language === 'vi' ? 'Nhấn để tải lịch sử dữ liệu' : 'Click to load data history'}
          </button>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs min-w-[700px]">
              <thead>
                <tr className="border-b border-gray-100 bg-gray-50/60">
                  <th className="text-left py-2.5 px-3 text-gray-500 font-semibold rounded-tl-lg">{language === 'vi' ? 'Ngày' : 'Date'}</th>
                  <th className="text-right py-2.5 px-3 text-indigo-600 font-semibold">PP (USD/t)</th>
                  <th className="text-right py-2.5 px-3 text-violet-600 font-semibold">PE (USD/t)</th>
                  <th className="text-right py-2.5 px-3 text-cyan-600 font-semibold">PVC (USD/t)</th>
                  <th className="text-right py-2.5 px-3 text-amber-600 font-semibold">Brent (bbl)</th>
                  <th className="text-right py-2.5 px-3 text-emerald-600 font-semibold">Freight (FEU)</th>
                  <th className="text-right py-2.5 px-3 text-gray-500 font-semibold rounded-tr-lg">USD/VND</th>
                </tr>
              </thead>
              <tbody>
                {history.map((row, i) => (
                  <tr key={i} className={`border-b border-gray-50 hover:bg-indigo-50/20 transition-colors ${i % 2 === 0 ? '' : 'bg-gray-50/30'}`}>
                    <td className="py-2.5 px-3 text-gray-700 font-semibold">{row.date}</td>
                    <td className="text-right py-2.5 px-3 text-gray-700">{row.price_pp != null ? `$${row.price_pp.toFixed(0)}` : '—'}</td>
                    <td className="text-right py-2.5 px-3 text-gray-700">{row.price_pe != null ? `$${row.price_pe.toFixed(0)}` : '—'}</td>
                    <td className="text-right py-2.5 px-3 text-gray-700">{row.price_pvc != null ? `$${row.price_pvc.toFixed(0)}` : '—'}</td>
                    <td className="text-right py-2.5 px-3 text-gray-700">{row.price_brent != null ? `$${row.price_brent.toFixed(1)}` : '—'}</td>
                    <td className="text-right py-2.5 px-3 text-gray-700">{row.freight_index != null ? `$${row.freight_index.toFixed(0)}` : '—'}</td>
                    <td className="text-right py-2.5 px-3 text-gray-600">{row.usd_vnd != null ? row.usd_vnd.toLocaleString('vi-VN') : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
