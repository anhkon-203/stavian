/**
 * Intelligence Platform v2.0 - Hotspots Tab
 * 
 * Display geopolitical hotspots affecting plastics pricing:
 * - Maritime chokepoints status
 * - Risk level indicators
 * - Disruption scores
 */

import React, { useState, useEffect } from 'react';
import { 
  MapPin,
  AlertTriangle,
  TrendingUp,
  TrendingDown,
  RefreshCw,
  Globe,
  Ship,
  Droplets,
  Activity,
  ExternalLink,
  ChevronDown,
  ChevronUp,
  Flame,
  AlertCircle
} from 'lucide-react';
import { intelligenceService } from '../../services/api';

const HotspotsTab = ({ language = 'vi' }) => {
  const [hotspots, setHotspots] = useState([]);
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedRegion, setSelectedRegion] = useState('all');

  useEffect(() => {
    loadData();
  }, [language]);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [hotspotsRes, summaryRes] = await Promise.all([
        intelligenceService.getHotspots().catch(() => []),
        intelligenceService.getHotspotsSummary().catch(() => null),
      ]);
      
      setHotspots(Array.isArray(hotspotsRes) ? hotspotsRes : []);
      setSummary(summaryRes || getDefaultSummary());
    } catch (err) {
      console.error('Failed to load hotspots:', err);
      setError(err.message || 'Failed to load data');
      setHotspots([]);
      setSummary(getDefaultSummary());
    } finally {
      setLoading(false);
    }
  };

  const getDefaultSummary = () => ({
    totalHotspots: 0,
    statusBreakdown: { disrupted: 0, elevated: 0, normal: 0 },
    averageRisk: 0,
    criticalHotspots: []
  });

  const labels = {
    vi: {
      title: 'Điểm Nóng Địa Chính Trị',
      subtitle: 'Theo dõi các tuyến vận tải và khu vực xung đột ảnh hưởng đến giá nhựa',
      hotspots: 'Điểm nóng',
      critical: 'Nguy hiểm',
      elevated: 'Nâng cao',
      normal: 'Bình thường',
      riskLevel: 'Mức rủi ro',
      disruptionScore: 'Điểm gián đoạn',
      transitChange: 'Thay đổi vận chuyển',
      priceImpact: 'Tác động giá',
      affectedRoutes: 'Tuyến bị ảnh hưởng',
      currentStatus: 'Tình trạng hiện tại',
      region: 'Khu vực',
      type: 'Loại',
      chokepoint: 'Điểm nút',
      conflictZone: 'Vùng xung đột',
      sanctioned: 'Quốc gia bị cấm vận',
      noHotspots: 'Không có điểm nóng nào',
      refresh: 'Làm mới',
      all: 'Tất cả',
      middleEast: 'Trung Đông',
      southeastAsia: 'Đông Nam Á',
      americas: 'Châu Mỹ',
      lastUpdate: 'Cập nhật lần cuối',
      activeIncidents: 'Sự cố đang hoạt động',
      avgRisk: 'Rủi ro trung bình',
    },
    en: {
      title: 'Geopolitical Hotspots',
      subtitle: 'Track shipping routes and conflict zones affecting plastic prices',
      hotspots: 'Hotspots',
      critical: 'Critical',
      elevated: 'Elevated',
      normal: 'Normal',
      riskLevel: 'Risk Level',
      disruptionScore: 'Disruption Score',
      transitChange: 'Transit Change',
      priceImpact: 'Price Impact',
      affectedRoutes: 'Affected Routes',
      currentStatus: 'Current Status',
      region: 'Region',
      type: 'Type',
      chokepoint: 'Chokepoint',
      conflictZone: 'Conflict Zone',
      sanctioned: 'Sanctioned Country',
      noHotspots: 'No hotspots found',
      refresh: 'Refresh',
      all: 'All',
      middleEast: 'Middle East',
      southeastAsia: 'Southeast Asia',
      americas: 'Americas',
      lastUpdate: 'Last Update',
      activeIncidents: 'Active Incidents',
      avgRisk: 'Average Risk',
    }
  };

  const t = labels[language] || labels.vi;

  const getStatusConfig = (status) => {
    switch (status) {
      case 'disrupted':
        return { 
          color: 'bg-red-500', 
          textColor: 'text-red-600',
          bgColor: 'bg-red-50',
          borderColor: 'border-red-200',
          label: t.critical,
          icon: <Flame className="w-4 h-4" />
        };
      case 'elevated':
        return { 
          color: 'bg-orange-500', 
          textColor: 'text-orange-600',
          bgColor: 'bg-orange-50',
          borderColor: 'border-orange-200',
          label: t.elevated,
          icon: <AlertTriangle className="w-4 h-4" />
        };
      default:
        return { 
          color: 'bg-green-500', 
          textColor: 'text-green-600',
          bgColor: 'bg-green-50',
          borderColor: 'border-green-200',
          label: t.normal,
          icon: <Activity className="w-4 h-4" />
        };
    }
  };

  const getDisruptionColor = (score) => {
    if (score >= 70) return 'text-red-600';
    if (score >= 50) return 'text-orange-600';
    if (score >= 30) return 'text-yellow-600';
    return 'text-green-600';
  };

  const getRiskBarColor = (score) => {
    if (score >= 0.7) return 'bg-red-500';
    if (score >= 0.5) return 'bg-orange-500';
    if (score >= 0.3) return 'bg-yellow-500';
    return 'bg-green-500';
  };

  const getTypeIcon = (type) => {
    switch (type) {
      case 'chokepoint':
        return <Ship className="w-5 h-5" />;
      case 'conflict_zone':
        return <AlertTriangle className="w-5 h-5" />;
      case 'sanctioned_country':
        return <Globe className="w-5 h-5" />;
      default:
        return <MapPin className="w-5 h-5" />;
    }
  };

  const formatPriceImpact = (impact) => {
    if (!impact || impact === 0) return '—';
    return `+$${impact.toFixed(0)}/ton`;
  };

  const formatTransitChange = (change) => {
    if (!change) return '—';
    return `${change > 0 ? '+' : ''}${change.toFixed(1)}%`;
  };

  const getRegionLabel = (region) => {
    switch (region) {
      case 'Middle East': return t.middleEast;
      case 'Southeast Asia': return t.southeastAsia;
      case 'Americas': return t.americas;
      default: return region;
    }
  };

  const filteredHotspots = hotspots.filter(h => {
    if (selectedRegion === 'all') return true;
    return h.region === selectedRegion;
  });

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
            onClick={loadData}
            className="flex items-center gap-2 px-4 py-2 bg-white border border-gray-200 rounded-lg hover:bg-gray-50 transition-colors"
          >
            <RefreshCw className="w-4 h-4" />
            {t.refresh}
          </button>
        </div>
        
        <div className="bg-red-50 border border-red-200 rounded-xl p-6 text-center">
          <AlertCircle className="w-12 h-12 text-red-400 mx-auto mb-3" />
          <h3 className="text-lg font-semibold text-red-800 mb-2">Unable to Load Hotspots</h3>
          <p className="text-sm text-red-600 mb-4">{error}</p>
          <button
            onClick={loadData}
            className="px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors"
          >
            Try Again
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
        <button
          onClick={loadData}
          className="flex items-center gap-2 px-4 py-2 bg-white border border-gray-200 rounded-lg hover:bg-gray-50 transition-colors"
        >
          <RefreshCw className="w-4 h-4" />
          {t.refresh}
        </button>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-4 gap-4">
        <div className="bg-white border border-gray-200 rounded-xl p-4">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-gray-500">{t.hotspots}</span>
            <div className="p-2 bg-blue-50 rounded-lg text-blue-600">
              <MapPin className="w-5 h-5" />
            </div>
          </div>
          <div className="text-2xl font-bold text-gray-900">{summary?.total_hotspots || 0}</div>
        </div>

        <div className="bg-white border border-red-200 rounded-xl p-4">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-gray-500">{t.critical}</span>
            <div className="p-2 bg-red-100 rounded-lg text-red-600">
              <Flame className="w-5 h-5" />
            </div>
          </div>
          <div className="text-2xl font-bold text-red-600">
            {summary?.status_breakdown?.disrupted || 0}
          </div>
        </div>

        <div className="bg-white border border-orange-200 rounded-xl p-4">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-gray-500">{t.elevated}</span>
            <div className="p-2 bg-orange-100 rounded-lg text-orange-600">
              <AlertTriangle className="w-5 h-5" />
            </div>
          </div>
          <div className="text-2xl font-bold text-orange-600">
            {summary?.status_breakdown?.elevated || 0}
          </div>
        </div>

        <div className="bg-white border border-gray-200 rounded-xl p-4">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-gray-500">{t.avgRisk}</span>
            <div className="p-2 bg-gray-100 rounded-lg text-gray-600">
              <Activity className="w-5 h-5" />
            </div>
          </div>
          <div className="text-2xl font-bold text-gray-900">
            {(summary?.average_risk || 0).toFixed(2)}
          </div>
        </div>
      </div>

      {/* Critical Hotspots Alert */}
      {(summary?.critical_hotspots || []).length > 0 && (
        <div className="bg-red-50 border border-red-200 rounded-xl p-4">
          <div className="flex items-start gap-3">
            <div className="p-2 bg-red-100 rounded-full">
              <AlertTriangle className="w-5 h-5 text-red-600" />
            </div>
            <div>
              <h3 className="font-semibold text-red-800 mb-2">
                Critical Hotspots Requiring Attention
              </h3>
              <div className="flex flex-wrap gap-2">
                {(summary?.critical_hotspots || []).map((h, i) => (
                  <span key={i} className="px-3 py-1 bg-red-100 text-red-700 rounded-full text-sm font-medium">
                    {h.display_name} ({h.disruption_score}%)
                  </span>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Region Filter */}
      <div className="flex gap-2">
        <button
          onClick={() => setSelectedRegion('all')}
          className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
            selectedRegion === 'all' 
              ? 'bg-blue-100 text-blue-700' 
              : 'bg-white border border-gray-200 text-gray-600 hover:bg-gray-50'
          }`}
        >
          {t.all}
        </button>
        <button
          onClick={() => setSelectedRegion('Middle East')}
          className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
            selectedRegion === 'Middle East' 
              ? 'bg-blue-100 text-blue-700' 
              : 'bg-white border border-gray-200 text-gray-600 hover:bg-gray-50'
          }`}
        >
          {t.middleEast}
        </button>
        <button
          onClick={() => setSelectedRegion('Southeast Asia')}
          className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
            selectedRegion === 'Southeast Asia' 
              ? 'bg-blue-100 text-blue-700' 
              : 'bg-white border border-gray-200 text-gray-600 hover:bg-gray-50'
          }`}
        >
          {t.southeastAsia}
        </button>
        <button
          onClick={() => setSelectedRegion('Americas')}
          className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
            selectedRegion === 'Americas' 
              ? 'bg-blue-100 text-blue-700' 
              : 'bg-white border border-gray-200 text-gray-600 hover:bg-gray-50'
          }`}
        >
          {t.americas}
        </button>
      </div>

      {/* Hotspots Grid */}
      <div className="grid grid-cols-2 gap-4">
        {filteredHotspots.map(hotspot => (
          <HotspotCard
            key={hotspot.id}
            hotspot={hotspot}
            t={t}
            getStatusConfig={getStatusConfig}
            getDisruptionColor={getDisruptionColor}
            getRiskBarColor={getRiskBarColor}
            getTypeIcon={getTypeIcon}
            formatPriceImpact={formatPriceImpact}
            formatTransitChange={formatTransitChange}
            getRegionLabel={getRegionLabel}
          />
        ))}
      </div>

      {filteredHotspots.length === 0 && (
        <div className="text-center py-12 bg-white border border-gray-200 rounded-xl">
          <MapPin className="w-12 h-12 text-gray-300 mx-auto mb-4" />
          <p className="text-gray-500">{t.noHotspots}</p>
        </div>
      )}
    </div>
  );
};

// Hotspot Card Component
const HotspotCard = ({
  hotspot,
  t,
  getStatusConfig,
  getDisruptionColor,
  getRiskBarColor,
  getTypeIcon,
  formatPriceImpact,
  formatTransitChange,
  getRegionLabel,
}) => {
  const [expanded, setExpanded] = useState(false);
  const statusConfig = getStatusConfig(hotspot?.status);
  const disruptionScore = hotspot?.disruption_score ?? 0;
  const riskLevel = hotspot?.risk_level ?? 0;
  const transitChangePct = hotspot?.transit_change_pct ?? 0;

  return (
    <div className={`bg-white border rounded-xl overflow-hidden transition-all ${statusConfig.borderColor}`}>
      {/* Header */}
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full p-4 hover:bg-gray-50 transition-colors"
      >
        <div className="flex items-start gap-4">
          {/* Status Indicator */}
          <div className={`p-3 rounded-lg ${statusConfig.bgColor}`}>
            {getTypeIcon(hotspot?.hotspot_type)}
          </div>

          {/* Main Content */}
          <div className="flex-1 text-left">
            <div className="flex items-center gap-2 mb-1">
              <h3 className="font-semibold text-gray-900">{hotspot?.display_name || 'Unknown'}</h3>
              <span className={`px-2 py-0.5 text-xs font-medium rounded ${statusConfig.bgColor} ${statusConfig.textColor}`}>
                {statusConfig.label}
              </span>
            </div>
            
            <div className="flex items-center gap-3 text-sm text-gray-500">
              <span className="flex items-center gap-1">
                <Globe className="w-3.5 h-3.5" />
                {getRegionLabel(hotspot?.region)}
              </span>
              <span className="flex items-center gap-1">
                {getTypeIcon(hotspot?.hotspot_type)}
                {hotspot?.hotspot_type === 'chokepoint' ? t.chokepoint : (hotspot?.hotspot_type || 'N/A')}
              </span>
            </div>
          </div>

          {/* Disruption Score */}
          <div className="text-right">
            <div className="text-xs text-gray-500 mb-1">{t.disruptionScore}</div>
            <div className={`text-2xl font-bold ${getDisruptionColor(disruptionScore)}`}>
              {disruptionScore.toFixed(0)}
            </div>
          </div>
        </div>

        {/* Risk Bar */}
        <div className="mt-4">
          <div className="flex items-center justify-between text-xs text-gray-500 mb-1">
            <span>{t.riskLevel}</span>
            <span>{(riskLevel * 100).toFixed(0)}%</span>
          </div>
          <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
            <div 
              className={`h-full rounded-full transition-all ${getRiskBarColor(riskLevel)}`}
              style={{ width: `${riskLevel * 100}%` }}
            />
          </div>
        </div>

        {/* Quick Stats */}
        <div className="mt-4 grid grid-cols-3 gap-4 text-sm">
          <div>
            <div className="text-xs text-gray-500">{t.transitChange}</div>
            <div className={`font-medium flex items-center gap-1 ${
              transitChangePct > 0 ? 'text-green-600' : 
              transitChangePct < 0 ? 'text-red-600' : 'text-gray-600'
            }`}>
              {transitChangePct > 0 ? (
                <TrendingUp className="w-3.5 h-3.5" />
              ) : transitChangePct < 0 ? (
                <TrendingDown className="w-3.5 h-3.5" />
              ) : null}
              {formatTransitChange(transitChangePct)}
            </div>
          </div>
          <div>
            <div className="text-xs text-gray-500">{t.priceImpact}</div>
            <div className="font-medium text-gray-900">
              {formatPriceImpact(hotspot?.estimated_price_impact)}
            </div>
          </div>
          <div>
            <div className="text-xs text-gray-500">{t.activeIncidents}</div>
            <div className="font-medium text-gray-900">
              {hotspot?.active_incidents ?? 0}
            </div>
          </div>
        </div>

        {/* Expand Toggle */}
        <div className="mt-3 flex justify-center">
          {expanded ? (
            <ChevronUp className="w-5 h-5 text-gray-400" />
          ) : (
            <ChevronDown className="w-5 h-5 text-gray-400" />
          )}
        </div>
      </button>

      {/* Expanded Content */}
      {expanded && (
        <div className="border-t border-gray-100 p-4 bg-gray-50">
          {/* Current Headline */}
          {hotspot?.current_headline && (
            <div className="mb-4 p-3 bg-white border border-gray-200 rounded-lg">
              <div className="text-xs text-gray-500 mb-1">{t.currentStatus}</div>
              <p className="text-sm text-gray-800">{hotspot.current_headline}</p>
            </div>
          )}

          {/* Details Grid */}
          <div className="grid grid-cols-2 gap-4 text-sm">
            <div>
              <div className="text-xs text-gray-500 mb-1">{t.affectedRoutes}</div>
              <div className="font-medium">
                {(hotspot?.affected_commodities || []).join(', ') || '—'}
              </div>
            </div>
            <div>
              <div className="text-xs text-gray-500 mb-1">{t.priceImpact}</div>
              <div className="font-medium">
                {hotspot?.price_impact_path || '—'}
              </div>
            </div>
          </div>

          {/* Last Update */}
          <div className="mt-4 text-xs text-gray-500">
            {t.lastUpdate}: {hotspot?.last_update ? new Date(hotspot.last_update).toLocaleString() : 'N/A'}
          </div>

          {/* Source Link */}
          {hotspot?.source_url && (
            <a
              href={hotspot.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="mt-3 flex items-center gap-1 text-sm text-blue-600 hover:text-blue-700"
            >
              View Source <ExternalLink className="w-3.5 h-3.5" />
            </a>
          )}
        </div>
      )}
    </div>
  );
};

export default HotspotsTab;
