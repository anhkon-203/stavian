import React from 'react';
import { TrendingUp, TrendingDown, LineChart } from 'lucide-react';

const SCENARIO_ORDER = ['bear', 'base', 'bull'];

const ICON_PROPS = {
  bear: { Icon: TrendingDown, color: '#ef4444', bg: 'bg-rose-50' },
  base: { Icon: LineChart, color: '#a855f7', bg: 'bg-purple-50' },
  bull: { Icon: TrendingUp, color: '#22c55e', bg: 'bg-emerald-50' },
};

function ScenarioCard({ scenarioKey, data, language = 'vi' }) {
  if (!data) return null;

  const color = data.color || (scenarioKey === 'bear' ? '#ef4444' : scenarioKey === 'bull' ? '#22c55e' : '#a855f7');
  const label = language === 'vi' ? data.label_vi : data.label_en;
  const { Icon } = ICON_PROPS[scenarioKey] || ICON_PROPS.base;

  // Forecast: get 30d price (last point)
  const forecast = data.forecast || [];
  const lastPoint = forecast[forecast.length - 1];
  const firstPoint = forecast[0];
  const finalPrice = lastPoint?.price;
  const changeSign = data.price_change_pct_30d != null
    ? (data.price_change_pct_30d > 0 ? '▲' : data.price_change_pct_30d < 0 ? '▼' : '→')
    : '→';
  const changePct = data.price_change_pct_30d != null
    ? `${changeSign} ${Math.abs(data.price_change_pct_30d).toFixed(1)}%`
    : '—';

  const triggerFactors = data.trigger_factors || [];

  return (
    <div style={{
      flex: 1,
      border: `2px solid ${color}`,
      borderRadius: '12px',
      padding: '16px',
      backgroundColor: `${color}11`,
      minWidth: 0,
    }}>
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '12px' }}>
        <span style={{
          display: 'inline-flex',
          alignItems: 'center',
          justifyContent: 'center',
          width: 28,
          height: 28,
          borderRadius: 8,
          backgroundColor: `${color}1A`,
          color,
        }}>
          <Icon size={16} strokeWidth={2.5} />
        </span>
        <div>
          <div style={{ fontWeight: 700, color, fontSize: '0.85rem', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            {label}
          </div>
        </div>
      </div>

      {/* Price change */}
      <div style={{ marginBottom: '12px', padding: '8px', backgroundColor: `${color}22`, borderRadius: '8px' }}>
        <div style={{ fontSize: '1.3rem', fontWeight: 700, color }}>
          {changePct} <span style={{ fontSize: '0.8rem', color: '#94a3b8' }}>(30 ngày)</span>
        </div>
        {finalPrice != null && (
          <div style={{ fontSize: '0.8rem', color: '#94a3b8', marginTop: '2px' }}>
            Mức giá ước tính: <strong style={{ color: '#e2e8f0' }}>${finalPrice.toLocaleString()}/tấn</strong>
          </div>
        )}
      </div>

      {/* Trigger factors */}
      {triggerFactors.length > 0 && (
        <div>
          <div style={{ fontSize: '0.7rem', textTransform: 'uppercase', letterSpacing: '0.08em', color: '#64748b', marginBottom: '6px' }}>
            Yếu tố tác động
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
            {triggerFactors.map((tf, i) => {
              const pct = tf.change_pct != null ? `${tf.change_pct > 0 ? '+' : ''}${tf.change_pct}%` : (tf.delta != null ? `${tf.delta > 0 ? '+' : ''}${tf.delta}` : '');
              const impact = language === 'vi' ? (tf.impact_vi || tf.impact) : (tf.impact_en || tf.impact);
              return (
                <div key={i} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '4px' }}>
                  <span style={{ fontSize: '0.75rem', color: '#94a3b8', flex: 1 }}>
                    <strong style={{ color: '#cbd5e1' }}>{tf.factor}</strong>
                    {impact ? `: ${impact}` : ''}
                  </span>
                  {pct && (
                    <span style={{ fontSize: '0.75rem', fontWeight: 600, color, whiteSpace: 'nowrap' }}>{pct}</span>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Base scenario: no trigger factors */}
      {triggerFactors.length === 0 && (
        <div style={{ fontSize: '0.75rem', color: '#64748b', fontStyle: 'italic' }}>
          Không có yếu tố tác động — kịch bản baseline
        </div>
      )}
    </div>
  );
}

export default function ScenarioAnalysisPanel({ scenarios, language = 'vi' }) {
  if (!scenarios) return null;

  // Check if we have enriched data (with label_vi) or legacy data (just forecast arrays)
  const isEnriched = scenarios.base && typeof scenarios.base === 'object' && scenarios.base.label_vi;
  if (!isEnriched) return null;

  return (
    <div style={{ marginTop: '24px' }}>
      <div style={{
        fontSize: '0.7rem',
        textTransform: 'uppercase',
        letterSpacing: '0.1em',
        color: '#64748b',
        marginBottom: '12px',
        fontWeight: 600,
      }}>
        Phân tích kịch bản
      </div>
      <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
        {SCENARIO_ORDER.map(key => (
          <ScenarioCard
            key={key}
            scenarioKey={key}
            data={scenarios[key]}
            language={language}
          />
        ))}
      </div>
    </div>
  );
}
