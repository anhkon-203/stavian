// frontend/src/components/AlertPanel.jsx
import React, { useState, useEffect, useRef } from 'react';
import { Bell, X, CheckCheck, AlertTriangle } from 'lucide-react';
import { alertService } from '../services/api';

const API = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api';

async function apiGet(path) {
  const url = `${API}${path}`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${path}: ${res.status}`);
  return res.json();
}

export default function AlertPanel({ language = 'vi' }) {
  const [open, setOpen] = useState(false);
  const [alerts, setAlerts] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const panelRef = useRef(null);

  const fetchAlerts = async () => {
    try {
      // Poll from alert_log (new unified alert system — Sprint 3 rebuild)
      const data = await apiGet('/alerts/from-log?limit=30');
      setUnreadCount(data.unread_count || 0);
      setAlerts(data.alerts || []);
    } catch (e) {
      console.error('AlertPanel fetch error:', e);
    }
  };

  // Poll mỗi 30 giây
  useEffect(() => {
    fetchAlerts();
    const interval = setInterval(fetchAlerts, 30000);
    return () => clearInterval(interval);
  }, []);

  // Đóng panel khi click ngoài
  useEffect(() => {
    const handler = (e) => {
      if (panelRef.current && !panelRef.current.contains(e.target)) setOpen(false);
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  const handleAcknowledge = async (alertId) => {
    try {
      await fetch(`${API}/alerts/from-log/${alertId}/acknowledge`, { method: 'POST' });
      setAlerts(prev => prev.map(a => a.id === alertId ? { ...a, acknowledged: true } : a));
      setUnreadCount(prev => Math.max(0, prev - 1));
    } catch (e) {
      console.error(e);
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await fetch(`${API}/alerts/from-log/acknowledge-all`, { method: 'POST' });
      setAlerts(prev => prev.map(a => ({ ...a, acknowledged: true })));
      setUnreadCount(0);
    } catch (e) {
      console.error(e);
    }
  };

  const severityColor = (sev) => {
    if (sev === 'critical') return 'text-rose-500';
    if (sev === 'warning') return 'text-amber-500';
    return 'text-slate-400';
  };

  return (
    <div className="relative" ref={panelRef}>
      {/* Bell button */}
      <button
        onClick={() => setOpen(v => !v)}
        className="relative p-2 rounded-xl bg-gray-100 hover:bg-gray-200 text-gray-600 transition border border-gray-200 cursor-pointer"
        aria-label="Cảnh báo"
      >
        <Bell className="h-4 w-4" />
        {unreadCount > 0 && (
          <span className="absolute -top-1 -right-1 h-4 w-4 bg-rose-500 text-white text-[9px] font-bold rounded-full flex items-center justify-center">
            {unreadCount > 9 ? '9+' : unreadCount}
          </span>
        )}
      </button>

      {/* Dropdown panel */}
      {open && (
        <div className="absolute right-0 top-full mt-2 w-96 bg-white border border-gray-200 rounded-2xl shadow-xl z-50 overflow-hidden">
          <div className="flex items-center justify-between px-4 py-3 border-b border-gray-100">
            <span className="font-semibold text-sm text-gray-800 flex items-center gap-1.5">
              <AlertTriangle className="h-4 w-4 text-amber-500" />
              {language === 'vi' ? 'Cảnh báo realtime' : 'Real-time Alerts'}
            </span>
            <div className="flex items-center gap-1">
              {unreadCount > 0 && (
                <button
                  onClick={handleMarkAllRead}
                  className="text-xs text-indigo-600 hover:text-indigo-800 flex items-center gap-0.5 px-2 py-1 rounded hover:bg-indigo-50 cursor-pointer"
                >
                  <CheckCheck className="h-3 w-3" />
                  {language === 'vi' ? 'Đọc hết' : 'Mark all read'}
                </button>
              )}
              <button onClick={() => setOpen(false)} className="p-1 rounded hover:bg-gray-100 cursor-pointer">
                <X className="h-3.5 w-3.5 text-gray-400" />
              </button>
            </div>
          </div>

          <div className="max-h-80 overflow-y-auto">
            {alerts.length === 0 ? (
              <div className="py-8 text-center text-gray-400 text-sm">
                {language === 'vi' ? 'Không có cảnh báo nào' : 'No alerts'}
              </div>
            ) : (
              alerts.map(alert => (
                <div
                  key={alert.id}
                  className={`px-4 py-3 border-b border-gray-50 hover:bg-gray-50/50 transition-colors ${!alert.acknowledged ? 'bg-amber-50/30' : ''}`}
                >
                  <div className="flex items-start gap-2">
                    <AlertTriangle className={`h-3.5 w-3.5 mt-0.5 shrink-0 ${!alert.acknowledged ? 'text-amber-500 animate-pulse' : severityColor(alert.severity)}`} />
                    <div className="flex-1 min-w-0">
                      <p className="text-xs font-medium text-gray-800 leading-relaxed">{alert.message}</p>
                      <div className="flex items-center gap-2 mt-1">
                        <span className="text-[10px] text-gray-400">
                          {alert.created_at ? alert.created_at.split('T')[0] : ''}
                        </span>
                        {alert.alert_type && (
                          <span className="text-[9px] font-bold px-1.5 py-0.5 rounded bg-slate-100 text-slate-500 border border-slate-200">
                            {alert.alert_type.replace(/_/g, ' ')}
                          </span>
                        )}
                        {alert.delta_pct != null && (
                          <span className={`text-[10px] font-bold ${alert.delta_pct > 0 ? 'text-rose-500' : 'text-emerald-500'}`}>
                            {alert.delta_pct > 0 ? '+' : ''}{alert.delta_pct.toFixed(1)}%
                          </span>
                        )}
                      </div>
                    </div>
                    {!alert.acknowledged && (
                      <button
                        onClick={() => handleAcknowledge(alert.id)}
                        className="shrink-0 text-[10px] text-indigo-500 hover:text-indigo-700 font-bold px-1.5 py-0.5 rounded border border-indigo-200 hover:bg-indigo-50 transition"
                      >
                        {language === 'vi' ? 'OK' : 'ACK'}
                      </button>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
