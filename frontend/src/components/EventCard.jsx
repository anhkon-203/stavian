/**
 * EventCard — reusable card for displaying a qualitative market event.
 * Used in Overview grid and commodity commodity tab event feeds.
 */
import React from 'react';
import { TrendingUp, TrendingDown, Minus } from 'lucide-react';

const IMPACT_STYLES = {
  Bullish: {
    badge: 'bg-emerald-50 text-emerald-600 border border-emerald-200/60',
    icon: TrendingUp,
    iconColor: 'text-emerald-500',
    glow: 'hover:shadow-emerald-100',
  },
  Bearish: {
    badge: 'bg-rose-50 text-rose-600 border border-rose-200/60',
    icon: TrendingDown,
    iconColor: 'text-rose-500',
    glow: 'hover:shadow-rose-100',
  },
  Neutral: {
    badge: 'bg-amber-50 text-amber-600 border border-amber-200/60',
    icon: Minus,
    iconColor: 'text-amber-500',
    glow: '',
  },
};

const SEVERITY_DOT = {
  High: 'bg-rose-400',
  Medium: 'bg-amber-400',
  Low: 'bg-emerald-400',
};

/**
 * @param {object} event - Normalized event from DocumentService.getEvents()
 * @param {'card'|'row'} variant - 'card' for grid layout, 'row' for inline list
 */
export default function EventCard({ event, variant = 'card' }) {
  const style = IMPACT_STYLES[event.impact] || IMPACT_STYLES.Neutral;
  const ImpactIcon = style.icon;
  const severityDot = SEVERITY_DOT[event.severity] || 'bg-gray-300';

  if (variant === 'row') {
    return (
      <div className="flex gap-3 text-xs border-b border-gray-100 last:border-0 pb-3 last:pb-0">
        <span className={`px-2 py-0.5 rounded text-[9px] font-bold shrink-0 h-fit mt-0.5 ${style.badge}`}>
          <ImpactIcon className={`h-2.5 w-2.5 inline mr-0.5 ${style.iconColor}`} />
          {event.impact}
        </span>
        <div className="flex-1 min-w-0">
          <div className="flex justify-between items-center text-[10px] text-gray-400 mb-0.5 gap-2">
            <span className="font-semibold text-indigo-600 truncate">{event.eventType}</span>
            <span className="shrink-0">{event.date}</span>
          </div>
          <p className="text-gray-700 leading-relaxed line-clamp-2">{event.summary}</p>
          {event.source && (
            <span className="text-[9px] text-gray-400 mt-0.5 block">📰 {event.source}</span>
          )}
        </div>
      </div>
    );
  }

  // Card variant (grid layout)
  return (
    <div className={`glass-effect p-5 rounded-2xl hover:shadow-md transition-all flex flex-col justify-between group ${style.glow}`}>
      <div>
        <div className="flex justify-between items-center gap-2 mb-3">
          <span className={`px-2.5 py-1 rounded-full text-[9px] font-bold flex items-center gap-1 ${style.badge}`}>
            <ImpactIcon className={`h-3 w-3 ${style.iconColor}`} />
            {event.impact}
          </span>
          <div className="flex items-center gap-1.5">
            <span className={`w-2 h-2 rounded-full ${severityDot}`} title={`Severity: ${event.severity}`} />
            <span className="text-[9px] text-indigo-600 font-bold bg-indigo-50 px-1.5 py-0.5 rounded">
              {event.commodity?.toUpperCase() || 'N/A'}
            </span>
          </div>
        </div>
        <h4 className="text-xs font-bold text-gray-900 mb-1.5 leading-snug">{event.eventType}</h4>
        <p className="text-xs text-gray-600 leading-relaxed line-clamp-3">{event.summary}</p>
      </div>
      <div className="flex justify-between items-center text-[10px] text-gray-400 border-t border-gray-100 pt-3 mt-4">
        <span className="font-medium text-gray-500 truncate max-w-[55%]">{event.source || event.region}</span>
        <span className="shrink-0">{event.date}</span>
      </div>
    </div>
  );
}
