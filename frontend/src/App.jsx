/**
 * App.jsx — Single Page Application root with hash-based routing.
 *
 * Routes:
 *  - #/dashboard
 *  - #/intelligence
 *  - #/intelligence/:tab
 *  - #/data-entry
 *
 * Default route: #/dashboard
 */
import React, { useState, useEffect, lazy, Suspense } from 'react';
import {
  TrendingUp, FileText, Layers,
  Activity, Bot, Database, Loader2
} from 'lucide-react';
import ChatbotDrawer from './components/ChatbotDrawer';
import AlertPanel from './components/AlertPanel';
import { PageLoadingSkeleton } from './components/LoadingSkeleton';

// ── Code-split pages ──────────────────────────────────────────────────────────
const Dashboard      = lazy(() => import('./pages/Dashboard'));
const Intelligence   = lazy(() => import('./pages/Intelligence'));
const DataEntry      = lazy(() => import('./pages/DataEntry'));

// ── Tab registry ─────────────────────────────────────────────────────────────
import { INTEL_TABS } from './pages/intelligence/tabs';

const VALID_PAGES = ['dashboard', 'intelligence', 'data-entry'];

function parseHash() {
  if (typeof window === 'undefined') return { page: 'dashboard', intelTab: 'ddp' };
  const raw = (window.location.hash || '#/dashboard').replace(/^#/, '');
  if (!raw || raw === '/') return { page: 'dashboard', intelTab: 'ddp' };

  // Support both `/intelligence/arbitrage` and legacy `intelligence/arbitrage`
  const normalized = raw.startsWith('/') ? raw.slice(1) : raw;
  const segments = normalized.split('/').filter(Boolean);
  const page = VALID_PAGES.includes(segments[0]) ? segments[0] : 'dashboard';

  let intelTab = 'ddp';
  if (page === 'intelligence' && segments[1]) {
    intelTab = INTEL_TABS[segments[1]] ? segments[1] : 'ddp';
  }

  return { page, intelTab };
}

function buildHash(page, intelTab) {
  if (page === 'intelligence') return `#/intelligence/${intelTab}`;
  return `#/${page}`;
}

function PageFallback() {
  return (
    <div className="animate-fade-in">
      <PageLoadingSkeleton />
    </div>
  );
}

// ──────────────────────────────────────────────
// Navigation config
// ──────────────────────────────────────────────
const NAV_ITEMS = [
  { key: 'dashboard',    icon: Activity,  labelVi: 'Dự báo giá',       labelEn: 'Price Forecast' },
  { key: 'intelligence', icon: FileText,  labelVi: 'Dự báo thị trường', labelEn: 'Market Forecast' },
  { key: 'data-entry',   icon: Database,  labelVi: 'Nhập liệu',         labelEn: 'Data Entry' },
];

function App() {
  const initial = parseHash();
  const [route, setRoute] = useState(() => ({
    page: initial.page,
    intelTab: initial.intelTab,
  }));

  useEffect(() => {
    const onHash = () => {
      const next = parseHash();
      setRoute(next);
    };
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);

  const navigate = (page, intelTab) => {
    const next = { page, intelTab: intelTab || route.intelTab };
    setRoute(next);
    window.location.hash = buildHash(next.page, next.intelTab);
  };

  const toggleLanguage = () => {
    const next = language === 'vi' ? 'en' : 'vi';
    setLanguage(next);
  };

  const [language, setLanguage] = useState(() => {
    return localStorage.getItem('language') || 'vi';
  });

  useEffect(() => {
    localStorage.setItem('language', language);
  }, [language]);

  // Light theme only
  useEffect(() => {
    document.documentElement.classList.remove('dark');
  }, []);

  const subtitle = language === 'vi' ? 'Dự Báo Thị Trường AI' : 'AI Market Forecast';
  const currentPage = route.page;
  const intelTab = route.intelTab;

  return (
    <div className="min-h-screen bg-bg-light text-slate-800 transition-colors duration-300 relative overflow-x-hidden">
      {/* Ambient background glows */}
      <div className="absolute top-[-10%] left-[-10%] w-[50%] h-[50%] rounded-full bg-blue-500/5 blur-[120px] pointer-events-none" />
      <div className="absolute bottom-[-10%] right-[-10%] w-[50%] h-[50%] rounded-full bg-indigo-500/5 blur-[120px] pointer-events-none" />

      <div className="max-w-[1600px] mx-auto px-4 md:px-8 py-4">

        {/* ── Navigation Header ─────────────────────────────────── */}
        <header className="glass-effect rounded-2xl p-3 md:p-4 mb-6 flex items-center justify-between border border-gray-200 shadow-md sticky top-3 z-30 backdrop-blur-md">
          {/* Logo */}
          <div className="flex items-center gap-2 md:gap-3">
            <div className="h-8 w-8 md:h-10 md:w-10 bg-indigo-600 rounded-xl flex items-center justify-center text-white shadow-lg shadow-indigo-600/30">
              <Layers className="h-4 w-4 md:h-5 md:w-5" />
            </div>
            <div className="hidden sm:block">
              <span className="font-bold text-lg font-display tracking-tight text-gray-900 flex items-center gap-1.5 leading-none">
                Stavian
                <span className="text-[10px] font-bold bg-indigo-500/10 text-indigo-600 border border-indigo-500/20 px-1.5 py-0.5 rounded">
                  Predictor
                </span>
              </span>
              <span className="text-[10px] text-gray-400 font-medium tracking-wide block mt-1 uppercase">
                {subtitle}
              </span>
            </div>
            <span className="sm:hidden font-bold text-base font-display text-gray-900">Stavian</span>
          </div>

          {/* Nav + Actions */}
          <div className="flex items-center gap-2 md:gap-4">
            <nav className="flex items-center bg-gray-100 p-1 rounded-xl border border-gray-200/50" aria-label="Main navigation">
              {NAV_ITEMS.map(({ key, icon: Icon, labelVi, labelEn }) => (
                <button
                  key={key}
                  id={`nav-${key}`}
                  onClick={() => navigate(key, key === 'intelligence' ? intelTab : undefined)}
                  aria-current={currentPage === key ? 'page' : undefined}
                  className={`px-2 md:px-4 py-2 rounded-lg font-medium text-xs flex items-center gap-1 md:gap-2 transition-all click-scale ${
                    currentPage === key
                      ? 'bg-white text-indigo-600 shadow-sm'
                      : 'text-gray-500 hover:text-gray-900'
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">{language === 'vi' ? labelVi : labelEn}</span>
                </button>
              ))}
            </nav>

            <AlertPanel language={language} />

            <button
              onClick={toggleLanguage}
              id="lang-toggle"
              className="px-2 md:px-3 py-2 bg-gray-100 hover:bg-gray-200 text-gray-700 rounded-xl transition-all border border-gray-200 click-scale font-semibold text-xs flex items-center gap-1.5"
              aria-label="Toggle Language"
            >
              <span>{language === 'vi' ? '🇻🇳' : '🇬🇧'}</span>
              <span className="hidden sm:inline">{language === 'vi' ? 'VI' : 'EN'}</span>
            </button>
          </div>
        </header>

        {/* ── Page Content — lazy-loaded ─────────────────────────── */}
        <main className="pb-16">
          <Suspense fallback={<PageFallback />}>
            {currentPage === 'dashboard' && (
              <Dashboard language={language} theme="light" />
            )}
            {currentPage === 'intelligence' && (
              <Intelligence
                language={language}
                activeTab={intelTab}
                onTabChange={(next) => navigate('intelligence', next)}
              />
            )}
            {currentPage === 'data-entry' && (
              <DataEntry language={language} />
            )}
          </Suspense>
        </main>
      </div>

      {/* Floating AI Chat Drawer */}
      <ChatbotDrawer language={language} />
    </div>
  );
}

export default App;
