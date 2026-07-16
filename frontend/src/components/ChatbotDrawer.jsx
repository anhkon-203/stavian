import React, { useState, useRef, useEffect, useMemo } from 'react';
import {
  Bot,
  X,
  Send,
  Trash2,
  Sparkles,
  RefreshCw,
  Clock,
  BrainCircuit
} from 'lucide-react';
import { chatService } from '../services/api';

const STORAGE_KEY = 'stavian_chat_messages';

const COMMODITY_OPTIONS = [
  { value: 'overview', label: 'Tổng quan' },
  { value: 'PP', label: 'PP' },
  { value: 'PE', label: 'PE' },
  { value: 'PVC', label: 'PVC' },
];

const DEFAULT_WELCOME_VI = `Xin chào! Tôi là **Trợ lý Stavian AI** - đã sẵn sàng hỗ trợ bạn về thị trường nhựa nguyên liệu.\n\nTôi có thể giúp bạn:\n1. Phân tích xu hướng giá PP, PE, PVC\n2. Dự báo thị trường 30 ngày tới\n3. Khuyến nghị xuất nhập khẩu tối ưu\n4. Giải đáp thắc mắc về logistics, thuế`;

const DEFAULT_WELCOME_EN = `Hello! I'm your **Stavian AI Copilot** - ready to assist with commodity market insights.\n\nI can help you with:\n1. Analyze PP, PE, PVC price trends\n2. Forecast market outlook for next 30 days\n3. Recommend optimal import/export strategies\n4. Answer questions about logistics and tariffs`;

function loadMessages(language) {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved) {
      const parsed = JSON.parse(saved);
      if (Array.isArray(parsed) && parsed.length > 0) return parsed;
    }
  } catch (e) { /* ignore */ }
  return [{
    id: Date.now(),
    role: 'assistant',
    content: language === 'vi' ? DEFAULT_WELCOME_VI : DEFAULT_WELCOME_EN,
    time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    source: 'System'
  }];
}

function saveMessages(messages) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(messages));
  } catch (e) { /* ignore */ }
}

export default function ChatbotDrawer({ language = 'vi' }) {
  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState(() => loadMessages(language));
  const [inputText, setInputText] = useState('');
  const [loading, setLoading] = useState(false);
  const [contextLoading, setContextLoading] = useState(false);
  const [context, setContext] = useState({ insights: {}, suggestedQuestions: [], events: [] });
  const [activeCommodity, setActiveCommodity] = useState('overview');
  const [contextCollapsed, setContextCollapsed] = useState(true);
  const messagesEndRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  useEffect(() => {
    if (!isOpen) return;
    let cancelled = false;
    const fetchContext = async () => {
      setContextLoading(true);
      try {
        const [insightsRes, eventsRes] = await Promise.all([
          chatService.getInsights(activeCommodity),
          chatService.getEvents(activeCommodity),
        ]);
        if (!cancelled) {
          setContext({
            insights: insightsRes || {},
            suggestedQuestions: insightsRes?.suggestedQuestions || [],
            events: eventsRes?.events || [],
          });
        }
      } catch (err) {
        console.error(err);
      } finally {
        if (!cancelled) setContextLoading(false);
      }
    };
    fetchContext();
    return () => { cancelled = true; };
  }, [isOpen, activeCommodity]);

  useEffect(() => {
    saveMessages(messages);
  }, [messages]);

  const handleSend = async (text) => {
    const message = (text || inputText).trim();
    if (!message || loading) return;
    setInputText('');
    const userMsg = {
      id: Date.now(),
      role: 'user',
      content: message,
      time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    };
    const newMessages = [...messages, userMsg];
    setMessages(newMessages);
    setLoading(true);
    try {
      const history = newMessages.slice(1).map((m) => ({ role: m.role, content: m.content }));
      const res = await chatService.sendQuery(message, history, activeCommodity);
      const assistantMsg = {
        id: Date.now() + 1,
        role: 'assistant',
        content: res.reply,
        time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        source: res.source,
        suggestedQuestions: res.suggestedQuestions,
        insights: res.insights
      };
      setMessages((prev) => [...prev, assistantMsg]);
      if (res.suggestedQuestions?.length) setContext((prev) => ({ ...prev, suggestedQuestions: res.suggestedQuestions }));
      if (res.insights) setContext((prev) => ({ ...prev, insights: res.insights }));
    } catch (err) {
      console.error(err);
      setMessages((prev) => [...prev, {
        id: Date.now() + 1,
        role: 'assistant',
        content: language === 'vi' ? 'Đã xảy ra lỗi kết nối với AI.' : 'AI connection failed.',
        time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      }]);
    } finally {
      setLoading(false);
    }
  };

  const handleClear = () => {
    if (window.confirm(language === 'vi' ? 'Bạn có chắc chắn muốn xóa lịch sử trò chuyện?' : 'Are you sure you want to clear the chat history?')) {
      const welcome = {
        id: Date.now(),
        role: 'assistant',
        content: language === 'vi' ? DEFAULT_WELCOME_VI : DEFAULT_WELCOME_EN,
        time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        source: 'System'
      };
      setMessages([welcome]);
      localStorage.removeItem(STORAGE_KEY);
    }
  };

  const lastBot = useMemo(() => [...messages].reverse().find((m) => m.role === 'assistant'), [messages]);
  const suggestions = lastBot?.suggestedQuestions || context.suggestedQuestions;
  const insights = context.insights || {};
  const events = context.events || [];

  const renderBotText = (text) => {
    const raw = String(text || '').trim();
    if (!raw) return null;
    const blocks = raw.split(/\n{2,}/);
    const nodes = [];
    let listBuffer = [];

    const flushList = () => {
      if (listBuffer.length) {
        nodes.push(
          <ul key={`list-${nodes.length}`} className="list-disc list-inside space-y-1.5 my-2 pl-2">
            {listBuffer.map((item, idx) => {
              const parts = item.split(/\*\*(.+?)\*\*/g);
              return <li key={idx} className="text-xs text-slate-700">{parts.map((p, i) => i % 2 === 1 ? <strong key={i} className="text-slate-900">{p}</strong> : p)}</li>;
            })}
          </ul>
        );
        listBuffer = [];
      }
    };

    blocks.forEach((block) => {
      const trimmed = block.trim();
      if (!trimmed) return;

      // Headers
      const headerMatch = trimmed.match(/^###\s+(.+)$/);
      if (headerMatch) {
        flushList();
        nodes.push(<h5 key={`h-${nodes.length}`} className="text-xs font-black text-indigo-600 uppercase tracking-wider mt-3 mb-1">{headerMatch[1]}</h5>);
        return;
      }

      // Numbered lists (1. item)
      const numberedMatch = trimmed.match(/^(\d+)\.\s+(.+)$/s);
      if (numberedMatch) {
        listBuffer.push(numberedMatch[2].trim());
        return;
      }

      // Bullet lists (- item or * item)
      const bulletMatch = trimmed.match(/^[-*]\s+(.+)$/);
      if (bulletMatch) {
        listBuffer.push(bulletMatch[1].trim());
        return;
      }

      flushList();
      const parts = trimmed.split(/\*\*(.+?)\*\*/g);
      nodes.push(<p key={`p-${nodes.length}`} className="leading-relaxed text-xs text-slate-700">{parts.map((p, i) => i % 2 === 1 ? <strong key={i} className="text-slate-900 font-semibold">{p}</strong> : p)}</p>);
    });

    flushList();
    return nodes;
  };

  return (
    <>
      <button
        onClick={() => setIsOpen(true)}
        className={`fixed bottom-6 right-6 z-40 p-4 bg-indigo-600 hover:bg-indigo-700 text-white rounded-full shadow-2xl transition-all border border-indigo-500/20 ${isOpen ? 'scale-0 pointer-events-none opacity-0' : 'scale-100 opacity-100'}`}
        aria-label="Open AI Assistant"
      >
        <Bot className="h-6 w-6" />
        <span className="absolute -top-1 -right-1 flex h-3 w-3">
          <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
          <span className="relative inline-flex rounded-full h-3 w-3 bg-emerald-500" />
        </span>
      </button>

      {isOpen && (
        <div className="fixed inset-0 bg-black/30 dark:bg-black/50 backdrop-blur-sm z-40 transition-opacity duration-300" onClick={() => setIsOpen(false)} />
      )}

      <div
        className={`fixed top-0 right-0 h-[100dvh] sm:h-full w-full sm:w-[440px] bg-white dark:bg-gray-900 border-l border-gray-200 dark:border-gray-800 shadow-2xl z-50 flex flex-col transition-all duration-300 ease-in-out transform ${isOpen ? 'translate-x-0' : 'translate-x-full'}`}
      >
        <div className="p-4 border-b border-gray-200 dark:border-gray-800 flex items-center justify-between bg-gray-50/50 dark:bg-gray-800/40">
          <div className="flex items-center gap-2.5">
            <div className="p-2 bg-indigo-500/10 rounded-xl text-indigo-500"><BrainCircuit className="h-5 w-5" /></div>
            <div>
              <h3 className="text-sm font-bold text-gray-900 dark:text-white flex items-center gap-1.5">
                {language === 'vi' ? 'Trợ Lý Stavian AI' : 'Stavian AI Copilot'}
                <span className="text-[10px] font-semibold bg-emerald-500/10 text-emerald-500 border border-emerald-500/15 px-1.5 py-0.5 rounded-md flex items-center gap-0.5">
                  <Sparkles className="h-2.5 w-2.5" /> {language === 'vi' ? 'Có ngữ cảnh' : 'Context-aware'}
                </span>
              </h3>
              <p className="text-[10px] text-gray-400">{language === 'vi' ? 'Trực tuyến & sẵn sàng hỗ trợ' : 'Online & ready to assist'}</p>
            </div>
          </div>
          <div className="flex items-center gap-1.5">
            <button onClick={handleClear} title={language === 'vi' ? 'Xóa Lịch Sử Trò Chuyện' : 'Clear Chat History'} className="p-2 hover:bg-gray-100 dark:hover:bg-gray-800 rounded-lg text-gray-400 hover:text-rose-500 transition-colors"><Trash2 className="h-4.5 w-4.5" /></button>
            <button onClick={() => setIsOpen(false)} className="p-2 hover:bg-gray-100 dark:hover:bg-gray-800 rounded-lg text-gray-400 hover:text-gray-900 dark:hover:text-white transition-colors"><X className="h-4.5 w-4.5" /></button>
          </div>
        </div>

        <div className="p-3 border-b border-gray-200 dark:border-gray-800 flex items-center gap-2 bg-white dark:bg-gray-900">
          <select value={activeCommodity} onChange={(e) => setActiveCommodity(e.target.value)} className="px-3 py-1.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs font-semibold focus:outline-none focus:border-indigo-500">
            {COMMODITY_OPTIONS.map((opt) => <option key={opt.value} value={opt.value}>{opt.label}</option>)}
          </select>
          <button onClick={() => setContextCollapsed((v) => !v)} className="px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-800 text-[10px] font-bold text-slate-700 dark:text-slate-200">
            {contextCollapsed ? (language === 'vi' ? 'Ngữ cảnh' : 'Context') : (language === 'vi' ? 'Ẩn ngữ cảnh' : 'Hide context')}
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-4 space-y-4 bg-gray-50/20 dark:bg-gray-950/20">
          {messages.map((msg) => (
            <div key={msg.id} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div className="flex flex-col gap-1">
                <div
                  className={`max-w-[92%] rounded-2xl px-4 py-3 text-sm shadow-sm transition-all ${
                    msg.role === 'user'
                      ? 'bg-indigo-600 text-white rounded-br-none'
                      : 'bg-white dark:bg-gray-800 text-gray-800 dark:text-gray-200 border border-gray-100 dark:border-gray-800 rounded-bl-none'
                  }`}
                >
                  <div className="leading-relaxed text-sm">
                    {msg.role === 'assistant' ? renderBotText(msg.content) : msg.content}
                  </div>
                  <div className={`mt-1.5 flex items-center justify-between text-[9px] gap-2 ${msg.role === 'user' ? 'text-indigo-200/80' : 'text-gray-400'}`}>
                    <span className="flex items-center gap-0.5"><Clock className="h-2.5 w-2.5" />{msg.time}</span>
                    {msg.role === 'assistant' && msg.source && <span className="font-semibold bg-gray-100 dark:bg-gray-900/60 px-1 py-0.5 rounded text-[8px]">{language === 'vi' ? 'Nguồn' : 'Source'}: {msg.source}</span>}
                  </div>
                </div>
                {msg.role === 'assistant' && msg.suggestedQuestions?.length ? (
                  <div className="flex flex-wrap gap-1.5 px-1">
                    {msg.suggestedQuestions.slice(0, 3).map((q) => (
                      <button key={q} onClick={() => handleSend(q)} className="px-2.5 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-[10px] font-semibold text-slate-700 dark:text-slate-200 hover:border-indigo-500 transition-colors">{q}</button>
                    ))}
                  </div>
                ) : null}
              </div>
            </div>
          ))}
          {loading && (
            <div className="flex justify-start">
              <div className="max-w-[85%] bg-white dark:bg-gray-800 border border-gray-100 dark:border-gray-800 rounded-2xl rounded-bl-none px-4 py-3 text-sm text-gray-500 flex items-center gap-2">
                <RefreshCw className="h-3.5 w-3.5 animate-spin text-indigo-500" />
                {language === 'vi' ? 'Đang suy nghĩ...' : 'Thinking...'}
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        {!contextCollapsed && (
          <div className="border-t border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900">
            <div className="p-3 space-y-2 text-[10px] text-slate-700">
              <div className="flex items-center justify-between">
                <span className="font-bold text-slate-900">{language === 'vi' ? 'Ngữ cảnh thị trường' : 'Market Context'}</span>
                {contextLoading && <span className="text-slate-400">{language === 'vi' ? 'Đang cập nhật...' : 'Refreshing...'}</span>}
              </div>
              <div className="flex flex-wrap gap-1.5">
                {insights?.latest_price_date ? <span className="px-2 py-0.5 rounded-full bg-slate-100 border border-slate-200 font-bold">{language === 'vi' ? 'Giá' : 'Price'}: {insights.latest_price_date}</span> : null}
                {insights?.has_fresh_price_data ? <span className="px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-700 border border-emerald-500/20 font-bold">{language === 'vi' ? 'Có dữ liệu giá' : 'Price data ready'}</span> : null}
                {insights?.has_sap_data ? <span className="px-2 py-0.5 rounded-full bg-indigo-500/10 text-indigo-700 border border-indigo-500/20 font-bold">{language === 'vi' ? 'Có SAP' : 'SAP ready'}</span> : null}
                {insights?.forecast ? <span className="px-2 py-0.5 rounded-full bg-amber-500/10 text-amber-700 border border-amber-500/20 font-bold">TimesFM {insights.forecast.direction}</span> : null}
                <span className="px-2 py-0.5 rounded-full bg-slate-100 border border-slate-200 font-bold">{language === 'vi' ? 'Sự kiện' : 'Events'}: {events?.length || 0}</span>
              </div>
            </div>
          </div>
        )}

        <div className="p-3 border-t border-gray-200 dark:border-gray-800 flex flex-col gap-2 bg-gray-50/50 dark:bg-gray-800/40">
          {messages.length <= 1 && (
            <div className="flex flex-wrap gap-2">
              {(suggestions || []).slice(0, 4).map((q) => (
                <button key={q} onClick={() => handleSend(q)} className="px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-[10px] font-semibold text-slate-700 dark:text-slate-200 hover:border-indigo-500 transition-colors">{q}</button>
              ))}
            </div>
          )}
          <form onSubmit={(e) => { e.preventDefault(); handleSend(); }} className="flex gap-2 items-center">
            <input
              type="text"
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              placeholder={language === 'vi' ? 'Hỏi theo ngữ cảnh thị trường...' : 'Ask within live market context...'}
              disabled={loading}
              className="flex-1 bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-700/50 rounded-xl px-4 py-2.5 text-sm text-gray-900 dark:text-white placeholder-gray-400 focus:outline-none focus:border-indigo-500 disabled:opacity-50"
            />
            <button type="submit" disabled={!inputText.trim() || loading} className="p-2.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl disabled:opacity-40 disabled:hover:bg-indigo-600 transition-colors click-scale flex items-center justify-center shrink-0">
              <Send className="h-4.5 w-4.5" />
            </button>
          </form>
        </div>
      </div>
    </>
  );
}
