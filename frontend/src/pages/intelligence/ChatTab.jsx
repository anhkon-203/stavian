import React, { useState, useEffect, useRef, useMemo } from 'react';
import { Bot, Send, Trash2, Sparkles, RefreshCw, Clock, MapPin, Calendar, FileText } from 'lucide-react';
import { chatService } from '../../services/api';
import EvidenceTrail from '../../components/EvidenceTrail';

const commodityOptions = [
  { value: 'overview', label: 'Tổng quan' },
  { value: 'PP', label: 'PP' },
  { value: 'PE', label: 'PE' },
  { value: 'PVC', label: 'PVC' },
];

const impactOptions = [
  { value: 'All', label: 'Tất cả tác động' },
  { value: 'Bullish', label: 'Tăng giá (Bullish)' },
  { value: 'Bearish', label: 'Giảm giá (Bearish)' },
  { value: 'Neutral', label: 'Trung lập' },
];

const severityOptions = [
  { value: 'All', label: 'Tất cả mức độ' },
  { value: 'High', label: 'Mức độ Cao' },
  { value: 'Medium', label: 'Mức độ Trung bình' },
  { value: 'Low', label: 'Mức độ Thấp' },
];

const getBorderColor = (impact) => {
  switch (impact?.toLowerCase()) {
    case 'bullish': return 'border-l-4 border-l-emerald-500';
    case 'bearish': return 'border-l-4 border-l-rose-500';
    default: return 'border-l-4 border-l-slate-400';
  }
};

const getSeverityBadge = (severity) => {
  const label = severity === 'High' ? 'Cao' : severity === 'Medium' ? 'Trung bình' : 'Thấp';
  const color = severity === 'High' ? 'bg-rose-500/10 text-rose-500 border border-rose-500/20' : severity === 'Medium' ? 'bg-amber-500/10 text-amber-500 border border-amber-500/20' : 'bg-slate-500/10 text-slate-500 border border-slate-500/20';
  return <span className={`text-xs font-bold px-2 py-0.5 rounded-full ${color}`}>{label}</span>;
};

const getImpactBadge = (impact) => {
  const label = impact === 'Bullish' ? 'Bullish' : impact === 'Bearish' ? 'Bearish' : 'Neutral';
  const color = impact === 'Bullish' ? 'bg-emerald-500/10 text-emerald-500 border border-emerald-500/20' : impact === 'Bearish' ? 'bg-rose-500/10 text-rose-500 border border-rose-500/20' : 'bg-slate-500/10 text-slate-500 border border-slate-500/20';
  return <span className={`text-xs font-bold px-2 py-0.5 rounded-full ${color}`}>{label}</span>;
};

const escapeHtml = (value) =>
  String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');

const renderInlineParts = (value) => {
  const escaped = escapeHtml(value);
  const parts = escaped.split(/\*\*(.+?)\*\*/g);
  return parts.map((part, index) =>
    index % 2 === 1 ? <strong key={index} className="text-slate-900">{part}</strong> : part,
  );
};

const renderMarkdownLike = (text) => {
  const raw = String(text || '').trim();
  if (!raw) return null;

  const blocks = raw.split(/\n{2,}/);
  const nodes = [];
  let listItems = [];

  const flushList = () => {
    if (listItems.length) {
      nodes.push(
        <ol key={nodes.length} className="list-decimal list-inside space-y-2 text-slate-700">
          {listItems.map((item, idx) => (
            <li key={idx} className="leading-relaxed">
              {renderInlineParts(item)}
            </li>
          ))}
        </ol>,
      );
      listItems = [];
    }
  };

  blocks.forEach((block) => {
    const trimmed = block.trim();
    if (!trimmed) return;

    const headerMatch = trimmed.match(/^###\s+(.+)$/);
    if (headerMatch) {
      flushList();
      nodes.push(
        <h5 key={nodes.length} className="text-xs font-black text-slate-900 uppercase tracking-wider mt-5 mb-1">
          {renderInlineParts(headerMatch[1])}
        </h5>,
      );
      return;
    }

    const numberedMatch = trimmed.match(/^(\d+)\.\s+(.+)$/s);
    if (numberedMatch) {
      listItems.push(numberedMatch[2].trim());
      return;
    }

    flushList();
    nodes.push(
      <p key={nodes.length} className="leading-relaxed text-slate-700">
        {renderInlineParts(trimmed)}
      </p>,
    );
  });

  flushList();
  return nodes;
};

export default function ChatTab({ language = 'vi' }) {
  const [messages, setMessages] = useState([]);
  const [inputText, setInputText] = useState('');
  const [loading, setLoading] = useState(false);
  const [contextLoading, setContextLoading] = useState(true);
  const [contextData, setContextData] = useState({ insights: {}, suggestedQuestions: [], events: [] });
  const [selectedCommodity, setSelectedCommodity] = useState('overview');
  const [insightCollapsed, setInsightCollapsed] = useState(false);
  const messagesEndRef = useRef(null);

  const STATIC_SUGGESTIONS_VI = [
    'Giá PP hôm nay như thế nào?',
    'Dự báo thị trường PE tuần tới?',
    'Nên bán hay giữ hàng PVC?',
    'Tình hình cước biển hiện tại?',
    'Nhập hàng PP tháng này có lợi không?',
    'Thị trường hot nhất là gì?',
  ];

  const STATIC_SUGGESTIONS_EN = [
    'What is PP price today?',
    'PE market forecast for next week?',
    'Should I sell or hold PVC inventory?',
    'Current freight rates situation?',
    'Is importing PP this month favorable?',
    'What is the hottest market?',
  ];

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  useEffect(() => {
    let cancelled = false;
    const fetchContext = async () => {
      setContextLoading(true);
      try {
        const [insightsRes, eventsRes] = await Promise.all([
          chatService.getInsights(selectedCommodity),
          chatService.getEvents(selectedCommodity),
        ]);
        if (!cancelled) {
          setContextData({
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
  }, [selectedCommodity]);

  useEffect(() => {
    // Load messages from localStorage on mount
    const saved = localStorage.getItem('stavian_chat_messages');
    if (saved) {
      try {
        const parsed = JSON.parse(saved);
        if (Array.isArray(parsed) && parsed.length > 0) {
          setMessages(parsed);
          return;
        }
      } catch (e) { /* ignore */ }
    }
    // Default welcome message
    const welcome = language === 'vi'
      ? `Xin chào! Tôi là **Trợ lý Stavian AI** - đã sẵn sàng hỗ trợ bạn về thị trường nhựa nguyên liệu.\n\nTôi có thể giúp bạn:\n1. Phân tích xu hướng giá PP, PE, PVC\n2. Dự báo thị trường 30 ngày tới\n3. Khuyến nghị xuất nhập khẩu tối ưu\n4. Giải đáp thắc mắc về logistics, thuế`
      : `Hello! I'm your **Stavian AI Copilot** - ready to assist with commodity market insights.\n\nI can help you with:\n1. Analyze PP, PE, PVC price trends\n2. Forecast market outlook for next 30 days\n3. Recommend optimal import/export strategies\n4. Answer questions about logistics and tariffs`;
    setMessages([{
      id: Date.now(),
      role: 'assistant',
      content: welcome,
      time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      source: 'System'
    }]);
  }, [selectedCommodity]);

  useEffect(() => {
    // Save to localStorage
    if (messages.length > 0) {
      localStorage.setItem('stavian_chat_messages', JSON.stringify(messages));
    }
  }, [messages]);

  const handleSend = async (text) => {
    const message = (text || inputText).trim();
    if (!message || loading) return;
    setInputText('');
    const newMessages = [...messages, { role: 'user', content: message, id: Date.now() }];
    setMessages(newMessages);
    setLoading(true);
    try {
      const history = newMessages.slice(0, -1).map((m) => ({ role: m.role, content: m.content }));
      const res = await chatService.sendQuery(message, history, selectedCommodity);
      setMessages((prev) => [...prev, { role: 'assistant', content: res.reply, id: Date.now() + 1, source: res.source, suggestedQuestions: res.suggestedQuestions, insights: res.insights, context: res.context }]);
      if (res.suggestedQuestions?.length) {
        setContextData((prev) => ({ ...prev, suggestedQuestions: res.suggestedQuestions }));
      }
      if (res.insights) {
        setContextData((prev) => ({ ...prev, insights: res.insights }));
      }
    } catch (err) {
      console.error(err);
      setMessages((prev) => [...prev, { role: 'assistant', content: language === 'vi' ? 'Đã xảy ra lỗi kết nối với AI.' : 'AI connection failed.', id: Date.now() + 1 }]);
    } finally {
      setLoading(false);
    }
  };

  const lastBot = useMemo(() => [...messages].reverse().find((m) => m.role === 'assistant'), [messages]);
  const dynamicSuggestions = lastBot?.suggestedQuestions || contextData.suggestedQuestions;
  const staticSuggestions = language === 'vi' ? STATIC_SUGGESTIONS_VI : STATIC_SUGGESTIONS_EN;
  const displaySuggestions = dynamicSuggestions.length > 0 ? dynamicSuggestions : staticSuggestions;

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <div className="xl:col-span-2 space-y-6">
          <div className="glass-effect rounded-2xl p-6 border border-slate-200 dark:border-slate-800/80">
            <div className="flex flex-col xl:flex-row xl:items-center justify-between gap-4">
              <div className="flex items-center gap-3">
                <div className="p-2 bg-indigo-500/10 rounded-xl text-indigo-500"><Bot className="h-5 w-5" /></div>
                <div>
                  <h3 className="text-sm font-extrabold text-slate-800 dark:text-slate-100">{language === 'vi' ? 'Trợ Lý Tình Báo Thị Trường' : 'Market Intelligence Assistant'}</h3>
                  <p className="text-xs text-slate-500">{language === 'vi' ? 'Trả lời theo ngữ cảnh SAP, forecast và tin tức thị trường.' : 'Answers grounded in SAP, forecast, and market news context.'}</p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <select value={selectedCommodity} onChange={(e) => setSelectedCommodity(e.target.value)} className="px-3 py-1.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs font-semibold focus:outline-none focus:border-indigo-500">
                  {commodityOptions.map((opt) => (
                    <option key={opt.value} value={opt.value}>{opt.label}</option>
                  ))}
                </select>
                <button onClick={() => setMessages([])} className="p-2 rounded-xl bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:text-rose-500 transition-colors"><Trash2 className="h-4 w-4" /></button>
              </div>
            </div>
          </div>

          <div className="glass-effect rounded-2xl border border-slate-200 dark:border-slate-800/80">
            <div className="p-4 space-y-3 min-h-[320px]">
              {messages.length === 0 && !loading ? (
                <div className="py-10 text-center text-slate-500">
                  <Bot className="h-10 w-10 text-indigo-500 mx-auto mb-3" />
                  <p className="text-sm font-semibold">{language === 'vi' ? 'Hỏi trợ lý AI theo ngữ cảnh thị trường hiện tại.' : 'Ask the AI assistant with live market context.'}</p>
                  {contextLoading ? (
                    <p className="text-xs mt-1 text-slate-400">{language === 'vi' ? 'Đang nạp ngữ cảnh thị trường...' : 'Loading market context...'}</p>
                  ) : (
                    <div className="mt-4 flex flex-wrap justify-center gap-2">
                      {(displaySuggestions || []).map((q, idx) => (
                        <button key={`${q}-${idx}`} onClick={() => handleSend(q)} className="px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:border-indigo-500 hover:bg-indigo-50 dark:hover:bg-indigo-900/30 transition-colors">{q}</button>
                      ))}
                    </div>
                  )}
                </div>
              ) : (
                messages.map((msg) => (
                  <div key={msg.id} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                    <div className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm shadow-sm transition-all ${msg.role === 'user' ? 'bg-indigo-600 text-white rounded-br-none' : 'bg-white dark:bg-gray-800 text-gray-800 dark:text-gray-200 border border-gray-100 dark:border-gray-800 rounded-bl-none'}`}>
                      <div className="leading-relaxed text-sm">
                        {msg.role === 'assistant' ? renderMarkdownLike(msg.content) : msg.content}
                      </div>
                      {msg.role === 'assistant' && msg.evidence && (
                        <EvidenceTrail
                          bundle={{
                            steps: Array.isArray(msg.evidence) ? msg.evidence : [msg.evidence],
                            summary_vi: 'Bằng chứng từ AI Agent',
                            summary_en: 'Evidence from AI Agent',
                          }}
                          language={language}
                        />
                      )}
                      <div className={`mt-1.5 flex items-center justify-between text-[9px] gap-2 ${msg.role === 'user' ? 'text-indigo-200/80' : 'text-gray-400'}`}>
                        <span className="flex items-center gap-0.5"><Clock className="h-2.5 w-2.5" />{new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                        {msg.role === 'assistant' && msg.source && <span className="font-semibold bg-gray-100 dark:bg-gray-900/60 px-1 py-0.5 rounded text-[8px]">{language === 'vi' ? 'Nguồn' : 'Source'}: {msg.source}</span>}
                      </div>
                    </div>
                  </div>
                ))
              )}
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
            <div className="p-3 border-t border-gray-200 dark:border-gray-800 flex gap-2">
              <input
                type="text"
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                placeholder={language === 'vi' ? 'Hỏi về giá, dự báo, logistics, SAP...' : 'Ask about prices, forecasts, logistics, SAP...'}
                onKeyDown={(e) => { if (e.key === 'Enter') handleSend(); }}
                disabled={loading}
                className="flex-1 bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-700/50 rounded-xl px-4 py-2.5 text-sm text-gray-900 dark:text-white placeholder-gray-400 focus:outline-none focus:border-indigo-500 disabled:opacity-50"
              />
              <button onClick={() => handleSend()} disabled={!inputText.trim() || loading} className="p-2.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl disabled:opacity-40 disabled:hover:bg-indigo-600 transition-colors"><Send className="h-4.5 w-4.5" /></button>
            </div>
          </div>
        </div>

        <div className="space-y-6">
          <div className="glass-effect rounded-2xl p-5 border border-slate-200 dark:border-slate-800/80">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-xs font-extrabold text-slate-700 uppercase tracking-wider">{language === 'vi' ? 'Ngữ cảnh thị trường' : 'Market Context'}</h3>
              <button onClick={() => setInsightCollapsed((v) => !v)} className="text-[10px] font-bold text-indigo-600">{insightCollapsed ? (language === 'vi' ? 'Mở rộng' : 'Expand') : (language === 'vi' ? 'Thu gọn' : 'Collapse')}</button>
            </div>
            {!insightCollapsed && (
              <div className="space-y-2 text-xs text-slate-700">
                {contextLoading ? (
                  <div className="flex items-center gap-2 text-slate-400"><RefreshCw className="h-3.5 w-3.5 animate-spin" />{language === 'vi' ? 'Đang cập nhật...' : 'Refreshing...'}</div>
                ) : (
                  <>
                    <div className="flex items-center gap-2"><span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />{language === 'vi' ? 'Dữ liệu giá & macro' : 'Price & macro data'}: {contextData.insights?.has_fresh_price_data ? (language === 'vi' ? 'Có sẵn' : 'Available') : (language === 'vi' ? 'Chưa có' : 'Missing')}</div>
                    <div className="flex items-center gap-2"><span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />{language === 'vi' ? 'Dữ liệu SAP' : 'SAP data'}: {contextData.insights?.has_sap_data ? (language === 'vi' ? 'Có sẵn' : 'Available') : (language === 'vi' ? 'Chưa có' : 'Missing')}</div>
                    <div className="flex items-center gap-2">
                      <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                      {language === 'vi' ? 'Dự báo TimesFM' : 'TimesFM forecast'}:{' '}
                      {contextData.insights?.forecast ? (
                        <span className="font-bold text-indigo-600 dark:text-indigo-400">
                          {contextData.insights.forecast.direction.toUpperCase()}
                        </span>
                      ) : contextData.insights?.forecasts?.length > 0 ? (
                        <span className="font-semibold text-slate-700 dark:text-slate-200">
                          {contextData.insights.forecasts.map(f => `${f.commodity.toUpperCase()}: ${f.direction === 'up' ? (language === 'vi' ? 'Tăng' : 'UP') : f.direction === 'down' ? (language === 'vi' ? 'Giảm' : 'DOWN') : (language === 'vi' ? 'Ngang' : 'FLAT')}`).join(', ')}
                        </span>
                      ) : (
                        (language === 'vi' ? 'Chưa có' : 'Missing')
                      )}
                    </div>
                    <div className="flex items-center gap-2"><span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />{language === 'vi' ? 'Sự kiện thị trường' : 'Market events'}: {contextData.events?.length || 0}</div>
                    <div className="mt-2 flex flex-wrap gap-2">
                      {(contextData.insights?.price_metrics || {}).brent ? <span className="px-2 py-0.5 rounded-full bg-slate-100 border border-slate-200 text-[10px] font-bold">Brent {contextData.insights.price_metrics.brent}</span> : null}
                      {(contextData.insights?.price_metrics || {}).freight ? <span className="px-2 py-0.5 rounded-full bg-slate-100 border border-slate-200 text-[10px] font-bold">Freight {contextData.insights.price_metrics.freight}</span> : null}
                      {['pp','pe','pvc'].map((comm) => contextData.insights?.price_metrics?.[comm] ? <span key={comm} className="px-2 py-0.5 rounded-full bg-indigo-500/10 border border-indigo-500/20 text-[10px] font-bold text-indigo-700">{comm.toUpperCase()} {contextData.insights.price_metrics[comm]}</span> : null)}
                    </div>
                  </>
                )}
              </div>
            )}
          </div>

          <div className="glass-effect rounded-2xl border border-slate-200 dark:border-slate-800/80 p-5">
            <h3 className="text-xs font-extrabold text-slate-700 uppercase tracking-wider mb-3">{language === 'vi' ? 'Gợi ý câu hỏi' : 'Suggested Questions'}</h3>
            <div className="space-y-2">
              {(displaySuggestions || []).map((q, idx) => (
                <button key={`${q}-${idx}`} onClick={() => handleSend(q)} className="w-full text-left px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:border-indigo-500 hover:bg-indigo-50 dark:hover:bg-indigo-900/30 transition-colors">{q}</button>
              ))}
            </div>
          </div>

          <div className="glass-effect rounded-2xl border border-slate-200 dark:border-slate-800/80">
            <div className="p-4 border-b border-slate-200/60 flex items-center justify-between">
              <h3 className="text-xs font-extrabold text-slate-700 uppercase tracking-wider">{language === 'vi' ? 'Sự kiện thị trường' : 'Market Events'}</h3>
              <span className="text-[10px] font-bold text-slate-500">{contextData.events?.length || 0}</span>
            </div>
            <div className="p-4 space-y-3 max-h-[340px] overflow-y-auto">
              {(contextData.events || []).length === 0 ? (
                <p className="text-xs text-slate-500 text-center">{language === 'vi' ? 'Không có sự kiện phù hợp.' : 'No matching events.'}</p>
              ) : (
                (contextData.events || []).map((ev) => (
                  <div key={ev.id} className={`rounded-xl p-4 border border-slate-200 dark:border-slate-800 transition-all ${getBorderColor(ev.impact)}`}>
                    <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 mb-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-bold text-xs text-indigo-600 dark:text-indigo-400 bg-indigo-500/10 px-2.5 py-0.5 rounded-lg border border-indigo-500/20">{ev.commodity}</span>
                        <span className="text-slate-400 text-xs flex items-center gap-1"><MapPin className="h-3.5 w-3.5" />{ev.region}</span>
                        <span className="text-slate-400 text-xs flex items-center gap-1"><Calendar className="h-3.5 w-3.5" />{ev.date}</span>
                      </div>
                      <div className="flex items-center gap-2">{getSeverityBadge(ev.severity)}{getImpactBadge(ev.impact)}</div>
                    </div>
                    <div className="flex items-start gap-3">
                      <div className="p-2 bg-slate-100 dark:bg-slate-800 rounded-xl text-slate-500 dark:text-slate-400 shrink-0"><FileText className="h-4.5 w-4.5" /></div>
                      <div>
                        <h4 className="text-sm font-bold text-slate-900 dark:text-white my-0">{ev.eventType}</h4>
                        <p className="text-xs md:text-sm text-slate-600 dark:text-slate-400 mt-1 leading-relaxed">{ev.summary}</p>
                      </div>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
