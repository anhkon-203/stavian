import React, { useState } from 'react';
import { ChevronDown, ChevronUp, CheckCircle2, AlertCircle, TrendingUp, TrendingDown, Package, DollarSign, Info } from 'lucide-react';

/**
 * ReasoningRenderer - Render markdown-like rationale từ backend.
 * Hỗ trợ: ## headers, **bold**, 1. numbered lists, - bullet lists
 */
export function ReasoningRenderer({ content, language = 'vi' }) {
  if (!content) return null;

  const blocks = content.split(/\n{2,}/);
  const nodes = [];
  let listBuffer = [];

  const flushList = (type = 'ul') => {
    if (!listBuffer.length) return;
    const Tag = type === 'ol' ? 'ol' : 'ul';
    const listClass = type === 'ol'
      ? 'list-decimal list-inside space-y-1 ml-3'
      : 'list-disc list-inside space-y-1 ml-3';
    nodes.push(
      <Tag key={`list-${nodes.length}`} className={listClass}>
        {listBuffer.map((item, idx) => (
          <li key={idx} className="text-[11px] text-slate-700 leading-relaxed">
            {renderInline(item)}
          </li>
        ))}
      </Tag>
    );
    listBuffer = [];
  };

  const renderInline = (text) => {
    const parts = text.split(/(\*\*[^*]+\*\*)/g);
    return parts.map((part, idx) => {
      if (part.startsWith('**') && part.endsWith('**')) {
        return <strong key={idx} className="font-bold text-slate-900">{part.slice(2, -2)}</strong>;
      }
      return part;
    });
  };

  blocks.forEach((block) => {
    const trimmed = block.trim();
    if (!trimmed) return;

    // ## Headers
    const headerMatch = trimmed.match(/^##\s+(.+)$/);
    if (headerMatch) {
      flushList();
      const icon = headerMatch[1].includes('SELL') ? (
        <TrendingUp className="h-3.5 w-3.5 text-emerald-600" />
      ) : headerMatch[1].includes('HOLD') ? (
        <Info className="h-3.5 w-3.5 text-amber-600" />
      ) : (
        <Package className="h-3.5 w-3.5 text-slate-600" />
      );
      nodes.push(
        <div key={`h-${nodes.length}`} className="flex items-center gap-2 mt-3 mb-1">
          {icon}
          <h4 className="text-xs font-black text-slate-800 uppercase tracking-wide">
            {renderInline(headerMatch[1])}
          </h4>
        </div>
      );
      return;
    }

    // Numbered lists
    const numberedItems = trimmed.match(/^\d+\.\s+(.+)$/gm);
    if (numberedItems) {
      flushList('ul');
      numberedItems.forEach((item) => {
        const match = item.match(/^\d+\.\s+(.+)$/);
        if (match) listBuffer.push(match[1].trim());
      });
      flushList('ol');
      return;
    }

    // Bullet lists
    const bulletItems = trimmed.match(/^-\s+(.+)$/gm);
    if (bulletItems && bulletItems.length > 0 && !trimmed.includes('\n- ')) {
      // Multiple bullets on same block
      flushList('ul');
      bulletItems.forEach((item) => {
        const match = item.match(/^-\s+(.+)$/);
        if (match) listBuffer.push(match[1].trim());
      });
      flushList('ul');
      return;
    }

    // Single bullet
    const singleBullet = trimmed.match(/^-\s+(.+)$/);
    if (singleBullet) {
      listBuffer.push(singleBullet[1].trim());
      flushList('ul');
      return;
    }

    flushList();
    nodes.push(
      <p key={`p-${nodes.length}`} className="text-[11px] text-slate-600 leading-relaxed">
        {renderInline(trimmed)}
      </p>
    );
  });

  flushList();
  return <div className="space-y-1">{nodes}</div>;
}

/**
 * EvidenceTrail - Hiển thị căn cứ đơn giản để thuyết phục user.
 * Chỉ show: summary + key metrics + confidence badge.
 * KHÔNG show: formula, input names, database technical details.
 *
 * Props:
 *   - bundle: EvidenceBundle | null | undefined
 *   - language: 'vi' | 'en'
 */
export default function EvidenceTrail({ bundle, language = 'vi' }) {
  const [isOpen, setIsOpen] = useState(false);

  if (!bundle || !bundle.steps || bundle.steps.length === 0) return null;

  const steps = bundle.steps || [];
  const freshness = bundle.data_freshness || {};
  const isStale = isStaleData(freshness.oldest);

  // Tính confidence tổng hợp (trung bình result nếu là số)
  const avgConfidence = steps.reduce((acc, step) => {
    if (typeof step.result === 'number' && step.result > 0) {
      return acc + step.result;
    }
    return acc;
  }, 0) / (steps.length || 1);

  return (
    <div className="mt-3 rounded-xl border border-indigo-100/60 bg-gradient-to-br from-indigo-50/30 to-white shadow-sm overflow-hidden">
      <button
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        className="w-full px-4 py-2.5 flex items-center gap-2 text-left hover:bg-indigo-50/40 transition-colors"
        aria-expanded={isOpen}
      >
        <CheckCircle2 className="h-3.5 w-3.5 text-indigo-500 shrink-0" />
        <span className="text-[10px] font-black uppercase tracking-widest text-indigo-600 flex-1">
          {language === 'vi' ? 'Căn cứ phân tích' : 'Analysis Basis'}
        </span>
        {isOpen ? (
          <ChevronUp className="h-3.5 w-3.5 text-slate-400 shrink-0" />
        ) : (
          <ChevronDown className="h-3.5 w-3.5 text-slate-400 shrink-0" />
        )}
      </button>

      {isOpen && (
        <div className="px-4 pb-3 border-t border-indigo-100/50 pt-3 space-y-2.5 animate-fade-in">
          {/* Summary */}
          {bundle.summary_vi && (
            <p className="text-[11px] text-slate-600 dark:text-slate-300 leading-relaxed font-medium">
              {language === 'vi' ? bundle.summary_vi : bundle.summary_en}
            </p>
          )}

          {/* Key metrics grid */}
          <div className="grid grid-cols-2 gap-2">
            {steps.slice(0, 4).map((step, i) => (
              <div key={i} className="p-2 rounded-lg bg-white/60 dark:bg-neutral-800/30 border border-indigo-100/50">
                <div className="flex items-center justify-between">
                  <span className="text-[9px] font-bold text-indigo-500 uppercase tracking-wider">
                    {language === 'vi' ? step.label_vi : step.label_en}
                  </span>
                  {typeof step.result === 'number' && step.result > 0 && step.result <= 100 && (
                    <span className="text-[10px] font-black text-indigo-600">
                      {step.result.toFixed(0)}%
                    </span>
                  )}
                </div>
                {/* Show first input value if available */}
                {step.inputs && step.inputs.length > 0 && (
                  <div className="mt-1 text-[10px] text-slate-500">
                    {step.inputs[0].value} {step.inputs[0].unit}
                  </div>
                )}
              </div>
            ))}
          </div>

          {/* Data freshness */}
          <div className="flex items-center gap-2 text-[9px]">
            {isStale ? (
              <AlertCircle className="h-3 w-3 text-amber-500" />
            ) : (
              <div className="w-2 h-2 rounded-full bg-emerald-400" />
            )}
            <span className={isStale ? 'text-amber-600 font-medium' : 'text-slate-400'}>
              {isStale
                ? (language === 'vi' ? 'Dữ liệu cũ hơn 7 ngày' : 'Data older than 7 days')
                : (language === 'vi' ? `${freshness.sources_count || steps.length} nguồn dữ liệu` : `${freshness.sources_count || steps.length} data sources`)}
            </span>
          </div>
        </div>
      )}
    </div>
  );
}

function isStaleData(oldestIso) {
  if (!oldestIso) return false;
  try {
    const oldest = new Date(oldestIso);
    const ageMs = Date.now() - oldest.getTime();
    return ageMs > 7 * 24 * 60 * 60 * 1000;
  } catch {
    return false;
  }
}
