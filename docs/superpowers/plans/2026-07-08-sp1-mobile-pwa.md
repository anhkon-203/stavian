# SP1: Mobile-first & PWA — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thêm PWA manifest + service worker và fix responsive layout cho mobile.

**Architecture:** Dùng `vite-plugin-pwa` để sinh service worker tự động. Fix CSS Tailwind classes trong các component hiện tại để layout đúng trên màn nhỏ. Không thay đổi app logic.

**Tech Stack:** Vite 8, vite-plugin-pwa, Tailwind CSS 4, React 19

---

### Task 1: Cài vite-plugin-pwa và tạo icons

**Files:**
- Modify: `frontend/package.json`
- Modify: `frontend/vite.config.js`
- Create: `frontend/public/pwa-192.png` (placeholder — dùng script tạo)
- Create: `frontend/public/pwa-512.png`

- [ ] **Step 1: Cài package**

```bash
cd D:/workspace/stavian/frontend && npm install vite-plugin-pwa --save-dev
```

Expected: thêm `"vite-plugin-pwa": "^x.x.x"` vào devDependencies.

- [ ] **Step 2: Tạo placeholder icons**

```bash
cd D:/workspace/stavian/frontend
# Tạo 2 file PNG đơn giản 192x192 và 512x512 (solid indigo square)
node -e "
const {createCanvas} = require('canvas');
// nếu không có canvas, dùng python fallback bên dưới
"
```

Nếu không có canvas module, dùng Python:
```bash
python3 -c "
from PIL import Image, ImageDraw
for size in [192, 512]:
    img = Image.new('RGB', (size, size), '#4f46e5')
    d = ImageDraw.Draw(img)
    d.text((size//2-20, size//2-10), 'S', fill='white')
    img.save(f'D:/workspace/stavian/frontend/public/pwa-{size}.png')
print('Icons created')
"
```

Hoặc chỉ copy bất kỳ PNG 192px và 512px vào thư mục public với tên đúng.

- [ ] **Step 3: Cập nhật vite.config.js**

Đọc file hiện tại rồi thêm VitePWA:

```js
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { VitePWA } from 'vite-plugin-pwa'

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['favicon.ico', 'pwa-192.png', 'pwa-512.png'],
      manifest: {
        name: 'Stavian AI Dự Báo Giá Nhựa',
        short_name: 'Stavian',
        description: 'Hệ thống AI dự báo giá nhựa và trợ lý thị trường',
        theme_color: '#4f46e5',
        background_color: '#ffffff',
        display: 'standalone',
        scope: '/',
        start_url: '/',
        icons: [
          { src: 'pwa-192.png', sizes: '192x192', type: 'image/png' },
          { src: 'pwa-512.png', sizes: '512x512', type: 'image/png', purpose: 'any maskable' },
        ],
      },
      workbox: {
        globPatterns: ['**/*.{js,css,html,ico,png,svg}'],
        runtimeCaching: [
          {
            urlPattern: /^http:\/\/localhost:8000\/api\/.*/i,
            handler: 'NetworkFirst',
            options: {
              cacheName: 'api-cache',
              expiration: { maxEntries: 50, maxAgeSeconds: 300 },
            },
          },
        ],
      },
    }),
  ],
})
```

- [ ] **Step 4: Build để kiểm tra PWA hoạt động**

```bash
cd D:/workspace/stavian/frontend && npm run build
```

Expected: build thành công, thấy file `dist/sw.js` và `dist/manifest.webmanifest`.

- [ ] **Step 5: Commit**

```bash
cd D:/workspace/stavian/frontend && git add -A && git commit -m "$(cat <<'EOF'
feat(pwa): add vite-plugin-pwa with manifest and service worker

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
EOF
)"
```

---

### Task 2: Responsive Header (App.jsx)

**Files:**
- Modify: `frontend/src/App.jsx`

- [ ] **Step 1: Fix header nav cho mobile**

Trong `App.jsx`, thay thế phần `<header>`:

```jsx
<header className="glass-effect rounded-2xl p-3 md:p-4 mb-6 flex items-center justify-between border border-gray-200 shadow-md">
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
        {t[language].subtitle}
      </span>
    </div>
    {/* Logo text mobile-only */}
    <span className="sm:hidden font-bold text-base font-display text-gray-900">Stavian</span>
  </div>

  {/* Navigation Links & Actions */}
  <div className="flex items-center gap-2 md:gap-4">
    <nav className="flex items-center bg-gray-100 p-1 rounded-xl border border-gray-200/50">
      <button
        onClick={() => setCurrentPage('dashboard')}
        className={`px-2 md:px-4 py-2 rounded-lg font-medium text-xs flex items-center gap-1 md:gap-2 transition-all click-scale ${
          currentPage === 'dashboard'
            ? 'bg-white text-indigo-600 shadow-sm'
            : 'text-gray-500 hover:text-gray-900'
        }`}
      >
        <Activity className="h-3.5 w-3.5" />
        <span className="hidden sm:inline">{t[language].dashboard}</span>
      </button>
      
      <button
        onClick={() => setCurrentPage('intelligence')}
        className={`px-2 md:px-4 py-2 rounded-lg font-medium text-xs flex items-center gap-1 md:gap-2 transition-all click-scale ${
          currentPage === 'intelligence'
            ? 'bg-white text-indigo-600 shadow-sm'
            : 'text-gray-500 hover:text-gray-900'
        }`}
      >
        <FileText className="h-3.5 w-3.5" />
        <span className="hidden sm:inline">{t[language].intelligence}</span>
      </button>
    </nav>

    <button
      onClick={toggleLanguage}
      className="px-2 md:px-3 py-2 bg-gray-100 hover:bg-gray-200 text-gray-700 rounded-xl transition-all border border-gray-200 click-scale font-semibold text-xs flex items-center gap-1.5"
      aria-label="Toggle Language"
    >
      <span>{language === 'vi' ? '🇻🇳' : '🇬🇧'}</span>
      <span className="hidden sm:inline">{language === 'vi' ? 'VI' : 'EN'}</span>
    </button>
  </div>
</header>
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/App.jsx && git commit -m "$(cat <<'EOF'
feat(ui): responsive header - hide text labels on mobile, show icons only

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
EOF
)"
```

---

### Task 3: Responsive Dashboard KPI + Chart

**Files:**
- Modify: `frontend/src/pages/Dashboard.jsx`

- [ ] **Step 1: Fix KPI cards grid**

Trong `Dashboard.jsx`, tìm dòng:
```jsx
<div className="grid grid-cols-1 md:grid-cols-3 gap-6">
```
Đã đúng (1 cột mobile, 3 cột md). Không cần thay đổi.

Fix chart height trên mobile — tìm:
```jsx
<div className="h-[420px] w-full">
```
Thay thành:
```jsx
<div className="h-[280px] md:h-[420px] w-full">
```

- [ ] **Step 2: Fix Quick Chat trên mobile**

Tìm class `max-h-64` trong chat history area, thay thành:
```jsx
<div className="mb-4 max-h-48 md:max-h-64 overflow-y-auto space-y-3 pr-1">
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/pages/Dashboard.jsx && git commit -m "$(cat <<'EOF'
feat(ui): responsive dashboard - smaller chart and chat on mobile

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
EOF
)"
```

---

### Task 4: Responsive Intelligence page + ChatbotDrawer

**Files:**
- Modify: `frontend/src/pages/Intelligence.jsx`
- Modify: `frontend/src/components/ChatbotDrawer.jsx`

- [ ] **Step 1: Đọc ChatbotDrawer**

Đọc `frontend/src/components/ChatbotDrawer.jsx` để hiểu layout hiện tại.

- [ ] **Step 2: Fix ChatbotDrawer full-screen mobile**

Trong `ChatbotDrawer.jsx`, tìm class định nghĩa width của drawer (thường là `w-[380px]` hoặc tương tự). Thêm mobile full-screen:

```jsx
// Tìm wrapper div của drawer panel, thêm:
className="... w-full sm:w-[380px] ..."
// Và cho container chính thêm:
className="... h-[100dvh] sm:h-[600px] ..."
```

- [ ] **Step 3: Intelligence filter toolbar collapsible**

Trong `Intelligence.jsx`, bọc filter controls trong mobile collapsible:

```jsx
{/* Filter toolbar — thêm state để toggle trên mobile */}
const [showFilters, setShowFilters] = useState(false);

// Trong JSX, thêm toggle button trên mobile:
<div className="flex flex-col xl:flex-row xl:items-center justify-between gap-4 glass-effect p-4 rounded-xl border border-gray-200 dark:border-gray-700/50">
  <div className="flex items-center justify-between">
    <div className="relative w-full xl:w-96">
      {/* search box - giữ nguyên */}
    </div>
    {/* Mobile filter toggle */}
    <button
      onClick={() => setShowFilters(v => !v)}
      className="xl:hidden ml-2 p-2 rounded-lg bg-gray-100 text-gray-600 flex items-center gap-1 text-xs font-medium"
    >
      <Filter className="h-3.5 w-3.5" />
      Lọc
    </button>
  </div>

  {/* Filters — ẩn trên mobile trừ khi showFilters=true */}
  <div className={`flex flex-wrap items-center gap-3 ${showFilters ? 'flex' : 'hidden xl:flex'}`}>
    {/* giữ nguyên filter selects */}
  </div>
</div>
```

- [ ] **Step 4: Commit**

```bash
git add frontend/src/pages/Intelligence.jsx frontend/src/components/ChatbotDrawer.jsx && git commit -m "$(cat <<'EOF'
feat(ui): mobile responsive - full-screen chat drawer, collapsible filters

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
EOF
)"
```
