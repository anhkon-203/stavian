/**
 * Intelligence Platform v2.0 - Daily Brief Tab
 * 
 * Display AI-generated market brief:
 * - Executive summary
 * - Bullish/bearish signals
 * - Active hotspots
 * - Price indicators
 * - Recommendations
 */

import React, { useState, useEffect } from 'react';
import { 
  FileText,
  TrendingUp,
  TrendingDown,
  AlertTriangle,
  RefreshCw,
  CheckCircle,
  Clock,
  Globe,
  Zap,
  BarChart3,
  ChevronDown,
  ChevronUp,
  MapPin,
  AlertCircle
} from 'lucide-react';
import { intelligenceService } from '../../services/api';

const BriefTab = ({ language = 'vi' }) => {
  const [brief, setBrief] = useState(null);
  const [briefHistory, setBriefHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedDate, setSelectedDate] = useState(null);
  const [expanded, setExpanded] = useState({
    bullish: true,
    bearish: true,
    hotspots: false,
  });

  useEffect(() => {
    loadBrief();
  }, [language]);

  const loadBrief = async () => {
    setLoading(true);
    setError(null);
    try {
      const [latestBrief, history] = await Promise.all([
        intelligenceService.getLatestBrief(language).catch(() => null),
        intelligenceService.getBriefHistory(7, language).catch(() => []),
      ]);
      
      setBrief(latestBrief);
      setBriefHistory(Array.isArray(history) ? history : []);
    } catch (err) {
      console.error('Failed to load brief:', err);
      setError(err.message || 'Failed to load data');
      setBrief(null);
      setBriefHistory([]);
    } finally {
      setLoading(false);
    }
  };

  const loadBriefForDate = async (date) => {
    setLoading(true);
    setError(null);
    try {
      const briefData = await intelligenceService.getBrief(date, language).catch(() => null);
      setBrief(briefData);
      setSelectedDate(date);
    } catch (err) {
      console.error('Failed to load brief for date:', err);
      setError(err.message || 'Failed to load data');
    } finally {
      setLoading(false);
    }
  };

  const labels = {
    vi: {
      title: 'Bản Tin Thị Trường',
      subtitle: 'Tóm tắt AI về các tín hiệu và điểm nóng địa chính trị',
      executive: 'Tóm tắt điều hành',
      bullish: 'Tín hiệu tích cực',
      bearish: 'Tín hiệu tiêu cực',
      neutral: 'Tín hiệu trung lập',
      hotspots: 'Điểm nóng đang hoạt động',
      recommendation: 'Khuyến nghị',
      priceIndicators: 'Chỉ số giá',
      confidence: 'Độ tin cậy',
      evidence: 'Bằng chứng',
      signalsProcessed: 'Tín hiệu đã xử lý',
      corroboratedEvents: 'Sự kiện xác nhận',
      corroborationRate: 'Tỷ lệ xác nhận',
      sources: 'Nguồn',
      noBrief: 'Chưa có bản tin cho ngày này',
      history: 'Lịch sử bản tin',
      refresh: 'Làm mới',
      showMore: 'Xem thêm',
      showLess: 'Thu gọn',
      viewAll: 'Xem tất cả',
      current: 'Hiện tại',
      priceChange: 'Thay đổi giá',
      region: 'Khu vực',
      severity: 'Mức độ',
      type: 'Loại',
    },
    en: {
      title: 'Daily Market Brief',
      subtitle: 'AI-generated summary of market signals and geopolitical hotspots',
      executive: 'Executive Summary',
      bullish: 'Bullish Signals',
      bearish: 'Bearish Signals',
      neutral: 'Neutral Signals',
      hotspots: 'Active Hotspots',
      recommendation: 'Recommendation',
      priceIndicators: 'Price Indicators',
      confidence: 'Confidence',
      evidence: 'Evidence',
      signalsProcessed: 'Signals Processed',
      corroboratedEvents: 'Corroborated Events',
      corroborationRate: 'Corroboration Rate',
      sources: 'Sources',
      noBrief: 'No brief available for this date',
      history: 'Brief History',
      refresh: 'Refresh',
      showMore: 'Show more',
      showLess: 'Show less',
      viewAll: 'View all',
      current: 'Current',
      priceChange: 'Price Change',
      region: 'Region',
      severity: 'Severity',
      type: 'Type',
    }
  };

  const t = labels[language] || labels.vi;

  const getRecommendationColor = (rec) => {
    switch (rec) {
      case 'BUY': return 'bg-green-100 text-green-700 border-green-300';
      case 'SELL': return 'bg-red-100 text-red-700 border-red-300';
      case 'HOLD': return 'bg-blue-100 text-blue-700 border-blue-300';
      default: return 'bg-gray-100 text-gray-700 border-gray-300';
    }
  };

  const getRecommendationIcon = (rec) => {
    switch (rec) {
      case 'BUY': return <TrendingUp className="w-5 h-5" />;
      case 'SELL': return <TrendingDown className="w-5 h-5" />;
      case 'HOLD': return <Clock className="w-5 h-5" />;
      default: return <BarChart3 className="w-5 h-5" />;
    }
  };

  const formatPriceChange = (change) => {
    if (!change) return '—';
    return change.startsWith('+') 
      ? <span className="text-green-600">{change}</span>
      : <span className="text-red-600">{change}</span>;
  };

  const toggleSection = (section) => {
    setExpanded(prev => ({ ...prev, [section]: !prev[section] }));
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-2xl font-bold text-gray-900">{t.title}</h2>
            <p className="text-gray-500 mt-1">{t.subtitle}</p>
          </div>
          <button
            onClick={loadBrief}
            className="flex items-center gap-2 px-4 py-2 bg-white border border-gray-200 rounded-lg hover:bg-gray-50 transition-colors"
          >
            <RefreshCw className="w-4 h-4" />
            {t.refresh}
          </button>
        </div>
        
        <div className="bg-red-50 border border-red-200 rounded-xl p-6 text-center">
          <AlertCircle className="w-12 h-12 text-red-400 mx-auto mb-3" />
          <h3 className="text-lg font-semibold text-red-800 mb-2">Unable to Load Brief</h3>
          <p className="text-sm text-red-600 mb-4">{error}</p>
          <button
            onClick={loadBrief}
            className="px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors"
          >
            Try Again
          </button>
        </div>
      </div>
    );
  }

  if (!brief) {
    return (
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-2xl font-bold text-gray-900">{t.title}</h2>
            <p className="text-gray-500 mt-1">{t.subtitle}</p>
          </div>
          <button
            onClick={loadBrief}
            className="flex items-center gap-2 px-4 py-2 bg-white border border-gray-200 rounded-lg hover:bg-gray-50 transition-colors"
          >
            <RefreshCw className="w-4 h-4" />
            {t.refresh}
          </button>
        </div>
        
        <div className="text-center py-12 bg-white border border-gray-200 rounded-xl">
          <FileText className="w-12 h-12 text-gray-300 mx-auto mb-4" />
          <p className="text-gray-500">{t.noBrief}</p>
          <button
            onClick={loadBrief}
            className="mt-4 px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors"
          >
            Generate Brief
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">{t.title}</h2>
          <p className="text-gray-500 mt-1">{t.subtitle}</p>
        </div>
        <div className="flex items-center gap-3">
          {/* Brief Date Selector */}
          <select
            value={selectedDate || brief.briefDate}
            onChange={(e) => loadBriefForDate(e.target.value)}
            className="px-4 py-2 border border-gray-200 rounded-lg text-sm focus:ring-2 focus:ring-blue-500"
          >
            <option value={brief.briefDate}>{t.current} ({brief.briefDate})</option>
            {briefHistory.filter(b => b.id !== brief.id).map(b => (
              <option key={b.id} value={b.briefDate}>{b.briefDate}</option>
            ))}
          </select>
          <button
            onClick={loadBrief}
            className="flex items-center gap-2 px-4 py-2 bg-white border border-gray-200 rounded-lg hover:bg-gray-50 transition-colors"
          >
            <RefreshCw className="w-4 h-4" />
            {t.refresh}
          </button>
        </div>
      </div>

      {/* Stats Row */}
      <div className="grid grid-cols-4 gap-4">
        <div className="bg-white border border-gray-200 rounded-xl p-4">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-gray-500">{t.signalsProcessed}</span>
            <div className="p-2 bg-blue-50 rounded-lg text-blue-600">
              <BarChart3 className="w-5 h-5" />
            </div>
          </div>
          <div className="text-2xl font-bold text-gray-900">{brief?.total_signals_processed || 0}</div>
        </div>

        <div className="bg-white border border-gray-200 rounded-xl p-4">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-gray-500">{t.corroboratedEvents}</span>
            <div className="p-2 bg-green-50 rounded-lg text-green-600">
              <CheckCircle className="w-5 h-5" />
            </div>
          </div>
          <div className="text-2xl font-bold text-gray-900">{brief?.corroborated_events || 0}</div>
        </div>

        <div className="bg-white border border-gray-200 rounded-xl p-4">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-gray-500">{t.corroborationRate}</span>
            <div className="p-2 bg-purple-50 rounded-lg text-purple-600">
              <Zap className="w-5 h-5" />
            </div>
          </div>
          <div className="text-2xl font-bold text-gray-900">
            {((brief?.corroboration_rate || 0) * 100).toFixed(0)}%
          </div>
        </div>

        <div className="bg-white border border-gray-200 rounded-xl p-4">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-gray-500">{t.confidence}</span>
            <div className="p-2 bg-amber-50 rounded-lg text-amber-600">
              <TrendingUp className="w-5 h-5" />
            </div>
          </div>
          <div className="text-2xl font-bold text-gray-900">
            {brief?.recommendation_confidence ? `${(brief.recommendation_confidence * 100).toFixed(0)}%` : '—'}
          </div>
        </div>
      </div>

      {/* Recommendation Card */}
      <div className={`border-2 rounded-xl p-6 ${getRecommendationColor(brief?.recommendation)}`}>
        <div className="flex items-center gap-4">
          <div className="p-4 bg-white rounded-full">
            {getRecommendationIcon(brief?.recommendation)}
          </div>
          <div className="flex-1">
            <div className="text-sm font-medium opacity-75 mb-1">{t.recommendation}</div>
            <div className="text-3xl font-bold">{brief?.recommendation || 'N/A'}</div>
            {brief?.recommendation_rationale && (
              <p className="mt-2 text-sm opacity-80">{brief.recommendation_rationale}</p>
            )}
          </div>
        </div>
      </div>

      {/* Executive Summary */}
      <div className="bg-white border border-gray-200 rounded-xl p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
          <FileText className="w-5 h-5 text-blue-600" />
          {t.executive}
        </h3>
        <div className="prose prose-sm max-w-none">
          <p className="text-gray-700 whitespace-pre-line">{brief?.executive_summary || 'No summary available.'}</p>
        </div>
      </div>

      {/* Price Indicators */}
      {brief?.price_indicators && (
        <div className="bg-white border border-gray-200 rounded-xl p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
            <BarChart3 className="w-5 h-5 text-green-600" />
            {t.priceIndicators}
          </h3>
          <div className="grid grid-cols-4 gap-4">
            <div>
              <div className="text-sm text-gray-500">Brent Crude</div>
              <div className="text-xl font-bold text-gray-900">
                ${brief?.price_indicators?.brent?.toFixed(2) || '—'}
              </div>
              {brief?.price_indicators_change?.price_brent && (
                <div className="text-sm">
                  {formatPriceChange(brief.price_indicators_change.price_brent)}
                </div>
              )}
            </div>
            <div>
              <div className="text-sm text-gray-500">Naphtha</div>
              <div className="text-xl font-bold text-gray-900">
                ${brief?.price_indicators?.naphtha?.toFixed(2) || '—'}
              </div>
              {brief?.price_indicators_change?.price_naphtha && (
                <div className="text-sm">
                  {formatPriceChange(brief.price_indicators_change.price_naphtha)}
                </div>
              )}
            </div>
            <div>
              <div className="text-sm text-gray-500">Freight Index</div>
              <div className="text-xl font-bold text-gray-900">
                ${brief?.price_indicators?.freight_index?.toFixed(2) || '—'}
              </div>
              {brief?.price_indicators_change?.freight_index && (
                <div className="text-sm">
                  {formatPriceChange(brief.price_indicators_change.freight_index)}
                </div>
              )}
            </div>
            <div>
              <div className="text-sm text-gray-500">USD/VND</div>
              <div className="text-xl font-bold text-gray-900">
                {brief?.price_indicators?.usd_vnd?.toFixed(0) || '—'}
              </div>
              {brief?.price_indicators_change?.usd_vnd && (
                <div className="text-sm">
                  {formatPriceChange(brief.price_indicators_change.usd_vnd)}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Bullish & Bearish Signals */}
      <div className="grid grid-cols-2 gap-6">
        {/* Bullish Signals */}
        <div className="bg-white border border-green-200 rounded-xl overflow-hidden">
          <button
            onClick={() => toggleSection('bullish')}
            className="w-full p-4 bg-green-50 flex items-center justify-between hover:bg-green-100 transition-colors"
          >
            <div className="flex items-center gap-3">
              <TrendingUp className="w-6 h-6 text-green-600" />
              <span className="font-semibold text-green-800">
                {t.bullish} ({(brief?.bullish_signals || []).length})
              </span>
            </div>
            {expanded.bullish ? (
              <ChevronUp className="w-5 h-5 text-green-600" />
            ) : (
              <ChevronDown className="w-5 h-5 text-green-600" />
            )}
          </button>
          
          {expanded.bullish && (
            <div className="p-4 space-y-3 max-h-96 overflow-y-auto">
              {(brief?.bullish_signals || []).length > 0 ? (
                brief.bullish_signals.map((signal, i) => (
                  <SignalItem key={i} signal={signal} type="bullish" t={t} />
                ))
              ) : (
                <p className="text-gray-500 text-sm">No bullish signals</p>
              )}
            </div>
          )}
        </div>

        {/* Bearish Signals */}
        <div className="bg-white border border-red-200 rounded-xl overflow-hidden">
          <button
            onClick={() => toggleSection('bearish')}
            className="w-full p-4 bg-red-50 flex items-center justify-between hover:bg-red-100 transition-colors"
          >
            <div className="flex items-center gap-3">
              <TrendingDown className="w-6 h-6 text-red-600" />
              <span className="font-semibold text-red-800">
                {t.bearish} ({(brief?.bearish_signals || []).length})
              </span>
            </div>
            {expanded.bearish ? (
              <ChevronUp className="w-5 h-5 text-red-600" />
            ) : (
              <ChevronDown className="w-5 h-5 text-red-600" />
            )}
          </button>
          
          {expanded.bearish && (
            <div className="p-4 space-y-3 max-h-96 overflow-y-auto">
              {(brief?.bearish_signals || []).length > 0 ? (
                brief.bearish_signals.map((signal, i) => (
                  <SignalItem key={i} signal={signal} type="bearish" t={t} />
                ))
              ) : (
                <p className="text-gray-500 text-sm">No bearish signals</p>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Active Hotspots */}
      {(brief?.active_hotspots || []).length > 0 && (
        <div className="bg-white border border-orange-200 rounded-xl overflow-hidden">
          <button
            onClick={() => toggleSection('hotspots')}
            className="w-full p-4 bg-orange-50 flex items-center justify-between hover:bg-orange-100 transition-colors"
          >
            <div className="flex items-center gap-3">
              <AlertTriangle className="w-6 h-6 text-orange-600" />
              <span className="font-semibold text-orange-800">
                {t.hotspots} ({(brief?.active_hotspots || []).length})
              </span>
            </div>
            {expanded.hotspots ? (
              <ChevronUp className="w-5 h-5 text-orange-600" />
            ) : (
              <ChevronDown className="w-5 h-5 text-orange-600" />
            )}
          </button>
          
          {expanded.hotspots && (
            <div className="p-4">
              <div className="grid grid-cols-3 gap-4">
                {(brief?.active_hotspots || []).map((hotspot, i) => (
                  <div key={i} className="p-3 bg-orange-50 border border-orange-100 rounded-lg">
                    <div className="font-medium text-gray-900">{hotspot?.display_name || 'Unknown'}</div>
                    <div className="flex items-center gap-2 mt-1">
                      <span className={`px-2 py-0.5 text-xs rounded ${
                        hotspot?.status === 'disrupted' ? 'bg-red-100 text-red-700' :
                        'bg-orange-100 text-orange-700'
                      }`}>
                        {hotspot?.status || 'normal'}
                      </span>
                      <span className="text-sm text-gray-600">
                        Risk: {((hotspot?.risk_level || 0) * 100).toFixed(0)}%
                      </span>
                    </div>
                    {hotspot?.estimated_impact && (
                      <div className="text-sm text-orange-700 mt-1">
                        Impact: +${hotspot.estimated_impact}/ton
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Evidence Footer */}
      <div className="text-center text-sm text-gray-500">
        {t.evidence}: {brief?.corroborated_events || 0} {(t.corroboratedEvents || 'events').toLowerCase()} 
        {' • '}
        Last updated: {brief?.created_at ? new Date(brief.created_at).toLocaleString() : 'N/A'}
      </div>
    </div>
  );
};

// Signal Item Component
const SignalItem = ({ signal, type, t }) => {
  return (
    <div className={`p-3 rounded-lg border ${
      type === 'bullish' ? 'bg-green-50 border-green-100' : 'bg-red-50 border-red-100'
    }`}>
      <div className="flex items-start gap-3">
        <div className={`p-1.5 rounded-full ${
          type === 'bullish' ? 'bg-green-100' : 'bg-red-100'
        }`}>
          {type === 'bullish' ? (
            <TrendingUp className="w-4 h-4 text-green-600" />
          ) : (
            <TrendingDown className="w-4 h-4 text-red-600" />
          )}
        </div>
        <div className="flex-1">
          <p className="text-sm font-medium text-gray-900 mb-1">{signal?.headline || 'No headline'}</p>
          <div className="flex flex-wrap gap-2 text-xs text-gray-500">
            {signal?.region && (
              <span className="flex items-center gap-1">
                <MapPin className="w-3 h-3" />
                {signal.region}
              </span>
            )}
            <span>
              {t.severity}: {((signal?.severity || 0) * 100).toFixed(0)}%
            </span>
            <span className="font-medium">
              {signal?.priceImpact || '—'}
            </span>
          </div>
          {(signal?.sources || []).length > 0 && (
            <div className="mt-2 flex flex-wrap gap-1">
              {signal.sources.map((source, i) => (
                <span key={i} className="px-2 py-0.5 bg-white rounded text-xs text-gray-600">
                  <CheckCircle className="w-3 h-3 inline mr-1 text-green-500" />
                  {source}
                </span>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default BriefTab;
