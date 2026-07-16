/**
 * Intelligence Platform v2.0 - Signals Tab
 * 
 * Display corroborated signals with:
 * - Signal feed with corroboration matrix
 * - Multi-source confirmation status
 * - Impact assessment display
 */

import React, { useState, useEffect } from 'react';
import { 
  Signal, 
  TrendingUp, 
  TrendingDown, 
  AlertTriangle,
  CheckCircle,
  Clock,
  Filter,
  RefreshCw,
  ExternalLink,
  ChevronDown,
  ChevronUp,
  MapPin,
  Zap,
  Globe
} from 'lucide-react';
import { intelligenceService } from '../../services/api';

const SignalsTab = ({ language = 'vi' }) => {
  const [signals, setSignals] = useState([]);
  const [events, setEvents] = useState([]);
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState('all');
  const [expandedEvent, setExpandedEvent] = useState(null);
  const [categoryFilter, setCategoryFilter] = useState('all');

  useEffect(() => {
    loadData();
  }, [language]);

  const loadData = async () => {
    setLoading(true);
    try {
      const [signalsRes, eventsRes, statusRes] = await Promise.all([
        intelligenceService.getSignals({ limit: 50 }),
        intelligenceService.getEvents({ minConfidence: 0.5 }),
        intelligenceService.getIntelligenceStatus(),
      ]);
      
      setSignals(signalsRes);
      setEvents(eventsRes);
      setStatus(statusRes);
    } catch (error) {
      console.error('Failed to load signals:', error);
    } finally {
      setLoading(false);
    }
  };

  const labels = {
    vi: {
      title: 'Tín Hiệu Thị Trường',
      subtitle: 'Theo dõi các sự kiện địa chính trị ảnh hưởng đến giá nhựa',
      signals: 'Tín hiệu',
      events: 'Sự kiện',
      corroborated: 'Đã xác nhận',
      alerts: 'Cảnh báo',
      resolving: 'Đang giải quyết',
      all: 'Tất cả',
      bullish: 'Tích cực',
      bearish: 'Tiêu cực',
      neutral: 'Trung lập',
      sources: 'Nguồn',
      confidence: 'Độ tin cậy',
      severity: 'Mức độ nghiêm trọng',
      priceImpact: 'Tác động giá',
      region: 'Khu vực',
      timeImpact: 'Thời gian tác động',
      immediate: 'Ngay lập tức',
      delayed: 'Trì hoãn',
      filterByCategory: 'Lọc theo danh mục',
      confirmedBy: 'Xác nhận bởi',
      breakingAlert: 'SỰ KIỆN ĐƯỢC XÁC NHẬN',
      noEvents: 'Không có sự kiện nào',
      refresh: 'Làm mới',
    },
    en: {
      title: 'Market Signals',
      subtitle: 'Track geopolitical events affecting plastic prices',
      signals: 'Signals',
      events: 'Events',
      corroborated: 'Corroborated',
      alerts: 'Alerts',
      resolving: 'Resolving',
      all: 'All',
      bullish: 'Bullish',
      bearish: 'Bearish',
      neutral: 'Neutral',
      sources: 'Sources',
      confidence: 'Confidence',
      severity: 'Severity',
      priceImpact: 'Price Impact',
      region: 'Region',
      timeImpact: 'Time Impact',
      immediate: 'Immediate',
      delayed: 'Delayed',
      filterByCategory: 'Filter by category',
      confirmedBy: 'Confirmed by',
      breakingAlert: 'CORROBORATED EVENT DETECTED',
      noEvents: 'No events found',
      refresh: 'Refresh',
    }
  };

  const t = labels[language] || labels.vi;

  const getStatusColor = (status) => {
    switch (status) {
      case 'active': return 'text-red-600 bg-red-50 border-red-200';
      case 'escalating': return 'text-orange-600 bg-orange-50 border-orange-200';
      case 'deescalating': return 'text-green-600 bg-green-50 border-green-200';
      case 'resolved': return 'text-gray-600 bg-gray-50 border-gray-200';
      default: return 'text-gray-600 bg-gray-50 border-gray-200';
    }
  };

  const getDirectionIcon = (direction) => {
    switch (direction) {
      case 'bullish': return <TrendingUp className="w-4 h-4 text-green-600" />;
      case 'bearish': return <TrendingDown className="w-4 h-4 text-red-600" />;
      default: return <Signal className="w-4 h-4 text-gray-400" />;
    }
  };

  const getDirectionColor = (direction) => {
    switch (direction) {
      case 'bullish': return 'bg-green-100 text-green-700 border-green-200';
      case 'bearish': return 'bg-red-100 text-red-700 border-red-200';
      default: return 'bg-gray-100 text-gray-700 border-gray-200';
    }
  };

  const getSeverityColor = (severity) => {
    if (severity >= 0.8) return 'text-red-600';
    if (severity >= 0.6) return 'text-orange-600';
    if (severity >= 0.4) return 'text-yellow-600';
    return 'text-gray-600';
  };

  const formatSeverity = (severity) => {
    return `${(severity * 100).toFixed(0)}%`;
  };

  const formatPriceImpact = (event) => {
    if (!event.priceImpact) return '—';
    const { low, high, direction } = event.priceImpact;
    const prefix = direction === 'bearish' ? '-' : '+';
    return `$${Math.abs(low).toFixed(0)}-${Math.abs(high).toFixed(0)}/ton`;
  };

  const filteredEvents = events.filter(event => {
    if (filter !== 'all' && event.priceImpact?.direction !== filter) return false;
    if (categoryFilter !== 'all' && event.eventType !== categoryFilter) return false;
    return true;
  });

  const breakingEvents = events.filter(e => e.severity >= 0.7 && e.confirmingSources >= 3);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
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

      {/* Stats Cards */}
      <div className="grid grid-cols-4 gap-4">
        <StatCard
          label={t.signals}
          value={status?.totalSignals || 0}
          trend={`+${signals.filter(s => {
            const fetchDate = new Date(s.fetchedAt);
            const today = new Date();
            return fetchDate.toDateString() === today.toDateString();
          }).length} today`}
          icon={<Signal className="w-5 h-5" />}
        />
        <StatCard
          label={t.events}
          value={status?.totalEvents || 0}
          trend={status?.activeEvents || 0}
          status="active"
          icon={<Globe className="w-5 h-5" />}
        />
        <StatCard
          label={t.corroborated}
          value={events.filter(e => e.confirmingSources >= 3).length}
          trend={`${((events.filter(e => e.confirmingSources >= 3).length / Math.max(events.length, 1)) * 100).toFixed(0)}% confirmed`}
          icon={<CheckCircle className="w-5 h-5 text-green-600" />}
        />
        <StatCard
          label={t.alerts}
          value={breakingEvents.length}
          trend={status?.criticalHotspots || 0}
          status={breakingEvents.length > 0 ? 'warning' : 'normal'}
          icon={<AlertTriangle className="w-5 h-5" />}
        />
      </div>

      {/* Breaking Alert Banner */}
      {breakingEvents.length > 0 && (
        <BreakingAlertBanner event={breakingEvents[0]} t={t} />
      )}

      {/* Filters */}
      <div className="flex items-center gap-4 p-4 bg-white border border-gray-200 rounded-xl">
        <div className="flex items-center gap-2">
          <Filter className="w-4 h-4 text-gray-400" />
          <span className="text-sm text-gray-600">{t.filterByCategory}:</span>
        </div>
        
        <div className="flex gap-2">
          <FilterChip 
            active={filter === 'all'} 
            onClick={() => setFilter('all')}
          >
            {t.all}
          </FilterChip>
          <FilterChip 
            active={filter === 'bullish'} 
            onClick={() => setFilter('bullish')}
            color="green"
          >
            {t.bullish}
          </FilterChip>
          <FilterChip 
            active={filter === 'bearish'} 
            onClick={() => setFilter('bearish')}
            color="red"
          >
            {t.bearish}
          </FilterChip>
        </div>

        <div className="h-6 w-px bg-gray-200"></div>

        <select
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
          className="px-3 py-1.5 border border-gray-200 rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
        >
          <option value="all">{t.all} Types</option>
          <option value="freight_disruption">Freight Disruption</option>
          <option value="feedstock_price_shock">Feedstock Shock</option>
          <option value="trade_policy_change">Trade Policy</option>
          <option value="geopolitical_sanction">Geopolitical</option>
          <option value="conflict">Conflict</option>
        </select>
      </div>

      {/* Events List */}
      <div className="space-y-4">
        {filteredEvents.length === 0 ? (
          <div className="text-center py-12 bg-white border border-gray-200 rounded-xl">
            <Signal className="w-12 h-12 text-gray-300 mx-auto mb-4" />
            <p className="text-gray-500">{t.noEvents}</p>
          </div>
        ) : (
          filteredEvents.map(event => (
            <EventCard
              key={event.id}
              event={event}
              expanded={expandedEvent === event.id}
              onToggle={() => setExpandedEvent(expandedEvent === event.id ? null : event.id)}
              t={t}
              getStatusColor={getStatusColor}
              getDirectionIcon={getDirectionIcon}
              getDirectionColor={getDirectionColor}
              getSeverityColor={getSeverityColor}
              formatSeverity={formatSeverity}
              formatPriceImpact={formatPriceImpact}
            />
          ))
        )}
      </div>
    </div>
  );
};

// Stat Card Component
const StatCard = ({ label, value, trend, status, icon }) => {
  const statusColors = {
    active: 'text-green-600 bg-green-50',
    warning: 'text-orange-600 bg-orange-50',
    normal: 'text-gray-600 bg-gray-50',
  };

  return (
    <div className="bg-white border border-gray-200 rounded-xl p-4">
      <div className="flex items-center justify-between mb-2">
        <span className="text-sm text-gray-500">{label}</span>
        <div className={`p-2 rounded-lg ${status ? statusColors[status] : 'text-gray-600 bg-gray-50'}`}>
          {icon}
        </div>
      </div>
      <div className="text-2xl font-bold text-gray-900">{value}</div>
      {trend && (
        <div className="text-sm text-gray-500 mt-1">{trend}</div>
      )}
    </div>
  );
};

// Breaking Alert Banner
const BreakingAlertBanner = ({ event, t }) => {
  return (
    <div className="bg-red-50 border-2 border-red-300 rounded-xl p-6 animate-pulse-slow">
      <div className="flex items-start gap-4">
        <div className="p-3 bg-red-100 rounded-full">
          <AlertTriangle className="w-8 h-8 text-red-600" />
        </div>
        <div className="flex-1">
          <div className="flex items-center gap-2 mb-2">
            <span className="px-3 py-1 bg-red-600 text-white text-sm font-bold rounded-full">
              {t.breakingAlert}
            </span>
            <span className={`px-3 py-1 rounded-full text-sm font-medium ${event.priceImpact?.direction === 'bullish' ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'}`}>
              {event.priceImpact?.direction === 'bullish' ? '↑ Bullish' : '↓ Bearish'}
            </span>
          </div>
          <h3 className="text-lg font-bold text-gray-900 mb-2">{event.headline}</h3>
          <div className="flex flex-wrap gap-4 text-sm text-gray-600">
            <span className="flex items-center gap-1">
              <CheckCircle className="w-4 h-4 text-green-600" />
              {t.confirmedBy} {event.confirmingSources}/{event.totalSources} {t.sources}
            </span>
            <span className="flex items-center gap-1">
              <Zap className="w-4 h-4 text-orange-500" />
              {t.severity}: {(event.severity * 100).toFixed(0)}%
            </span>
            {event.region && (
              <span className="flex items-center gap-1">
                <MapPin className="w-4 h-4" />
                {event.region}
              </span>
            )}
            <span className="font-medium">
              {t.priceImpact}: {event.priceImpact ? `$${event.priceImpact.low}-${event.priceImpact.high}/ton` : '—'}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
};

// Filter Chip Component
const FilterChip = ({ children, active, onClick, color }) => {
  const colors = {
    green: active ? 'bg-green-100 text-green-700 border-green-300' : 'bg-white text-gray-600 border-gray-200 hover:bg-gray-50',
    red: active ? 'bg-red-100 text-red-700 border-red-300' : 'bg-white text-gray-600 border-gray-200 hover:bg-gray-50',
    default: active ? 'bg-blue-100 text-blue-700 border-blue-300' : 'bg-white text-gray-600 border-gray-200 hover:bg-gray-50',
  };

  return (
    <button
      onClick={onClick}
      className={`px-4 py-1.5 rounded-full text-sm font-medium border transition-colors ${colors[color || 'default']}`}
    >
      {children}
    </button>
  );
};

// Event Card Component
const EventCard = ({
  event,
  expanded,
  onToggle,
  t,
  getStatusColor,
  getDirectionIcon,
  getDirectionColor,
  getSeverityColor,
  formatSeverity,
  formatPriceImpact,
}) => {
  return (
    <div className={`bg-white border rounded-xl overflow-hidden transition-all ${event.severity >= 0.7 ? 'border-red-200' : 'border-gray-200'}`}>
      {/* Header */}
      <button
        onClick={onToggle}
        className="w-full p-4 flex items-start gap-4 hover:bg-gray-50 transition-colors"
      >
        {/* Direction Indicator */}
        <div className={`p-2 rounded-lg ${getDirectionColor(event.priceImpact?.direction)}`}>
          {getDirectionIcon(event.priceImpact?.direction)}
        </div>

        {/* Main Content */}
        <div className="flex-1 text-left">
          <div className="flex items-center gap-2 mb-1">
            <span className={`px-2 py-0.5 text-xs font-medium rounded ${getStatusColor(event.status)}`}>
              {event.status.toUpperCase()}
            </span>
            <span className={`px-2 py-0.5 text-xs font-medium rounded ${getDirectionColor(event.priceImpact?.direction)}`}>
              {event.priceImpact?.direction || 'neutral'}
            </span>
            {event.urgency === 'critical' && (
              <span className="px-2 py-0.5 text-xs font-medium rounded bg-red-100 text-red-700">
                CRITICAL
              </span>
            )}
          </div>
          
          <h3 className="font-medium text-gray-900 mb-2 line-clamp-2">{event.headline}</h3>
          
          <div className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-gray-500">
            <span className="flex items-center gap-1">
              <CheckCircle className="w-3.5 h-3.5" />
              {event.confirmingSources}/{event.totalSources} {t.sources}
            </span>
            <span className={`flex items-center gap-1 ${getSeverityColor(event.severity)}`}>
              <Zap className="w-3.5 h-3.5" />
              {t.severity}: {formatSeverity(event.severity)}
            </span>
            {event.region && (
              <span className="flex items-center gap-1">
                <MapPin className="w-3.5 h-3.5" />
                {event.region}
              </span>
            )}
            <span>
              <Clock className="w-3.5 h-3.5 inline mr-1" />
              {event.eventDate}
            </span>
          </div>
        </div>

        {/* Price Impact & Expand */}
        <div className="flex flex-col items-end gap-2">
          <div className="text-right">
            <div className="text-sm text-gray-500">{t.priceImpact}</div>
            <div className="font-semibold text-gray-900">
              {formatPriceImpact(event)}
            </div>
          </div>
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
          {/* Corroboration Matrix */}
          <div className="mb-4">
            <h4 className="text-sm font-medium text-gray-700 mb-2">{t.confirmedBy} {event.sourceNames?.length || 0} {t.sources}:</h4>
            <div className="flex flex-wrap gap-2">
              {event.sourceNames?.map((source, i) => (
                <span key={i} className="px-3 py-1 bg-white border border-gray-200 rounded-full text-sm">
                  <CheckCircle className="w-3.5 h-3.5 inline mr-1 text-green-500" />
                  {source}
                </span>
              ))}
            </div>
          </div>

          {/* Description */}
          {event.description && (
            <div className="mb-4">
              <h4 className="text-sm font-medium text-gray-700 mb-1">Description:</h4>
              <p className="text-sm text-gray-600">{event.description}</p>
            </div>
          )}

          {/* Causal Mechanism */}
          {event.causalMechanism && (
            <div className="mb-4 p-3 bg-blue-50 border border-blue-100 rounded-lg">
              <h4 className="text-sm font-medium text-blue-700 mb-1">Causal Analysis:</h4>
              <p className="text-sm text-blue-800">{event.causalMechanism}</p>
            </div>
          )}

          {/* Impact Details */}
          <div className="grid grid-cols-3 gap-4">
            <div>
              <div className="text-xs text-gray-500 mb-1">{t.priceImpact}</div>
              <div className="font-medium">
                {event.priceImpact ? `$${event.priceImpact.low} - $${event.priceImpact.high}/ton` : '—'}
              </div>
            </div>
            <div>
              <div className="text-xs text-gray-500 mb-1">{t.timeImpact}</div>
              <div className="font-medium">{event.priceImpact?.timeToMarket || '—'}</div>
            </div>
            <div>
              <div className="text-xs text-gray-500 mb-1">Affected</div>
              <div className="font-medium">
                {event.priceImpact?.affectedCommodities?.join(', ') || '—'}
              </div>
            </div>
          </div>

          {/* Recommended Actions */}
          {event.recommendedActions?.length > 0 && (
            <div className="mt-4">
              <h4 className="text-sm font-medium text-gray-700 mb-2">Recommended Actions:</h4>
              <div className="flex flex-wrap gap-2">
                {event.recommendedActions.map((action, i) => (
                  <span key={i} className="px-3 py-1 bg-green-100 text-green-700 rounded-full text-sm">
                    {action}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default SignalsTab;
