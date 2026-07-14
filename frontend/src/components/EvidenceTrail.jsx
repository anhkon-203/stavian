import React, { useState } from 'react';
import { ChevronDown, ChevronUp, ExternalLink, Database, Calendar, Sparkles } from 'lucide-react';

/**
 * Render EvidenceBundle — can cu dinh luong cho moi quyet dinh AI.
 *
 * Props:
 *   - bundle: EvidenceBundle | null | undefined (null -> return null, silent fallback)
 *   - language: 'vi' | 'en'
 *   - defaultOpen: boolean (default false)
 *   - title: string (optional, override mac dinh)
 */
export default function EvidenceTrail({ bundle, language = 'vi', defaultOpen = false, title }) {
  const [isOpen, setIsOpen] = useState(defaultOpen);

  if (!bundle || !bundle.steps || bundle.steps.length === 0) return null;

  const summary = language === 'vi' ? bundle.summary_vi : bundle.summary_en;
  const freshness = bundle.data_freshness || {};
  const gaps = bundle.data_gaps || [];
  const isStale = isStaleData(freshness.oldest);

  const defaultTitle = language === 'vi' ? 'Can cu dinh luong' : 'Quantitative Basis';

  return (
    <div className="mt-3 rounded-xl border border-indigo-100/60 bg-gradient-to-br from-indigo-50/40 to-white shadow-sm overflow-hidden">
      <button
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        className="w-full px-4 py-2.5 flex items-center gap-2 text-left hover:bg-indigo-50/40 transition-colors"
        aria-expanded={isOpen}
      >
        <Sparkles className="h-3.5 w-3.5 text-indigo-500 shrink-0" />
        <span className="text-[10px] font-black uppercase tracking-widest text-indigo-600 flex-1">
          {title || defaultTitle}
        </span>
        {!isOpen && summary && (
          <span className="text-[10px] text-slate-500 truncate max-w-[60%]">{summary}</span>
        )}
        {isOpen ? (
          <ChevronUp className="h-3.5 w-3.5 text-slate-400 shrink-0" />
        ) : (
          <ChevronDown className="h-3.5 w-3.5 text-slate-400 shrink-0" />
        )}
      </button>

      {isOpen && (
        <div className="px-4 pb-4 space-y-3 border-t border-indigo-100/50 pt-3 animate-fade-in">
          {summary && (
            <p className="text-[11px] text-slate-700 leading-relaxed font-medium italic">
              {summary}
            </p>
          )}

          {gaps.length > 0 && (
            <div className="text-[10px] text-amber-700 bg-amber-50 border border-amber-200 rounded px-2 py-1">
              {language === 'vi'
                ? `Thieu du lieu: ${gaps.join(', ')}`
                : `Missing: ${gaps.join(', ')}`}
            </div>
          )}

          <ol className="space-y-2.5 list-none pl-0">
            {bundle.steps.map((step, i) => (
              <li
                key={i}
                className="border-l-2 border-indigo-200 pl-3 py-1 relative"
              >
                <div className="flex items-start justify-between gap-2">
                  <span className="text-[10px] font-black uppercase tracking-wider text-indigo-700">
                    {language === 'vi' ? step.label_vi : step.label_en}
                  </span>
                  {step.result !== undefined && step.result !== null && (
                    <span className="text-[10px] font-mono font-bold text-indigo-600 bg-indigo-50 px-1.5 py-0.5 rounded shrink-0">
                      {formatResult(step.result)}
                    </span>
                  )}
                </div>
                {step.formula && (
                  <code className="block text-[10px] text-slate-500 font-mono mt-0.5 leading-relaxed">
                    {step.formula}
                  </code>
                )}
                {step.inputs && step.inputs.length > 0 && (
                  <ul className="mt-1 space-y-0.5">
                    {step.inputs.map((inp, j) => (
                      <li key={j} className="text-[10px] text-slate-600 flex items-start gap-1.5">
                        <Database className="h-2.5 w-2.5 text-slate-400 mt-0.5 shrink-0" />
                        <span className="font-mono">{inp.name}</span>
                        <span className="text-slate-500">=</span>
                        <span className="font-mono font-bold text-slate-700">
                          {inp.value}
                          {inp.unit && <span className="text-slate-400 ml-0.5">{inp.unit}</span>}
                        </span>
                        {inp.source && (
                          <span className="text-slate-400 text-[9px]">({inp.source})</span>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
                {step.note && (
                  <p className="text-[10px] text-slate-500 italic mt-1">{step.note}</p>
                )}
              </li>
            ))}
          </ol>

          {freshness.sources_count > 0 && (
            <div className="flex items-center gap-2 text-[10px] text-slate-500 border-t border-slate-100 pt-2">
              <Calendar className="h-2.5 w-2.5" />
              <span>
                {language === 'vi'
                  ? `${freshness.sources_count} nguon du lieu`
                  : `${freshness.sources_count} data sources`}
              </span>
              {freshness.oldest && (
                <span className={isStale ? 'text-amber-600 font-bold' : ''}>
                  {isStale
                    ? (language === 'vi' ? '. Du lieu cu (>7 ngay)' : '. Stale (>7d)')
                    : `. ${freshness.oldest.split('T')[0]}`}
                </span>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function formatResult(v) {
  if (typeof v === 'boolean') return v ? 'Y' : 'N';
  if (typeof v === 'number') {
    return Number.isInteger(v) ? v.toString() : v.toFixed(2);
  }
  return String(v);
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