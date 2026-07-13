# SP2: Chat Sources + Suggested Questions — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Hiển thị nguồn dữ liệu bên dưới mỗi câu trả lời AI và thêm 4 câu hỏi gợi ý khi chat trống.

**Architecture:** Backend thêm `sources: list[str]` vào `ChatResponse`. Frontend render source pills dưới tin nhắn assistant và hiển thị `SuggestedQuestions` component khi `chatMessages.length === 0`.

**Tech Stack:** FastAPI, React 19, Tailwind CSS 4

---

### Task 1: Backend — thêm sources field

**Files:**
- Modify: `backend/app/api/chat.py`

- [ ] **Step 1: Thêm `sources` vào ChatResponse**

Tìm class `ChatResponse` trong `backend/app/api/chat.py`:
```python
class ChatResponse(BaseModel):
    reply: str
    source: str
```

Thay thành:
```python
class ChatResponse(BaseModel):
    reply: str
    source: str
    sources: list[str] = []
```

- [ ] **Step 2: Populate sources trong LLM path**

Tìm dòng `return ChatResponse(reply=reply, source="AI Assistant Model (RAG)")` và thay thành:

```python
# Build sources list từ context đã dùng
sources_list = []
if latest_price:
    sources_list.append(f"Giá thị trường ngày {latest_price.date}")
if events:
    sources_list.append(f"{len(events)} sự kiện thị trường gần nhất")
return ChatResponse(reply=reply, source="AI Assistant Model (RAG)", sources=sources_list)
```

- [ ] **Step 3: Populate sources trong fallback paths**

Tìm tất cả `return ChatResponse(reply=responseText, source="Database Heuristic Fallback")` và thêm sources:

```python
# Fallback khi có matching_events
return ChatResponse(
    reply=responseText,
    source="Database Heuristic Fallback",
    sources=[f"Sự kiện thị trường: {ev.region}" for ev in list(set(matching_events))[:3]]
)
```

```python
# Fallback khi có latest_price (PPI section)
return ChatResponse(
    reply=responseText,
    source="Database Heuristic Fallback",
    sources=[f"Chỉ số PPI nhựa ngày {latest_price.date}", f"Brent: ${latest_price.price_brent}/bbl"]
)
```

```python
# Các fallback khác — sources rỗng, giữ nguyên default []
return ChatResponse(reply=responseText, source="Database Heuristic Fallback")
```

- [ ] **Step 4: Test API trả về sources**

```bash
cd D:/workspace/stavian && python -c "
import requests
r = requests.post('http://localhost:8000/api/chat', json={'message': 'giá PP hôm nay', 'history': []})
print(r.json())
"
```

Expected: JSON có field `sources` là list (có thể rỗng nếu DB trống).

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/chat.py && git commit -m "$(cat <<'EOF'
feat(chat): add sources list to ChatResponse for data transparency

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
EOF
)"
```

---

### Task 2: Frontend — cập nhật api.js + render sources

**Files:**
- Modify: `frontend/src/services/api.js`
- Modify: `frontend/src/pages/Dashboard.jsx`
- Modify: `frontend/src/components/ChatbotDrawer.jsx`

- [ ] **Step 1: Cập nhật chatService để trả về sources**

Trong `frontend/src/services/api.js`, tìm `chatService`:
```js
export const chatService = {
  sendQuery: async (message, chatHistory = []) => {
    const response = await api.post('/chat', { message, history: chatHistory });
    return response.data;
  },
};
```

Giữ nguyên — `response.data` đã bao gồm `sources` field từ backend.

- [ ] **Step 2: Cập nhật state chatMessages trong Dashboard.jsx**

Hiện tại `chatMessages` lưu `{ role, text }`. Thêm `sources`:

Tìm dòng:
```jsx
setChatMessages(prev => [...prev, { role: 'assistant', text: res.reply || res.response || '' }]);
```
Thay thành:
```jsx
setChatMessages(prev => [...prev, {
  role: 'assistant',
  text: res.reply || res.response || '',
  sources: res.sources || []
}]);
```

- [ ] **Step 3: Render source pills trong Dashboard.jsx**

Tìm đoạn render tin nhắn assistant trong Dashboard.jsx:
```jsx
<div className={`max-w-[80%] px-3.5 py-2.5 rounded-2xl text-sm leading-relaxed ${
  msg.role === 'user'
    ? 'bg-blue-600 text-white rounded-tr-sm'
    : 'bg-gray-100 text-gray-800 rounded-tl-sm'
}`}>
  {msg.text}
</div>
```

Thay thành:
```jsx
<div className="max-w-[80%] flex flex-col gap-1">
  <div className={`px-3.5 py-2.5 rounded-2xl text-sm leading-relaxed ${
    msg.role === 'user'
      ? 'bg-blue-600 text-white rounded-tr-sm'
      : 'bg-gray-100 text-gray-800 rounded-tl-sm'
  }`}>
    {msg.text}
  </div>
  {msg.role === 'assistant' && msg.sources && msg.sources.length > 0 && (
    <div className="flex flex-wrap gap-1 px-1">
      {msg.sources.map((src, si) => (
        <span key={si} className="text-[10px] text-gray-400 bg-gray-50 border border-gray-200 px-2 py-0.5 rounded-full">
          📎 {src}
        </span>
      ))}
    </div>
  )}
</div>
```

- [ ] **Step 4: Commit Dashboard chat sources**

```bash
git add frontend/src/pages/Dashboard.jsx frontend/src/services/api.js && git commit -m "$(cat <<'EOF'
feat(chat): render source pills below assistant messages in Dashboard

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
EOF
)"
```

---

### Task 3: SuggestedQuestions component

**Files:**
- Create: `frontend/src/components/SuggestedQuestions.jsx`
- Modify: `frontend/src/pages/Dashboard.jsx`
- Modify: `frontend/src/components/ChatbotDrawer.jsx`

- [ ] **Step 1: Tạo SuggestedQuestions.jsx**

```jsx
// frontend/src/components/SuggestedQuestions.jsx
export default function SuggestedQuestions({ language = 'vi', onSelect }) {
  const questions = {
    vi: [
      'Giá hạt nhựa PP tháng tới dự báo thế nào?',
      'Nên chốt mua PE tuần này hay chờ?',
      'Rủi ro giá lớn nhất tháng này là gì?',
      'Các yếu tố nào đang ảnh hưởng giá PP?',
    ],
    en: [
      'What is the PP resin price forecast for next month?',
      'Should I buy PE this week or wait?',
      'What are the biggest price risks this month?',
      'What factors are currently affecting PP prices?',
    ],
  };

  return (
    <div className="flex flex-wrap gap-2 mb-3">
      {questions[language].map((q, i) => (
        <button
          key={i}
          onClick={() => onSelect(q)}
          className="text-xs px-3 py-1.5 rounded-xl border border-indigo-200 bg-indigo-50 text-indigo-700 hover:bg-indigo-100 transition-colors text-left"
        >
          {q}
        </button>
      ))}
    </div>
  );
}
```

- [ ] **Step 2: Tích hợp vào Dashboard.jsx Quick Chat**

Thêm import ở đầu Dashboard.jsx:
```jsx
import SuggestedQuestions from '../components/SuggestedQuestions';
```

Tìm phần Quick Chat, trước `{/* Input */}`, thêm:
```jsx
{chatMessages.length === 0 && (
  <SuggestedQuestions
    language={language}
    onSelect={(q) => { setChatInput(q); }}
  />
)}
```

- [ ] **Step 3: Tích hợp vào ChatbotDrawer.jsx**

Đọc `frontend/src/components/ChatbotDrawer.jsx` để tìm chỗ phù hợp, thêm import và component tương tự như Dashboard. Hiển thị SuggestedQuestions khi `messages.length === 0` (hoặc state name tương đương trong ChatbotDrawer).

- [ ] **Step 4: Commit**

```bash
git add frontend/src/components/SuggestedQuestions.jsx frontend/src/pages/Dashboard.jsx frontend/src/components/ChatbotDrawer.jsx && git commit -m "$(cat <<'EOF'
feat(chat): add suggested questions when chat is empty

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
EOF
)"
```
