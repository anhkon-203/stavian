// frontend/src/components/AlertPanel.jsx
import React, { useState, useEffect, useRef } from 'react';
import { Bell, X, CheckCheck, AlertTriangle } from 'lucide-react';
import { alertService } from '../services/api';

export default function AlertPanel({ language = 'vi' }) {
  const [open, setOpen] = useState(false);
  const [events, setEvents] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const panelRef = useRef(null);

  const fetchData = async () => {
    try {
      const data = await alertService.listAlerts();
      setUnreadCount(data.unread_count || 0);
      const evts = await alertService.getEvents();
      setEvents(evts);
    } catch (e) {
      console.error(e);
    }
  };

  // Poll mỗi 30 giây
  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 30000);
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

  const handleMarkAllRead = async () => {
    try {
      await alertService.markAllRead();
      setUnreadCount(0);
      setEvents(prev => prev.map(e => ({ ...e, is_read: true })));
    } catch (e) {
      console.error(e);
    }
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
        <div className="absolute right-0 top-full mt-2 w-80 bg-white border border-gray-200 rounded-2xl shadow-xl z-50 overflow-hidden">
          <div className="flex items-center justify-between px-4 py-3 border-b border-gray-100">
            <span className="font-semibold text-sm text-gray-800 flex items-center gap-1.5">
              <AlertTriangle className="h-4 w-4 text-amber-500" />
              {language === 'vi' ? 'Cảnh báo giá' : 'Price Alerts'}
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

          <div className="max-h-72 overflow-y-auto">
            {events.length === 0 ? (
              <div className="py-8 text-center text-gray-400 text-sm">
                {language === 'vi' ? 'Không có cảnh báo nào' : 'No alerts'}
              </div>
            ) : (
              events.map(ev => (
                <div
                  key={ev.id}
                  className={`px-4 py-3 border-b border-gray-50 hover:bg-gray-50/50 transition-colors ${!ev.is_read ? 'bg-amber-50/30' : ''}`}
                >
                  <div className="flex items-start gap-2">
                    <AlertTriangle className={`h-3.5 w-3.5 mt-0.5 shrink-0 ${!ev.is_read ? 'text-amber-500 animate-pulse' : 'text-gray-300'}`} />
                    <div>
                      <p className="text-xs font-medium text-gray-800 leading-relaxed">{ev.message}</p>
                      <p className="text-[10px] text-gray-400 mt-0.5">
                        {ev.triggered_at ? ev.triggered_at.split(' ')[0] : ''}
                      </p>
                    </div>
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
