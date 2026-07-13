import React, { useState, useRef, useEffect } from 'react';
import {
  Bot,
  X,
  Send,
  Trash2,
  Sparkles,
  CornerDownLeft,
  RefreshCw,
  Clock
} from 'lucide-react';
import { chatService } from '../services/api';
import SuggestedQuestions from './SuggestedQuestions';

export default function ChatbotDrawer({ language = 'vi' }) {
  const [isOpen, setIsOpen] = useState(false);
  
  const t = {
    vi: {
      bot_title: "Trợ Lý Stavian AI",
      bot_subtitle: "Trực tuyến & sẵn sàng hỗ trợ",
      clear_title: "Xóa Lịch Sử Trò Chuyện",
      welcome_text: "Xin chào! Tôi là Trợ lý Tình báo Thị trường Stavian AI. Tôi có thể trả lời các câu hỏi về xu hướng giá hàng hóa, dự báo kịch bản và các báo cáo thị trường vừa được tải lên. Tôi có thể giúp gì cho bạn hôm nay?",
      placeholder: "Hỏi về xu hướng giá, thông tin báo cáo...",
      thinking: "Đang suy nghĩ...",
      source_label: "Nguồn",
      clear_confirm: "Bạn có chắc chắn muốn xóa lịch sử trò chuyện?",
      cleared_text: "Lịch sử trò chuyện đã được xóa. Tôi có thể giúp gì cho bạn hôm nay?",
      error_connect: "Tôi đang gặp sự cố kết nối với dịch vụ chat. Vui lòng đảm bảo backend đang chạy.",
    },
    en: {
      bot_title: "Stavian AI Copilot",
      bot_subtitle: "Online & ready to assist",
      clear_title: "Clear Chat History",
      welcome_text: "Hello! I am your Stavian Market Intelligence Assistant. I can answer questions about commodity price trends, scenario forecasts, and recently uploaded market reports. How can I help you today?",
      placeholder: "Ask about price trends, report insights...",
      thinking: "Thinking...",
      source_label: "Source",
      clear_confirm: "Are you sure you want to clear the chat history?",
      cleared_text: "Chat history cleared. How can I help you today?",
      error_connect: "I'm having trouble connecting to the chat service. Please make sure the backend is running.",
    }
  };

  const [messages, setMessages] = useState([
    {
      id: 1,
      sender: 'bot',
      text: "welcome_text", // Use key instead of hardcoded string
      time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      source: 'System'
    }
  ]);
  const [inputText, setInputText] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  
  const messagesEndRef = useRef(null);

  // Auto-scroll to bottom of chat
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isOpen]);

  const handleSendMessage = async (e) => {
    e.preventDefault();
    if (!inputText.trim() || isLoading) return;

    const userText = inputText.trim();
    setInputText('');
    
    // Add user message
    const userMsg = {
      id: Date.now(),
      sender: 'user',
      text: userText,
      time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    };
    setMessages(prev => [...prev, userMsg]);
    setIsLoading(true);

    try {
      // Format history for API (last 6 messages to keep context window clean)
      const chatHistory = messages
        .slice(-6)
        .map(msg => ({
          role: msg.sender === 'user' ? 'user' : 'assistant',
          content: msg.id === 1 ? t[language].welcome_text : (msg.text === "cleared_text" ? t[language].cleared_text : msg.text)
        }));

      // Call API
      const res = await chatService.sendQuery(userText, chatHistory);
      
      const botMsg = {
        id: Date.now() + 1,
        sender: 'bot',
        text: res.reply,
        time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        source: res.source,
        sources: res.sources || []
      };
      
      setMessages(prev => [...prev, botMsg]);
    } catch (err) {
      const errorMsg = {
        id: Date.now() + 1,
        sender: 'bot',
        text: "error_connect",
        time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        source: 'Error'
      };
      setMessages(prev => [...prev, errorMsg]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleClearChat = () => {
    if (window.confirm(t[language].clear_confirm)) {
      setMessages([
        {
          id: Date.now(),
          sender: 'bot',
          text: "cleared_text",
          time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          source: 'System'
        }
      ]);
    }
  };

  // Render message text with simple markdown parsing for bold ** and bullets
  const renderMarkdownToHtml = (text) => {
    // Resolve key translation if applicable
    const resolvedText = t[language][text] || text;
    if (!resolvedText) return '';

    const escapeHtml = (unsafe) => {
      return unsafe
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
    };

    const formatInline = (str) => {
      // Bold **text** or __text__
      str = str.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
      str = str.replace(/__(.*?)__/g, '<strong>$1</strong>');
      // Italic *text* or _text_
      str = str.replace(/\*(.*?)\*/g, '<em>$1</em>');
      str = str.replace(/_(.*?)_/g, '<em>$1</em>');
      // Inline code `code`
      str = str.replace(/`(.*?)`/g, '<code class="bg-indigo-50 dark:bg-gray-800 px-1 py-0.5 rounded text-indigo-600 dark:text-indigo-400 font-mono text-[11px]">$1</code>');
      return str;
    };

    const blocks = resolvedText.split(/\n\n+/);
    const formattedBlocks = blocks.map((block) => {
      const trimmed = block.trim();
      if (!trimmed) return '';

      // 1. Headers
      if (trimmed.startsWith('### ')) {
        return `<h5 class="text-xs font-bold text-gray-900 dark:text-gray-100 mt-3 mb-1.5">${formatInline(escapeHtml(trimmed.substring(4)))}</h5>`;
      }
      if (trimmed.startsWith('## ')) {
        return `<h4 class="text-sm font-bold text-gray-900 dark:text-gray-100 mt-4 mb-2">${formatInline(escapeHtml(trimmed.substring(3)))}</h4>`;
      }
      if (trimmed.startsWith('# ')) {
        return `<h3 class="text-base font-bold text-gray-900 dark:text-gray-100 mt-5 mb-2.5">${formatInline(escapeHtml(trimmed.substring(2)))}</h3>`;
      }

      // 2. Lists
      const lines = trimmed.split('\n');
      const isList = lines.every(line => {
        const lt = line.trim();
        return lt.startsWith('- ') || lt.startsWith('• ') || lt.startsWith('* ') || /^\d+\.\s+/.test(lt);
      });

      if (isList) {
        const listItems = lines.map(line => {
          const lt = line.trim();
          if (lt.startsWith('- ') || lt.startsWith('• ') || lt.startsWith('* ')) {
            const content = lt.replace(/^[-*•]\s+/, '');
            return `<li class="ml-4 list-disc text-xs text-gray-700 dark:text-gray-300 leading-relaxed py-0.5">${formatInline(escapeHtml(content))}</li>`;
          } else {
            const match = lt.match(/^(\d+)\.\s+(.*)/);
            const num = match ? match[1] : '1';
            const content = match ? match[2] : lt;
            return `<li class="ml-4 list-decimal text-xs text-gray-700 dark:text-gray-300 leading-relaxed py-0.5">${formatInline(escapeHtml(content))}</li>`;
          }
        });
        return `<ul class="space-y-0.5 my-1.5">${listItems.join('')}</ul>`;
      }

      // 3. Paragraphs
      const formattedParagraph = lines.map(line => formatInline(escapeHtml(line))).join('<br />');
      return `<p class="text-xs text-gray-700 dark:text-gray-300 leading-relaxed">${formattedParagraph}</p>`;
    });

    return formattedBlocks.filter(b => b).join('');
  };

  return (
    <>
      {/* Floating Chat Button */}
      <button
        onClick={() => setIsOpen(true)}
        className={`fixed bottom-6 right-6 z-40 p-4 bg-indigo-600 hover:bg-indigo-700 text-white rounded-full shadow-2xl transition-all click-scale hover-scale border border-indigo-500/20 glow-primary ${
          isOpen ? 'scale-0 pointer-events-none opacity-0' : 'scale-100 opacity-100'
        }`}
        aria-label="Open AI Assistant"
      >
        <Bot className="h-6 w-6" />
        <span className="absolute -top-1 -right-1 flex h-3 w-3">
          <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
          <span className="relative inline-flex rounded-full h-3 w-3 bg-emerald-500"></span>
        </span>
      </button>

      {/* Backdrop */}
      {isOpen && (
        <div 
          className="fixed inset-0 bg-black/30 dark:bg-black/50 backdrop-blur-sm z-40 transition-opacity duration-300"
          onClick={() => setIsOpen(false)}
        />
      )}

      {/* Chat Drawer Side Panel */}
      <div
        className={`fixed top-0 right-0 h-[100dvh] sm:h-full w-full sm:w-[480px] bg-white dark:bg-gray-900 border-l border-gray-200 dark:border-gray-800 shadow-2xl z-50 flex flex-col transition-all duration-300 ease-in-out transform ${
          isOpen ? 'translate-x-0' : 'translate-x-full'
        }`}
      >
        {/* Header */}
        <div className="p-4 border-b border-gray-200 dark:border-gray-800 flex items-center justify-between bg-gray-50/50 dark:bg-gray-800/40">
          <div className="flex items-center gap-2.5">
            <div className="p-2 bg-indigo-500/10 rounded-xl text-indigo-500">
              <Bot className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-gray-900 dark:text-white flex items-center gap-1.5">
                {t[language].bot_title}
                <span className="text-[10px] font-semibold bg-emerald-500/10 text-emerald-500 border border-emerald-500/15 px-1.5 py-0.5 rounded-md flex items-center gap-0.5">
                  <Sparkles className="h-2.5 w-2.5" />
                  RAG
                </span>
              </h3>
              <p className="text-[10px] text-gray-400">{t[language].bot_subtitle}</p>
            </div>
          </div>

          <div className="flex items-center gap-1.5">
            <button 
              onClick={handleClearChat}
              title={t[language].clear_title}
              className="p-2 hover:bg-gray-100 dark:hover:bg-gray-800 rounded-lg text-gray-400 hover:text-rose-500 transition-colors"
            >
              <Trash2 className="h-4.5 w-4.5" />
            </button>
            <button 
              onClick={() => setIsOpen(false)}
              className="p-2 hover:bg-gray-100 dark:hover:bg-gray-800 rounded-lg text-gray-400 hover:text-gray-900 dark:hover:text-white transition-colors"
            >
              <X className="h-4.5 w-4.5" />
            </button>
          </div>
        </div>

        {/* Message List */}
        <div className="flex-1 overflow-y-auto p-4 space-y-4 bg-gray-50/20 dark:bg-gray-950/20">
          {messages.map((msg) => (
            <div 
              key={msg.id} 
              className={`flex ${msg.sender === 'user' ? 'justify-end' : 'justify-start'}`}
            >
              <div className="flex flex-col gap-1">
                <div
                  className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm shadow-sm transition-all ${
                    msg.sender === 'user'
                      ? 'bg-indigo-600 text-white rounded-br-none'
                      : 'bg-white dark:bg-gray-800 text-gray-800 dark:text-gray-200 border border-gray-100 dark:border-gray-800 rounded-bl-none'
                  }`}
                >
                  {/* Content */}
                  <div 
                    className="leading-relaxed text-sm"
                    dangerouslySetInnerHTML={msg.sender === 'bot' ? { __html: renderMarkdownToHtml(msg.text) } : undefined}
                  >
                    {msg.sender === 'user' ? msg.text : undefined}
                  </div>

                  {/* Footer info */}
                  <div className={`mt-1.5 flex items-center justify-between text-[9px] gap-2 ${
                    msg.sender === 'user' ? 'text-indigo-200/80' : 'text-gray-400'
                  }`}>
                    <span className="flex items-center gap-0.5">
                      <Clock className="h-2.5 w-2.5" />
                      {msg.time}
                    </span>
                    {msg.sender === 'bot' && msg.source && (
                      <span className="font-semibold bg-gray-100 dark:bg-gray-900/60 px-1 py-0.5 rounded text-[8px]">
                        {t[language].source_label}: {msg.source}
                      </span>
                    )}
                  </div>
                </div>
                {msg.sender === 'bot' && msg.sources && msg.sources.length > 0 && (
                  <div className="flex flex-col gap-1 px-1">
                    {msg.sources.map((src, si) => (
                      <span key={si} className="text-[9px] text-gray-400 dark:text-gray-500 bg-gray-100 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 px-2 py-0.5 rounded-full">
                        📎 {src}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))}
          {isLoading && (
            <div className="flex justify-start">
              <div className="max-w-[85%] bg-white dark:bg-gray-800 border border-gray-100 dark:border-gray-800 rounded-2xl rounded-bl-none px-4 py-3 text-sm text-gray-500 flex items-center gap-2">
                <RefreshCw className="h-3.5 w-3.5 animate-spin text-indigo-500" />
                {t[language].thinking}
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Input Form */}
        <div className="p-3 border-t border-gray-200 dark:border-gray-800 flex flex-col gap-2 bg-gray-50/50 dark:bg-gray-800/40">
          {messages.length === 1 && messages[0].text === "welcome_text" && (
            <SuggestedQuestions
              language={language}
              onSelect={(q) => { setInputText(q); }}
            />
          )}
          <form
            onSubmit={handleSendMessage}
            className="flex gap-2 items-center"
          >
            <input
              type="text"
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              placeholder={t[language].placeholder}
              disabled={isLoading}
              className="flex-1 bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-700/50 rounded-xl px-4 py-2.5 text-sm text-gray-900 dark:text-white placeholder-gray-400 focus:outline-none focus:border-indigo-500 disabled:opacity-50"
            />
            <button
              type="submit"
              disabled={!inputText.trim() || isLoading}
              className="p-2.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl disabled:opacity-40 disabled:hover:bg-indigo-600 transition-colors click-scale flex items-center justify-center shrink-0"
            >
              <Send className="h-4.5 w-4.5" />
            </button>
          </form>
        </div>
      </div>
    </>
  );
}
