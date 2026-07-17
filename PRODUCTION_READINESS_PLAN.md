# 📋 Stavian Production Readiness Plan — AI Agent Execution Guide

**Last Updated:** 2026-07-17  
**Target:** Production deployment within 6-8 weeks  
**Status:** In Planning → Phase 1 Ready

---

## 🎯 Executive Summary

Stavian is a **market intelligence platform** for plastic resin (PP/PE/PVC) price forecasting. Current MVP has solid UI/logic but is **NOT production-ready**. This document outlines 5 sequential phases to fix critical gaps:

1. **YQN Freight + Oil Price Integration** (2-3 weeks)
2. **Database & Logging Hardening** (1-2 weeks)
3. **Frontend Optimization** (1 week)
4. **Docker & Deployment** (2-3 weeks)
5. **Monitoring & CI/CD** (Ongoing)

---

## 🚨 Critical Issues Summary

| ID | Issue | Impact | Priority | Est. Effort |
|---|-------|--------|----------|------------|
| **CRIT-1** | YQN Freight matrix not integrated (mock only) | DDP prices incorrect → wrong recommendations | **CRITICAL** | 1 week |
| **CRIT-2** | Oil price (Brent) daily-only sync, not real-time | Intraday forecast loses accuracy | **CRITICAL** | 3 days |
| **CRIT-3** | SQLite database not scalable | Concurrent request failures in prod | **HIGH** | 1 week |
| **HIGH-1** | Generic error logging, no structured logs | Can't debug production issues | **HIGH** | 2 days |
| **HIGH-2** | No input validation on critical endpoints | Security vulnerability | **HIGH** | 3 days |
| **MED-1** | Cache invalidation manual | Stale data served | **MEDIUM** | 2 days |
| **MED-2** | No health checks / monitoring | Unknown when system fails | **MEDIUM** | 1 week |

---

## 📅 PHASE 1: Real-Time Data Integration (Weeks 1-3)

### Goal
Make **YQN freight rates** and **Brent prices** available in real-time, fixing DDP accuracy.

### Prerequisites
- ✅ YQN account created + credentials in `.env` (`YQN_USERNAME`, `YQN_PASSWORD`)
- ✅ EIA API key available (Brent data)
- ✅ Backend running locally for testing

---

### **TASK 1.1: Implement YQN Freight Adapter**

**Assigned to:** AI Agent (Backend)

**Prompt for AI:**

```
OBJECTIVE: Implement YQN Freight Rate Fetcher

CONTEXT:
- Stavian needs real shipping rates from YQN (Chinese freight platform)
- Currently using mock freight rates → causes DDP (landed cost) to be inaccurate
- YQN credentials already in backend/.env: YQN_USERNAME, YQN_PASSWORD, YQN_BASE_URL
- Existing freight schema: backend/app/models/freight_schema.py with tables:
  * FreightRoute: origin_port, destination_port, is_active
  * FreightRateSnapshot: route_id, rate_date, rate_usd_per_ton, rate_usd_per_cbm, updated_at

DELIVERABLES:
1. Create backend/app/services/external_data/yqn_adapter.py with class YQNFreightAdapter:
   - __init__(): authenticate with YQN using credentials from settings
   - async get_daily_freight_matrix(from_port, to_port) → returns dict with rate_usd_per_ton, rate_usd_per_cbm, updated_at
   - async sync_all_active_routes(db) → fetches rates for all active routes, upserts into DB
   - Error handling: log warnings if YQN unavailable, fallback to last known rate

2. Update backend/app/main.py:
   - Add job_sync_yqn_freight_rates() scheduled every 2 hours (07:00-23:00 VNT)
   - Clear cache after successful sync

3. Update backend/app/core/config.py:
   - Validate YQN credentials on startup (raise error if missing)

4. Create test: backend/test_yqn_adapter.py
   - Mock YQN API responses
   - Verify rates are correctly inserted into DB
   - Test fallback behavior when API fails

TECHNICAL NOTES:
- YQN API likely returns JSON with routes/rates — check their documentation
- Use requests.Session with retry logic (3 attempts, 5s timeout)
- Store rate_date as today() to track snapshot history
- Log all API calls with timestamps for audit trail

SUCCESS CRITERIA:
✓ YQN adapter successfully fetches rates (test with mock API)
✓ Rates correctly inserted into freight_rate_snapshot table
✓ Scheduler runs every 2 hours without errors
✓ Fallback to cached rate if API fails
✓ No hardcoded credentials in code
```

---

### **TASK 1.2: Implement Real-Time Brent Price Sync**

**Assigned to:** AI Agent (Backend)

**Prompt for AI:**

```
OBJECTIVE: Upgrade Brent Oil Price from Daily to Real-Time Intraday

CONTEXT:
- Currently Brent syncs only at 07:00 VNT daily (job_sync_market_data)
- Forecast accuracy depends on intraday Brent changes
- EIA API available (settings.EIA_API_KEY in config)
- Current sync uses yfinance ticker "BZ=F" as fallback
- Store in: price_data table (price_date, price_brent)

DELIVERABLES:
1. Update backend/app/services/external_data/fred_yfinance_brent_adapter.py:
   - Add async sync_brent_intraday() method
   - Fetch from: EIA API (primary) → Yahoo Finance (fallback)
   - Check if price changed >0.5% → log as significant move
   - Upsert to price_data with today's date (only latest value per day)

2. Update backend/app/main.py:
   - Add job_sync_brent_intraday() 
   - Schedule every 15 minutes during trading hours (06:00-23:00 VNT)
   - Use IntervalTrigger(minutes=15)
   - Log each sync with old_price → new_price

3. Update cache invalidation:
   - When Brent changes >0.5%, clear forecast cache
   - Trigger job_warm_forecast_cache() after significant change

4. Test: backend/test_brent_realtime.py
   - Mock EIA & Yahoo APIs
   - Verify price updated correctly
   - Test >0.5% change detection
   - Verify cache clearing works

TECHNICAL NOTES:
- EIA API docs: https://www.eia.gov/opendata/
- Check existing code in fred_yfinance_brent_adapter.py for patterns
- Add rate limiting: max 1 call per 5s to avoid API throttling
- Store timestamp with each price for audit trail

SUCCESS CRITERIA:
✓ Brent price fetches every 15 minutes
✓ Significant changes (>0.5%) trigger forecast cache clear
✓ Fallback to Yahoo Finance if EIA fails
✓ No API calls during non-trading hours
✓ All prices logged with timestamps
```

---

### **TASK 1.3: Integrate YQN into DDP Engine**

**Assigned to:** AI Agent (Backend)

**Prompt for AI:**

```
OBJECTIVE: Update DDP Engine to Use Real YQN Freight Rates

CONTEXT:
- DDP formula: DDP = FOB + Freight + Insurance + Domestic + Tariff + Financing
- Currently using mock freight rates → unrealistic DDPs
- YQN adapter now provides real rates (from TASK 1.1)
- DDP Engine: backend/app/services/ddp_engine_service.py

DELIVERABLES:
1. Update backend/app/services/ddp_engine_service.py:
   - Modify calculate_ddp() to fetch latest freight rate from freight_rate_snapshot
   - Query: SELECT * FROM freight_rate_snapshot WHERE route_id=? ORDER BY rate_date DESC LIMIT 1
   - If rate not found: use fallback formula (e.g., estimated_freight = distance_km * 0.5)
   - Add field to response: freight_source ("yqn" | "estimated" | "cached")

2. Update backend/app/api/ddp.py endpoint:
   - Add field to response: freight_snapshot_date (when rate was last updated)
   - Show user: "Freight rate updated at: 2026-07-17 10:30 VNT (YQN)"

3. Update response model DDP_Response:
   - freight_rate_usd_per_ton: <rate from YQN>
   - freight_source: "yqn" | "estimated"
   - rate_date: <when rate was fetched>

4. Test: backend/test_ddp_with_yqn.py
   - Create mock freight rate in DB
   - Call calculate_ddp() with real route
   - Verify DDP includes YQN freight
   - Compare mock vs YQN rates

TECHNICAL NOTES:
- Add query fallback: if YQN rate > 3 days old, log warning
- Cache DDP result for 1 hour to reduce DB queries
- Add index on freight_rate_snapshot(route_id, rate_date) for performance

SUCCESS CRITERIA:
✓ DDP calculations use real YQN rates (not mock)
✓ Freight source clearly labeled in API response
✓ Fallback works when YQN data unavailable
✓ API response time < 100ms (with caching)
✓ Historical freight rates accessible (for auditing)
```

---

## 📅 PHASE 2: Database & Logging Hardening (Weeks 4-5)

### Goal
Replace SQLite with PostgreSQL + implement structured logging for production stability.

---

### **TASK 2.1: PostgreSQL Migration**

**Assigned to:** AI Agent (Backend + DevOps)

**Prompt for AI:**

```
OBJECTIVE: Migrate from SQLite to PostgreSQL

CONTEXT:
- Current: backend/stavian.db (SQLite file-based)
- Problem: no concurrent write support, no replication, not scalable
- Target: PostgreSQL 16 in Docker
- All existing models in backend/app/models/*.py use SQLAlchemy ORM

DELIVERABLES:
1. Create Docker setup:
   - Dockerfile for PostgreSQL 16 with custom init scripts
   - docker-compose.yml with postgres service + volumes
   - Init script: create extensions (uuid-ossp, pg_trgm for search)

2. Setup Alembic migrations:
   - alembic init alembic/ (if not exists)
   - Create initial migration from SQLite schema
   - Generate auto-migration: alembic revision --autogenerate -m "initial_schema"
   - Test migration: alembic upgrade head

3. Update backend configuration:
   - backend/app/core/config.py: support DATABASE_URL env var
   - Default: postgresql://postgres:password@localhost:5432/stavian
   - Add connection pooling: SQLAlchemy pool_size=20, max_overflow=40

4. Create migration guides:
   - docs/MIGRATION_SQLITE_TO_PG.md with step-by-step instructions
   - Export SQLite data → import to PostgreSQL
   - Verification checklist

5. Update deployment docs:
   - Update docker-compose.yml to include both backend + postgres
   - .env.example with correct DATABASE_URL format
   - Instructions to run migrations on startup

TECHNICAL NOTES:
- Use sqlalchemy.create_engine(DATABASE_URL, pool_pre_ping=True)
- pool_pre_ping prevents "connection dropped" errors
- Set up connection string with timeout=30s
- Create db backup before migration

TEST STEPS:
1. Spin up postgres container
2. Run alembic upgrade head
3. Seed test data: python backend/seed_data.py
4. Query all tables → verify data intact
5. Run existing tests against PostgreSQL
6. Performance benchmark: compare query times

SUCCESS CRITERIA:
✓ PostgreSQL running in Docker
✓ All tables migrated from SQLite (zero data loss)
✓ Alembic migrations working
✓ Connection pooling configured
✓ Existing tests pass on PostgreSQL
✓ Migration documentation complete
```

---

### **TASK 2.2: Structured Logging & Error Tracking**

**Assigned to:** AI Agent (Backend)

**Prompt for AI:**

```
OBJECTIVE: Implement Structured (JSON) Logging + Error Tracking

CONTEXT:
- Currently: basic Python logging (text format)
- Problem: hard to search/filter in production
- Need: JSON logs → sent to centralized logging (ELK/Datadog/Papertrail)
- Also implement Sentry for error tracking

DELIVERABLES:
1. Create backend/app/core/logging.py:
   - Configure pythonjsonlogger for JSON output
   - Include: timestamp, level, logger, message, request_id, user_id, duration_ms
   - Log structure:
     {
       "timestamp": "2026-07-17T10:30:45.123Z",
       "level": "INFO",
       "logger": "app.services.ddp_engine",
       "message": "DDP calculated",
       "request_id": "req-abc123",
       "duration_ms": 45,
       "route_id": 5,
       "ddp_value": 1250.50
     }

2. Update backend/app/main.py:
   - Import structured logger
   - Add request context middleware to capture request_id, user_agent, endpoint
   - Log each request: method, path, status_code, duration_ms
   - Log each scheduled job: start, end, status, duration

3. Integrate Sentry (optional, can be optional in .env):
   - backend/app/core/config.py: add SENTRY_DSN env var
   - Initialize Sentry in main.py: sentry_sdk.init(SENTRY_DSN)
   - Automatically capture exceptions + performance traces

4. Create centralized error handler:
   - backend/app/core/exceptions.py with custom exception classes
   - HTTPException wrapper with error codes + structured messages
   - All routers use: raise AppException(code="FREIGHT_API_FAILED", message="...")

5. Update all routers to use structured logging:
   - backend/app/api/data.py, forecast.py, ddp.py, etc.
   - Log at key decision points with relevant context
   - Example: logger.info("forecast_generated", commodity="PP", horizon=30, confidence=0.92)

6. Test: backend/test_logging.py
   - Capture JSON logs
   - Verify all fields present
   - Verify error logging includes stack trace
   - Verify request_id propagates through calls

TECHNICAL NOTES:
- Use uuid4() to generate request_id per request
- Add to all log calls via contextvars (thread-local storage)
- Performance: JSON logging adds <5ms overhead
- Keep log level as INFO in prod (not DEBUG)

SUCCESS CRITERIA:
✓ All logs output as JSON
✓ Each log has request_id for tracing
✓ Errors include full stack trace + context
✓ Performance: log write latency <5ms
✓ Can filter logs by: endpoint, status, duration, error_code
✓ Sentry captures 100% of uncaught exceptions
```

---

### **TASK 2.3: Input Validation & Security Hardening**

**Assigned to:** AI Agent (Backend)

**Prompt for AI:**

```
OBJECTIVE: Add Strict Input Validation + Security Headers

CONTEXT:
- Current: basic Pydantic validation
- Missing: rate limiting, CORS strictness, SQL injection prevention, XSS headers
- Need: OWASP compliance for production

DELIVERABLES:
1. Install security packages:
   - python-slowapi (rate limiting)
   - secure (security headers)

2. Update backend/app/main.py:
   - Add SecurityHeaders middleware:
     * X-Content-Type-Options: nosniff
     * X-Frame-Options: DENY
     * Strict-Transport-Security: max-age=31536000
     * Content-Security-Policy: default-src 'self'
   - Add RateLimiter middleware:
     * Global: 1000 req/min
     * Per-endpoint /api/forecast: 100 req/min per IP
     * Per-endpoint /api/chat: 50 req/min per IP

3. Update all API request models (backend/app/api/schemas.py):
   - Add Field constraints: min_length, max_length, regex patterns
   - Example:
     class ForecastRequest(BaseModel):
       commodity: Literal["PP", "PE", "PVC"]  # enum only
       horizon_days: int = Field(ge=1, le=90)  # 1-90 only
       query: str = Field(max_length=500)  # max 500 chars

4. Add input sanitization:
   - Strip HTML tags from text inputs
   - Validate email format strictly
   - Validate date format (ISO 8601)
   - Use pydantic.validator for custom logic

5. SQL Injection prevention:
   - Verify all DB queries use parameterized queries (SQLAlchemy ORM)
   - Audit: backend/app/services/*.py for raw SQL (if any)
   - Replace with ORM calls

6. Test: backend/test_security.py
   - Rate limit test: send >100 requests → verify 429 response
   - Invalid input test: send malformed JSON → verify 422 response
   - SQL injection test: send "'; DROP TABLE--" → verify safely escaped
   - CORS test: verify only localhost:5173 allowed

TECHNICAL NOTES:
- Use slowapi.Limiter(key_func=get_remote_address) per IP
- Store rate limit counters in Redis if scaling horizontally
- Log all rate-limit violations for monitoring
- Security headers don't break functionality (test with frontend)

SUCCESS CRITERIA:
✓ Rate limiting active: 429 response on exceed
✓ Security headers present in all responses
✓ Input validation rejects invalid requests with 422
✓ No SQL injection vulnerabilities (test with payloads)
✓ CORS restricted to frontend origin only
✓ Password/API keys not logged or exposed
```

---

## 📅 PHASE 3: Frontend Optimization (Week 6)

### Goal
Improve performance, add testing, prepare for production deployment.

---

### **TASK 3.1: Code Splitting & Performance**

**Assigned to:** AI Agent (Frontend)

**Prompt for AI:**

```
OBJECTIVE: Optimize Frontend Bundle Size & Performance

CONTEXT:
- Current: React 19 + Vite 8 + Tailwind 4
- Issue: Large bundle size → slow initial load
- Need: Code splitting, lazy loading, image optimization

DELIVERABLES:
1. Update frontend/vite.config.js:
   - Configure manualChunks to split by feature:
     * vendor chunk (react, echarts, axios) → separate
     * dashboard chunk (Dashboard.jsx + dependencies)
     * intelligence chunk (Intelligence.jsx + all tab components)
     * chat chunk (ChatbotDrawer + ChatService)
   - Target: main bundle <150KB, vendor <200KB, chunks <100KB each

2. Code splitting (already partially done):
   - Verify lazy() imports for Dashboard, Intelligence, DataEntry
   - Add lazy() for large tabs: SignalsTab, HotspotsTab, BriefTab
   - Test: Chrome DevTools → Network tab → verify chunks load on-demand

3. Image optimization:
   - Add vite-plugin-image-min for automatic compression
   - Convert large PNG/JPG to WebP
   - Add lazy loading for off-screen images

4. Build analysis:
   - npm install -D rollup-plugin-visualizer
   - Run: npm run build -- --analyze
   - Identify large dependencies, consider alternatives
   - Document in docs/FRONTEND_PERFORMANCE.md

5. Testing:
   - Lighthouse audit: target score >85
   - Bundle analysis: identify oversized chunks
   - Performance profiling: measure initial load time

TECHNICAL NOTES:
- Vite already has tree-shaking enabled
- Tailwind 4 uses PurgeCSS by default (no unused CSS)
- Test on slow 4G network profile (DevTools)

SUCCESS CRITERIA:
✓ Main bundle <150KB (minified + gzipped)
✓ Vendor bundle <200KB
✓ Individual chunks <100KB
✓ Lighthouse Performance score >85
✓ First Contentful Paint <1.5s on 4G
✓ Code splitting working: chunks load on demand
```

---

### **TASK 3.2: E2E Testing with Playwright**

**Assigned to:** AI Agent (Frontend + Testing)

**Prompt for AI:**

```
OBJECTIVE: Add Playwright E2E Tests for Critical User Flows

CONTEXT:
- No automated tests currently
- Need: validate critical paths work before deployment
- Test: login/data display/forecast/DDP calculation

DELIVERABLES:
1. Setup Playwright:
   - npm install --save-dev @playwright/test
   - npx playwright install
   - Create frontend/playwright.config.js (already exists)

2. Create test files in tests/:
   - tests/e2e/01-dashboard.spec.js
     * Load Dashboard page
     * Verify price charts render
     * Check forecast data displays
     * Test language toggle (VI/EN)
   
   - tests/e2e/02-intelligence.spec.js
     * Navigate to Intelligence page
     * Load each tab (DDP, Arbitrage, Hot Market, Inventory, etc.)
     * Verify data tables/charts render
     * Test expandable rows (hot market rationale)
   
   - tests/e2e/03-api-integration.spec.js
     * Mock API responses with @playwright/test fixtures
     * Test error handling (API timeout, 500 error)
     * Test loading states (spinners show during data fetch)
   
   - tests/e2e/04-accessibility.spec.js
     * Verify keyboard navigation works
     * Check ARIA labels present
     * Test dark mode toggle accessibility

3. Create GitHub Actions workflow:
   - .github/workflows/e2e.yml
   - Trigger: on push to main + pull requests
   - Steps: install deps → build → run playwright → upload results

4. Test fixtures:
   - Create tests/fixtures/mock-api.js
   - Mock all /api/* responses
   - Mock external data (YQN, Brent, freight routes)

TECHNICAL NOTES:
- Use page.route() to intercept API calls
- Leverage existing playwright config (already in repo)
- Run tests in headed mode locally, headless in CI
- Screenshot on failure for debugging

SUCCESS CRITERIA:
✓ All 4 test suites passing locally
✓ Tests run in CI/CD (GitHub Actions)
✓ Failures block PR merge
✓ Coverage: >80% of user workflows
✓ Flaky tests fixed (deterministic)
✓ Test runtime <2 minutes
```

---

## 📅 PHASE 4: Docker & Deployment (Weeks 7-8)

### Goal
Containerize app, prepare for cloud deployment (AWS/GCP/Azure).

---

### **TASK 4.1: Docker Setup & Compose**

**Assigned to:** AI Agent (DevOps)

**Prompt for AI:**

```
OBJECTIVE: Create Docker Setup for Backend + Frontend + PostgreSQL

CONTEXT:
- Need: multi-container setup for local + production
- Services: FastAPI backend, React frontend, PostgreSQL DB
- Use docker-compose for orchestration

DELIVERABLES:
1. Create backend/Dockerfile:
   FROM python:3.11-slim
   WORKDIR /app
   COPY requirements.txt .
   RUN pip install --no-cache-dir -r requirements.txt
   COPY backend/ .
   EXPOSE 8000
   CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

2. Create frontend/Dockerfile (two-stage build):
   Stage 1 (build): Node 20 → npm install, npm run build
   Stage 2 (serve): nginx:alpine → copy dist files
   EXPOSE 80

3. Create docker-compose.yml:
   Services:
   - postgres: image: postgres:16-alpine, volumes: [db_data]
   - backend: build: ./backend, ports: [8000], env: [DATABASE_URL, LLM_API_KEY, YQN_USERNAME/PASSWORD]
   - frontend: build: ./frontend, ports: [80], depends_on: [backend]
   
   Volumes: db_data (persistent DB storage)
   Networks: custom network for service discovery

4. Create nginx.conf for frontend:
   Proxy /api/* to backend:8000
   Serve static files from /usr/share/nginx/html
   Cache policy: no-cache for *.js, 1 year for /assets/*

5. Create docker-compose.prod.yml:
   Production variant with:
   - Replicas (if using Docker Swarm/Kubernetes)
   - Resource limits: backend 2GB RAM, frontend 512MB
   - Restart policies: on-failure

6. Create .dockerignore files:
   Exclude: node_modules, __pycache__, .git, .env files, test directories

7. Documentation: docs/DOCKER_SETUP.md
   - How to build images
   - How to run locally with docker-compose
   - How to push to Docker Hub/ECR
   - Environment variables needed

TECHNICAL NOTES:
- Python slim image saves ~500MB vs full python:3.11
- Multi-stage build for frontend reduces final image size from 1GB to 50MB
- Use .dockerignore to exclude unnecessary files
- nginx reverse proxy handles CORS + compression

TEST STEPS:
1. docker-compose up -d (local development)
2. curl http://localhost/api/data/recent (verify proxy works)
3. Open http://localhost (frontend loads)
4. Check logs: docker-compose logs -f backend
5. Verify PostgreSQL data persists: docker-compose down && docker-compose up

SUCCESS CRITERIA:
✓ docker-compose up starts all 3 services
✓ Frontend proxies to backend successfully
✓ Database persists across container restarts
✓ All env vars can be overridden
✓ Images build without errors
✓ Total image sizes reasonable (backend <500MB, frontend <50MB)
```

---

### **TASK 4.2: CI/CD Pipeline (GitHub Actions)**

**Assigned to:** AI Agent (DevOps)

**Prompt for AI:**

```
OBJECTIVE: Setup GitHub Actions for Automated Testing & Deployment

CONTEXT:
- Repo: anhkon-203/stavian (GitHub public repo)
- Need: automated checks before merge to main
- Pipeline: lint → test → build → (optional) deploy

DELIVERABLES:
1. Create .github/workflows/ci.yml:
   Trigger: push to main, PR to main
   Jobs:
   
   Job 1: Lint & Type Check
   - Backend: pylint backend/app/
   - Backend: mypy backend/app/ (if type hints added)
   - Frontend: npm run lint
   
   Job 2: Unit Tests (Backend)
   - Setup: PostgreSQL service container
   - Run: pytest backend/tests/ (or python test_*.py)
   - Coverage: generate coverage report
   
   Job 3: Unit Tests (Frontend)
   - npm install
   - npm run test (if tests exist)
   
   Job 4: E2E Tests
   - npm install (frontend)
   - npm run build
   - npm run e2e (Playwright tests)
   - Upload artifacts: test results, screenshots on failure
   
   Job 5: Build Docker Images
   - Build backend image
   - Build frontend image
   - (Push to registry only on main branch)

2. Create .github/workflows/deploy.yml:
   Trigger: manual dispatch or tag push (v*.*.*)
   Steps:
   - Checkout code
   - Build Docker images
   - Tag: registry/stavian-backend:latest, :v1.2.3
   - Push to Docker Registry (Docker Hub / AWS ECR)
   - (Optional) Deploy to cloud (AWS ECS, GCP Cloud Run)

3. Create .env.test file:
   Test-specific env vars (mock API keys, test DB)

4. Create requirements-dev.txt:
   Testing deps: pytest, pytest-cov, pylint, mypy

5. Create frontend/.eslintrc.js (if missing):
   ESLint config for code style checking

TECHNICAL NOTES:
- Use GitHub secrets to store: DOCKER_REGISTRY_PASSWORD, AWS credentials
- Use matrix strategy for testing across Python versions (3.10, 3.11, 3.12)
- Cache npm deps + pip deps for faster CI
- Run tests in parallel to save time

SUCCESS CRITERIA:
✓ CI runs on every PR, blocks merge if failing
✓ Lint check enforces style consistency
✓ Unit tests achieve >70% coverage
✓ E2E tests validate user flows
✓ Docker images build successfully
✓ CI runtime <10 minutes total
```

---

### **TASK 4.3: Health Checks & Monitoring**

**Assigned to:** AI Agent (Backend)

**Prompt for AI:**

```
OBJECTIVE: Add Health Checks + Prometheus Metrics for Production

CONTEXT:
- Need: detect when system is unhealthy
- Use: /health endpoint + Prometheus metrics for monitoring
- Tools: prometheus-client library

DELIVERABLES:
1. Create backend/app/core/health.py:
   Class HealthChecker:
   - check_database(): SELECT 1 from DB (connection alive?)
   - check_forecast_cache(): is cache populated?
   - check_yqn_service(): was YQN sync successful recently?
   - check_external_apis(): last successful sync times
   
   Returns: {"status": "healthy|degraded|unhealthy", "checks": {...}, "uptime": "2h 15m"}

2. Add /health endpoint in backend/app/api/health.py:
   @app.get("/health")
   def get_health():
       checker = HealthChecker()
       status = checker.run_all()
       http_code = 200 if status.status == "healthy" else 503
       return status (with http_code)
   
   Response:
   {
     "status": "healthy",
     "timestamp": "2026-07-17T10:30:45Z",
     "uptime_seconds": 7200,
     "checks": {
       "database": {"status": "ok", "response_time_ms": 5},
       "yqn_api": {"status": "ok", "last_sync": "2026-07-17T10:30:00Z"},
       "forecast_cache": {"status": "ok", "entries": 150},
       "brent_price": {"status": "ok", "last_update": "2026-07-17T10:29:30Z"}
     }
   }

3. Add Prometheus metrics:
   - Install: prometheus-client
   - Track in backend/app/core/metrics.py:
     * http_requests_total (counter: method, path, status)
     * http_request_duration_seconds (histogram)
     * forecast_generation_duration (histogram)
     * forecast_cache_size (gauge)
     * api_errors_total (counter: endpoint, error_type)
     * yqn_api_calls_total (counter: success/failure)
   
   - Expose at /metrics endpoint:
     @app.get("/metrics")
     def get_metrics():
         return Response(content=generate_latest(), media_type="text/plain")

4. Add middleware to track metrics:
   - Every request → increment http_requests_total
   - Record response time → histogram
   - Track errors → error counters

5. Create monitoring docs: docs/MONITORING.md
   - How to setup Prometheus scraper
   - How to create Grafana dashboard
   - Alert rules (e.g., if health != ok for 5min → alert)

6. Docker setup:
   - Add prometheus.yml for local monitoring
   - Add grafana service in docker-compose (optional for local)

TECHNICAL NOTES:
- Health check should complete <1s
- Cache health check results (5s TTL) to avoid blocking
- Use exponential backoff for external API health checks
- Document each metric and how to interpret

SUCCESS CRITERIA:
✓ /health endpoint responds <1s
✓ Gracefully degrades (shows which component failed)
✓ /metrics exposes Prometheus-compatible format
✓ Can setup Prometheus scraper to collect metrics
✓ Sample Grafana dashboard provided
✓ Health check catches real failures (DB down, API timeout)
```

---

## 📅 PHASE 5: Pre-Launch Checklist

Before going to production, verify:

### Security Checklist
- [ ] No hardcoded secrets in code (all in .env)
- [ ] Database credentials strong (>20 chars, symbols)
- [ ] SSL/TLS certificate configured (if using https)
- [ ] CORS restricted to known frontend domains
- [ ] Rate limiting active
- [ ] Input validation on all endpoints
- [ ] Sentry error tracking configured
- [ ] Security headers enabled (X-Frame-Options, CSP, etc.)

### Performance Checklist
- [ ] Frontend bundle size <200KB (main + vendor)
- [ ] Backend response time <100ms (p95)
- [ ] Database queries indexed (no full table scans)
- [ ] Cache configured (Redis or in-memory)
- [ ] Load tested with 100 concurrent users
- [ ] Lighthouse score >85
- [ ] YQN freight rates updating successfully
- [ ] Brent prices syncing every 15 min

### Operational Checklist
- [ ] Health check endpoint responding
- [ ] Logs structured (JSON format)
- [ ] Monitoring dashboards set up
- [ ] Alert rules configured (downtime, errors >threshold)
- [ ] Backup strategy in place (DB backups daily)
- [ ] Rollback procedure documented
- [ ] On-call runbook created
- [ ] Incident response plan ready

### Data Quality Checklist
- [ ] Price data validated (no negative, NaN, outliers)
- [ ] Freight routes complete (all major port pairs)
- [ ] Forecast accuracy MAPE <15% on historical data
- [ ] DDP calculations verified against manual calcs
- [ ] YQN rates reasonable (within 20% of market benchmark)
- [ ] Exchange rates (USD/VND) up-to-date

---

## 🎬 Getting Started: Next Steps

### For AI Agent to Begin:

1. **Start with TASK 1.1** (YQN Adapter):
   ```bash
   # Backend team runs:
   cd backend
   # Create: backend/app/services/external_data/yqn_adapter.py
   # Follow the prompt above
   # Test locally: python -m pytest test_yqn_adapter.py
   ```

2. **Once TASK 1.1 complete**, proceed to TASK 1.2 (Brent real-time)

3. **Each task completed** → update this file's status section

4. **Weekly checkpoint**:
   - Run: `python backend/test_all_paths.py`
   - Verify all APIs responding
   - Check logs for errors

---

## 📞 Troubleshooting & Common Issues

### Issue: "ModuleNotFoundError: No module named 'yqn_adapter'"
**Fix:** Verify file created at `backend/app/services/external_data/yqn_adapter.py`

### Issue: "PostgreSQL connection timeout"
**Fix:** Check docker container: `docker-compose ps` → `docker-compose logs postgres`

### Issue: "YQN API returns 401 Unauthorized"
**Fix:** Verify credentials in `.env`: `YQN_USERNAME`, `YQN_PASSWORD` not empty

### Issue: "Forecast cache not clearing after Brent change"
**Fix:** Check if cache clearing code runs: grep "forecast_cache.clear" backend/app/main.py

---

## 📊 Status Tracking

Update this table as tasks complete:

| Phase | Task | Status | Owner | Completion Date | Notes |
|-------|------|--------|-------|-----------------|-------|
| **1** | TASK 1.1: YQN Adapter | ⏳ Not Started | — | — | — |
| **1** | TASK 1.2: Brent Real-time | ⏳ Not Started | — | — | — |
| **1** | TASK 1.3: DDP Integration | ⏳ Not Started | — | — | — |
| **2** | TASK 2.1: PostgreSQL Migration | ⏳ Not Started | — | — | — |
| **2** | TASK 2.2: Structured Logging | ⏳ Not Started | — | — | — |
| **2** | TASK 2.3: Security Hardening | ⏳ Not Started | — | — | — |
| **3** | TASK 3.1: Frontend Optimization | ⏳ Not Started | — | — | — |
| **3** | TASK 3.2: E2E Testing | ⏳ Not Started | — | — | — |
| **4** | TASK 4.1: Docker Setup | ⏳ Not Started | — | — | — |
| **4** | TASK 4.2: CI/CD Pipeline | ⏳ Not Started | — | — | — |
| **4** | TASK 4.3: Health & Monitoring | ⏳ Not Started | — | — | — |

**Legend:** ⏳ Not Started | 🔄 In Progress | ✅ Complete | ⚠️ Blocked

---

## 📚 Useful References

- [FastAPI Best Practices](https://fastapi.tiangolo.com/)
- [SQLAlchemy with PostgreSQL](https://docs.sqlalchemy.org/en/20/)
- [Alembic Migrations](https://alembic.sqlalchemy.org/)
- [Docker Best Practices](https://docs.docker.com/develop/dev-best-practices/)
- [GitHub Actions](https://docs.github.com/en/actions)
- [Prometheus Metrics](https://prometheus.io/docs/)
- [OWASP Security](https://owasp.org/www-project-top-ten/)

---

**Document Version:** 1.0  
**Last Updated:** 2026-07-17  
**Next Review:** 2026-07-24 (weekly)
