# SP6: Auth / RBAC — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thêm JWT authentication và phân quyền theo role (admin/executive/sales) cho toàn bộ hệ thống.

**Architecture:** Backend dùng `python-jose` + `passlib[bcrypt]` để sinh/verify JWT. Mỗi API endpoint được bảo vệ bằng `get_current_user` dependency. Frontend dùng `AuthContext` + axios interceptor để tự động gắn token. Login page redirect về `/` sau khi đăng nhập. CORS thu hẹp về localhost trong dev.

**Tech Stack:** FastAPI, python-jose, passlib, React 19, axios, Tailwind CSS 4

---

### Task 1: Backend — User model + JWT utils

**Files:**
- Modify: `backend/app/models/schema.py`
- Create: `backend/app/core/security.py`
- Modify: `backend/app/core/config.py`
- Modify: `backend/requirements.txt`

- [ ] **Step 1: Cài dependencies**

Trong `backend/requirements.txt`, thêm:
```
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4
```

```bash
cd D:/workspace/stavian/backend && pip install "python-jose[cryptography]==3.3.0" "passlib[bcrypt]==1.7.4"
```

- [ ] **Step 2: Thêm User model vào schema.py**

Trong `backend/app/models/schema.py`, thêm sau class `AlertEvent`:

```python
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, nullable=False, index=True)
    hashed_password = Column(String, nullable=False)
    role = Column(String, nullable=False)   # 'admin', 'executive', 'sales'
    full_name = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)
    last_login = Column(DateTime, nullable=True)
```

- [ ] **Step 3: Thêm JWT_SECRET_KEY vào config.py**

Trong `backend/app/core/config.py`, thêm field:

```python
class Settings(BaseSettings):
    # ... existing fields ...
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "stavian-dev-secret-change-in-production")
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_HOURS: int = 8
```

- [ ] **Step 4: Tạo security.py**

```python
# backend/app/core/security.py
from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer_scheme = HTTPBearer(auto_error=False)

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)

def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(hours=settings.JWT_EXPIRE_HOURS)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)

def decode_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except JWTError:
        return None

def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db)
):
    """Dependency: trả về User object nếu token hợp lệ, raise 401 nếu không."""
    from app.models.schema import User
    
    if not credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token không hợp lệ hoặc thiếu")
    
    payload = decode_token(credentials.credentials)
    if not payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token hết hạn hoặc không hợp lệ")
    
    username: str = payload.get("sub")
    if not username:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token thiếu thông tin người dùng")
    
    user = db.query(User).filter(User.username == username, User.is_active == True).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Người dùng không tồn tại hoặc đã bị khoá")
    
    return user

def require_role(*roles: str):
    """Dependency factory: yêu cầu user có một trong các roles được chỉ định."""
    def checker(current_user=Depends(get_current_user)):
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Vai trò '{current_user.role}' không có quyền truy cập chức năng này"
            )
        return current_user
    return checker
```

- [ ] **Step 5: Commit**

```bash
git add backend/app/models/schema.py backend/app/core/security.py backend/app/core/config.py backend/requirements.txt && git commit -m "$(cat <<'EOF'
feat(auth): add User model, JWT security utilities, and config settings

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
EOF
)"
```

---

### Task 2: Backend — Auth API router

**Files:**
- Create: `backend/app/api/auth.py`
- Modify: `backend/app/main.py`
- Modify: `backend/seed_data.py`

- [ ] **Step 1: Tạo auth.py**

```python
# backend/app/api/auth.py
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import hash_password, verify_password, create_access_token, get_current_user
from app.models.schema import User

router = APIRouter()

class LoginRequest(BaseModel):
    username: str
    password: str

class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    full_name: str

@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == body.username, User.is_active == True).first()
    if not user or not verify_password(body.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Tên đăng nhập hoặc mật khẩu không đúng"
        )
    user.last_login = datetime.utcnow()
    db.commit()
    
    token = create_access_token({"sub": user.username, "role": user.role})
    return LoginResponse(
        access_token=token,
        role=user.role,
        full_name=user.full_name or user.username
    )

@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "username": current_user.username,
        "role": current_user.role,
        "full_name": current_user.full_name,
        "last_login": str(current_user.last_login) if current_user.last_login else None
    }
```

- [ ] **Step 2: Đăng ký auth router trong main.py**

Trong `backend/app/main.py`, thêm:
```python
from app.api import data, document, forecast, chat, alerts, auth
from app.models.schema import PriceData, MarketEvent, Document, PriceAlert, AlertEvent, User

app.include_router(auth.router, prefix="/api/auth", tags=["Auth"])
```

- [ ] **Step 3: Thêm seed users vào seed_data.py**

Đọc `backend/seed_data.py` để tìm entry point. Thêm hàm seed_users và gọi nó:

```python
def seed_users(db):
    from app.models.schema import User
    from app.core.security import hash_password
    
    default_users = [
        {"username": "admin", "password": "admin123", "role": "admin", "full_name": "Quản trị viên"},
        {"username": "sales1", "password": "sales123", "role": "sales", "full_name": "Nhân viên Sales"},
        {"username": "exec1", "password": "exec123", "role": "executive", "full_name": "Lãnh đạo"},
    ]
    
    for u in default_users:
        exists = db.query(User).filter(User.username == u["username"]).first()
        if not exists:
            db.add(User(
                username=u["username"],
                hashed_password=hash_password(u["password"]),
                role=u["role"],
                full_name=u["full_name"]
            ))
    db.commit()
    print("Users seeded OK")

# Gọi trong main seed function
seed_users(db)
```

- [ ] **Step 4: Chạy seed và test login**

```bash
cd D:/workspace/stavian/backend && python seed_data.py
```

```bash
python3 -c "
import requests
r = requests.post('http://localhost:8000/api/auth/login', json={'username': 'admin', 'password': 'admin123'})
print(r.status_code, r.json())
token = r.json()['access_token']
me = requests.get('http://localhost:8000/api/auth/me', headers={'Authorization': f'Bearer {token}'})
print(me.json())
"
```

Expected: login trả về token, /me trả về user info.

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/auth.py backend/app/main.py backend/seed_data.py && git commit -m "$(cat <<'EOF'
feat(auth): add login endpoint, /me endpoint, and seed default users

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
EOF
)"
```

---

### Task 3: Backend — Bảo vệ các endpoints theo role

**Files:**
- Modify: `backend/app/api/data.py`
- Modify: `backend/app/api/alerts.py`

- [ ] **Step 1: Bảo vệ POST /data/prices và POST /data/upload — admin only**

Trong `backend/app/api/data.py`, thêm import:
```python
from app.core.security import get_current_user, require_role
```

Thêm dependency vào endpoint POST:
```python
@router.post("/prices")
def upsert_price(
    body: PriceDataCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin"))  # thêm dòng này
):
    ...

@router.post("/upload")
async def upload_price_file(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin"))  # thêm dòng này
):
    ...
```

GET endpoints (`/prices`, `/overview`) không cần bảo vệ — public.

- [ ] **Step 2: Bảo vệ POST /alerts — admin + executive**

Trong `backend/app/api/alerts.py`, thêm import:
```python
from app.core.security import get_current_user, require_role
```

Thêm dependency:
```python
@router.post("")
def create_alert(
    body: AlertCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin", "executive"))  # thêm
):
    ...

@router.delete("/{alert_id}")
def delete_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin", "executive"))  # thêm
):
    ...
```

- [ ] **Step 3: Test phân quyền**

```bash
python3 -c "
import requests

# Login với sales1
r = requests.post('http://localhost:8000/api/auth/login', json={'username': 'sales1', 'password': 'sales123'})
token = r.json()['access_token']

# Thử POST /data/prices với sales → phải bị 403
r2 = requests.post('http://localhost:8000/api/data/prices',
    json={'date': '2026-07-08', 'price_pp': 1300},
    headers={'Authorization': f'Bearer {token}'}
)
print('Sales POST prices (expect 403):', r2.status_code)

# Login admin → phải được 200
r3 = requests.post('http://localhost:8000/api/auth/login', json={'username': 'admin', 'password': 'admin123'})
admin_token = r3.json()['access_token']
r4 = requests.post('http://localhost:8000/api/data/prices',
    json={'date': '2026-07-08', 'price_pp': 1300.0},
    headers={'Authorization': f'Bearer {admin_token}'}
)
print('Admin POST prices (expect 200/inserted/updated):', r4.status_code, r4.json())
"
```

- [ ] **Step 4: Commit**

```bash
git add backend/app/api/data.py backend/app/api/alerts.py && git commit -m "$(cat <<'EOF'
feat(auth): protect data write and alert create/delete endpoints by role

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
EOF
)"
```

---

### Task 4: Frontend — AuthContext + Login page

**Files:**
- Create: `frontend/src/contexts/AuthContext.jsx`
- Create: `frontend/src/pages/Login.jsx`
- Modify: `frontend/src/services/api.js`
- Modify: `frontend/src/App.jsx`

- [ ] **Step 1: Tạo AuthContext.jsx**

```jsx
// frontend/src/contexts/AuthContext.jsx
import React, { createContext, useContext, useState, useEffect } from 'react';
import api from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);     // { username, role, full_name }
  const [token, setToken] = useState(() => localStorage.getItem('auth_token'));
  const [loading, setLoading] = useState(true);

  // Khi có token, load thông tin user
  useEffect(() => {
    if (token) {
      api.get('/auth/me')
        .then(r => setUser(r.data))
        .catch(() => { localStorage.removeItem('auth_token'); setToken(null); })
        .finally(() => setLoading(false));
    } else {
      setLoading(false);
    }
  }, [token]);

  const login = async (username, password) => {
    const r = await api.post('/auth/login', { username, password });
    const { access_token, role, full_name } = r.data;
    localStorage.setItem('auth_token', access_token);
    setToken(access_token);
    setUser({ username, role, full_name });
    return r.data;
  };

  const logout = () => {
    localStorage.removeItem('auth_token');
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, token, login, logout, loading }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
```

- [ ] **Step 2: Thêm axios interceptor vào api.js**

Trong `frontend/src/services/api.js`, thêm interceptor sau khi tạo `api`:

```js
// Tự động gắn Bearer token
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('auth_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Redirect về login khi nhận 401
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('auth_token');
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);
```

- [ ] **Step 3: Tạo Login.jsx**

```jsx
// frontend/src/pages/Login.jsx
import React, { useState } from 'react';
import { Layers } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';

export default function Login() {
  const { login } = useAuth();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      await login(username, password);
      window.location.href = '/';
    } catch (err) {
      setError(err.response?.data?.detail || 'Đăng nhập thất bại. Kiểm tra lại tên đăng nhập và mật khẩu.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gray-50 flex items-center justify-center p-4">
      <div className="w-full max-w-sm">
        {/* Logo */}
        <div className="flex flex-col items-center mb-8">
          <div className="h-12 w-12 bg-indigo-600 rounded-2xl flex items-center justify-center text-white shadow-lg shadow-indigo-600/30 mb-3">
            <Layers className="h-6 w-6" />
          </div>
          <h1 className="text-2xl font-bold text-gray-900">Stavian Predictor</h1>
          <p className="text-sm text-gray-500 mt-1">AI Dự Báo Giá Nhựa</p>
        </div>

        {/* Form */}
        <div className="bg-white rounded-2xl shadow-sm border border-gray-200 p-6">
          <h2 className="text-lg font-semibold text-gray-800 mb-5">Đăng nhập</h2>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="text-xs font-medium text-gray-600 block mb-1">Tên đăng nhập</label>
              <input
                type="text"
                value={username}
                onChange={e => setUsername(e.target.value)}
                placeholder="admin / sales1 / exec1"
                required
                className="w-full px-3 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-indigo-400"
              />
            </div>
            <div>
              <label className="text-xs font-medium text-gray-600 block mb-1">Mật khẩu</label>
              <input
                type="password"
                value={password}
                onChange={e => setPassword(e.target.value)}
                required
                className="w-full px-3 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-indigo-400"
              />
            </div>

            {error && (
              <div className="text-sm text-rose-500 bg-rose-50 rounded-lg px-3 py-2">{error}</div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 bg-indigo-600 hover:bg-indigo-700 disabled:bg-gray-300 text-white rounded-xl font-medium text-sm transition"
            >
              {loading ? 'Đang đăng nhập...' : 'Đăng nhập'}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
```

- [ ] **Step 4: Commit**

```bash
git add frontend/src/contexts/AuthContext.jsx frontend/src/pages/Login.jsx frontend/src/services/api.js && git commit -m "$(cat <<'EOF'
feat(auth): add AuthContext, Login page, and axios JWT interceptors

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
EOF
)"
```

---

### Task 5: Frontend — Bảo vệ routes + conditional UI theo role

**Files:**
- Modify: `frontend/src/main.jsx`
- Modify: `frontend/src/App.jsx`

- [ ] **Step 1: Bọc app với AuthProvider trong main.jsx**

Đọc `frontend/src/main.jsx`. Thêm AuthProvider:

```jsx
import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App.jsx'
import './index.css'
import { AuthProvider } from './contexts/AuthContext'

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <AuthProvider>
      <App />
    </AuthProvider>
  </React.StrictMode>,
)
```

- [ ] **Step 2: Thêm auth guard và conditional UI vào App.jsx**

Thêm imports:
```jsx
import { useAuth } from './contexts/AuthContext';
import Login from './pages/Login';
```

Trong component `App`, thêm:
```jsx
const { user, logout, loading } = useAuth();

// Loading state
if (loading) {
  return <div className="min-h-screen flex items-center justify-center">
    <div className="animate-spin h-8 w-8 border-4 border-indigo-600 border-t-transparent rounded-full" />
  </div>;
}

// Auth guard
if (!user) {
  return <Login />;
}
```

Trong nav, ẩn tab "Nhập liệu" với roles không phải admin:
```jsx
{user.role === 'admin' && (
  <button onClick={() => setCurrentPage('dataentry')} ...>
    <Database className="h-3.5 w-3.5" />
    <span className="hidden sm:inline">{language === 'vi' ? 'Nhập liệu' : 'Data Entry'}</span>
  </button>
)}
```

Thêm logout button trong header (trước language toggle):
```jsx
<div className="hidden sm:flex items-center gap-1 px-3 py-2 bg-gray-100 rounded-xl border border-gray-200 text-xs text-gray-600">
  <span className="font-medium">{user.full_name || user.username}</span>
  <span className="text-gray-300 mx-1">|</span>
  <span className="text-indigo-600 capitalize">{user.role}</span>
</div>
<button
  onClick={logout}
  className="p-2 rounded-xl bg-gray-100 hover:bg-rose-50 hover:text-rose-600 text-gray-500 transition border border-gray-200"
  title="Đăng xuất"
>
  <LogOut className="h-4 w-4" />
</button>
```

Thêm `LogOut` vào lucide imports:
```jsx
import { Sun, Moon, TrendingUp, FileText, Layers, Activity, Bot, Database, LogOut } from 'lucide-react';
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/main.jsx frontend/src/App.jsx && git commit -m "$(cat <<'EOF'
feat(auth): add auth guard, role-based nav visibility, and logout button

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
EOF
)"
```

---

### Task 6: Kiểm tra end-to-end toàn bộ auth flow

- [ ] **Step 1: Start backend và frontend**

```bash
# Terminal 1 — backend
cd D:/workspace/stavian/backend && uvicorn app.main:app --reload --port 8000

# Terminal 2 — frontend  
cd D:/workspace/stavian/frontend && npm run dev
```

- [ ] **Step 2: Test flow admin**

1. Mở browser → `http://localhost:5173` → thấy Login page
2. Đăng nhập `admin` / `admin123` → redirect về Dashboard
3. Kiểm tra: tab "Nhập liệu" hiển thị, badge alert hiển thị, user name + role hiển thị
4. Vào trang Nhập liệu → nhập một dòng giá → lưu thành công

- [ ] **Step 3: Test flow sales**

1. Logout → đăng nhập `sales1` / `sales123`
2. Kiểm tra: tab "Nhập liệu" KHÔNG hiển thị
3. Dashboard và Intelligence vẫn truy cập được
4. Chat hoạt động bình thường

- [ ] **Step 4: Test flow executive**

1. Logout → đăng nhập `exec1` / `exec123`
2. Kiểm tra: tab "Nhập liệu" KHÔNG hiển thị
3. Dashboard và Overview tab hoạt động
4. Alert panel hiển thị, có thể xem events

- [ ] **Step 5: Final commit**

```bash
git add -A && git commit -m "$(cat <<'EOF'
feat(auth): complete RBAC implementation - auth guard, role-based UI, full flow verified

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
EOF
)"
```
