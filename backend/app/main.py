import torch  # Must be imported first to prevent c10.dll loading issues on Windows

import logging
import warnings

# Configure root logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

# Suppress statsmodels frequency inference warnings from SARIMA fallback model
warnings.filterwarnings(
    "ignore",
    message="No frequency information was provided",
    category=UserWarning,
    module="statsmodels",
)
from contextlib import asynccontextmanager
from datetime import date, datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from app.core.config import settings
from app.api import data, document, forecast, chat, alerts, sap, freight, ddp, hot_market, inventory, arbitrage, financing_cost, data_lake, intelligence, v1
from app.core.database import engine, Base, SessionLocal
from app.models.schema import PriceData, MarketEvent, Document, PriceAlert, AlertEvent
from app.models import sap_schema, freight_schema, tariff_schema, platt_schema  # noqa: F401 - register SAP, Freight, Tariff, Platt, and PriceUnified tables with Base.metadata
from app.models import price_unified  # noqa: F401

# Ensure database tables are created
Base.metadata.create_all(bind=engine)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Scheduled jobs
# ---------------------------------------------------------------------------

async def job_sync_market_data():
    """Daily job: fetch Brent/FX/Freight from APIs and upsert into DB."""
    db = SessionLocal()
    try:
        from app.services.market_data_fetcher import sync_today_market_data
        result = sync_today_market_data(db)
        logger.info(f"[Scheduler] Market data synced: {result}")

        # Sync freight route rates if freight_index is available
        if result and result.get("values", {}).get("freight_index"):
            from app.services.freight_route_service import sync_today_freight_rates
            freight_result = sync_today_freight_rates(db, result["values"]["freight_index"])
            logger.info(f"[Scheduler] Freight route rates synced: {freight_result}")

        # After new data → clear forecast cache + warm up TimesFM for all commodities
        await job_warm_forecast_cache()
    except Exception as e:
        logger.error(f"[Scheduler] Market data sync failed: {e}")
    finally:
        db.close()


async def job_crawl_rss_market_events():
    """Daily job: crawl RSS feeds, extract events using LLM, and upsert into DB."""
    import asyncio
    try:
        from app.services.qualitative.rss_crawler import sync_rss_market_events
        # Run sync RSS crawler in a thread pool to avoid blocking the event loop
        result = await asyncio.to_thread(sync_rss_market_events)
        logger.info(f"[Scheduler] RSS market events crawled and synced: {result}")
        
        # After new events → warm up forecast cache to include qualitative scores
        if result.get("inserted", 0) > 0:
            await job_warm_forecast_cache()
    except Exception as e:
        logger.error(f"[Scheduler] RSS market events sync failed: {e}")


async def job_check_price_alerts():
    """Background job: automatically check price alerts based on latest market data."""
    import asyncio
    try:
        from app.api.alerts import check_alerts
        from app.services.alert_service import run_all_alerts
        from app.core.database import SessionLocal
        db = SessionLocal()
        try:
            # Legacy alert check
            result = await asyncio.to_thread(check_alerts)
            if result.get("triggered", 0) > 0:
                logger.info(f"[Scheduler] Price alerts auto-check completed: {result['triggered']} alerts triggered")
            else:
                logger.info("[Scheduler] Price alerts auto-check completed: no new alerts triggered")
            # Sprint 2 rebuild: full alert service (price_unified, freight, events)
            alert_result = await asyncio.to_thread(run_all_alerts, db)
            if alert_result["total_triggered"] > 0:
                logger.info(f"[Scheduler] AlertService triggered: {alert_result}")
        finally:
            db.close()
    except Exception as e:
        logger.error(f"[Scheduler] Price alerts auto-check failed: {e}")


async def job_warm_forecast_cache():
    """
    Pre-compute and cache base ensemble forecasts, scenario forecasts, and reasoning texts
    for all commodities and languages. This runs in the background at startup or after a daily sync.
    """
    import asyncio
    from app.services.forecasting.ensemble import _FORECAST_CACHE
    from app.api.forecast import warm_predict_cache_for_all

    # 1. Clear in-memory ensemble cache only (do not delete persistent JSON file cache)
    _FORECAST_CACHE.clear()
    logger.info("[WarmCache] Cleared in-memory ensemble cache, starting warm-up check...")

    # 2. Run the warming logic in a background thread to prevent blocking the event loop
    try:
        await asyncio.to_thread(warm_predict_cache_for_all)
        logger.info("[WarmCache] Forecast cache warm-up completed successfully.")
    except Exception as e:
        logger.error(f"[WarmCache] Cache warm-up failed: {e}", exc_info=True)


async def job_daily_accuracy_update():
    """Daily job lúc 08:00 VNT: backfill actuals, tính MAPE, rebalance ensemble weights."""
    import asyncio
    from datetime import date, timedelta
    db = SessionLocal()
    try:
        from app.services.forecasting.accuracy_service import (
            backfill_actuals,
            rebalance_ensemble_weights,
        )
        yesterday = date.today() - timedelta(days=1)
        backfill_actuals(db, yesterday)
        logger.info(f"[AccuracyJob] Backfilled actuals for {yesterday}")

        for commodity in ["PP", "PE", "PVC"]:
            rebalance_ensemble_weights(db, commodity)
            logger.info(f"[AccuracyJob] Rebalanced weights for {commodity}")

        # Clear forecast cache so next request uses updated weights
        from app.services.forecasting.ensemble import _FORECAST_CACHE
        _FORECAST_CACHE.clear()
        logger.info("[AccuracyJob] Cleared forecast cache after weight rebalance")
    except Exception as e:
        logger.error(f"[AccuracyJob] Daily accuracy update failed: {e}")
    finally:
        db.close()


async def job_intelligence_signal_ingestion():
    """Background job: ingest signals from RSS/API sources every 15 minutes."""
    import asyncio
    try:
        from app.services.intelligence.signal_fetcher import run_signal_ingestion
        result = await asyncio.to_thread(run_signal_ingestion)
        if result.get("saved", 0) > 0:
            logger.info(f"[IntelligenceJob] Signal ingestion completed: {result}")
    except Exception as e:
        logger.error(f"[IntelligenceJob] Signal ingestion failed: {e}")


async def job_intelligence_correlation():
    """Background job: run correlation engine every 30 minutes."""
    import asyncio
    try:
        from app.services.intelligence.correlation_engine import run_correlation_pipeline
        result = await asyncio.to_thread(run_correlation_pipeline)
        if result.get("events_created", 0) > 0:
            logger.info(f"[IntelligenceJob] Correlation pipeline completed: {result}")
    except Exception as e:
        logger.error(f"[IntelligenceJob] Correlation pipeline failed: {e}")


async def job_intelligence_hotspot_update():
    """Background job: update hotspot status every hour."""
    import asyncio
    try:
        from app.services.intelligence.hotspot_tracker import run_hotspot_update
        result = await asyncio.to_thread(run_hotspot_update)
        logger.info(f"[IntelligenceJob] Hotspot update completed: {result}")
    except Exception as e:
        logger.error(f"[IntelligenceJob] Hotspot update failed: {e}")


async def job_intelligence_brief():
    """Daily job: generate market brief at 7:30 VNT."""
    import asyncio
    try:
        from app.services.intelligence.brief_generator import generate_daily_brief
        result = await asyncio.to_thread(generate_daily_brief)
        logger.info(f"[IntelligenceJob] Daily brief generated: {result}")
    except Exception as e:
        logger.error(f"[IntelligenceJob] Daily brief generation failed: {e}")


# ---------------------------------------------------------------------------
# App lifespan (startup / shutdown)
# ---------------------------------------------------------------------------

scheduler = AsyncIOScheduler(timezone="Asia/Ho_Chi_Minh")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- Startup ---
    # 1. Schedule daily sync, RSS crawl, and interval real-time polling
    scheduler.add_job(
        job_sync_market_data,
        CronTrigger(hour=7, minute=0, timezone="Asia/Ho_Chi_Minh"),
        id="daily_market_sync",
        replace_existing=True,
        name="Daily Market Data Sync (7:00 VNT)",
    )
    scheduler.add_job(
        job_sync_market_data,
        IntervalTrigger(minutes=5),
        id="realtime_market_sync_interval",
        replace_existing=True,
        name="Real-time Market Data Sync (Every 5 min)",
    )
    scheduler.add_job(
        job_check_price_alerts,
        IntervalTrigger(minutes=5),
        id="auto_price_alert_check_interval",
        replace_existing=True,
        name="Auto Price Alert Check (Every 5 min)",
    )
    scheduler.add_job(
        job_crawl_rss_market_events,
        CronTrigger(hour=7, minute=15, timezone="Asia/Ho_Chi_Minh"),
        id="daily_rss_crawl",
        replace_existing=True,
        name="Daily RSS Market Events Crawl (7:15 VNT)",
    )
    scheduler.add_job(
        job_daily_accuracy_update,
        CronTrigger(hour=8, minute=0, timezone="Asia/Ho_Chi_Minh"),
        id="daily_accuracy_update",
        replace_existing=True,
        name="Daily Accuracy Self-Improvement (8:00 VNT)",
    )
    # Intelligence Platform v2 jobs
    scheduler.add_job(
        job_intelligence_signal_ingestion,
        IntervalTrigger(minutes=15),
        id="intelligence_signal_ingestion",
        replace_existing=True,
        name="Intelligence Signal Ingestion (Every 15 min)",
    )
    scheduler.add_job(
        job_intelligence_correlation,
        IntervalTrigger(minutes=30),
        id="intelligence_correlation",
        replace_existing=True,
        name="Intelligence Correlation Engine (Every 30 min)",
    )
    scheduler.add_job(
        job_intelligence_hotspot_update,
        IntervalTrigger(hours=1),
        id="intelligence_hotspot_update",
        replace_existing=True,
        name="Intelligence Hotspot Update (Every Hour)",
    )
    scheduler.add_job(
        job_intelligence_brief,
        CronTrigger(hour=7, minute=30, timezone="Asia/Ho_Chi_Minh"),
        id="intelligence_daily_brief",
        replace_existing=True,
        name="Intelligence Daily Brief (7:30 VNT)",
    )
    scheduler.start()
    logger.info("[Scheduler] APScheduler started with Intelligence Platform v2 jobs.")

    # 2. Startup qualitative and quantitative orchestration in background
    async def run_startup_jobs():
        # A. On startup: sync today's market data if not yet done (runs in a thread pool to avoid blocking)
        def do_startup_sync():
            db = SessionLocal()
            try:
                today_row = db.query(PriceData).filter(PriceData.date == date.today()).first()
                brent_missing = not today_row or not today_row.price_brent
                if brent_missing:
                    logger.info("[Startup] Today's market data missing — triggering sync...")
                    from app.services.market_data_fetcher import sync_today_market_data
                    result = sync_today_market_data(db)
                    if result and result.get("values", {}).get("freight_index"):
                        from app.services.freight_route_service import sync_today_freight_rates
                        sync_today_freight_rates(db, result["values"]["freight_index"])
                else:
                    if today_row.freight_index:
                        from app.services.freight_route_service import sync_today_freight_rates
                        sync_today_freight_rates(db, today_row.freight_index)
            except Exception as e:
                logger.warning(f"[Startup] Market data/freight sync skipped: {e}")
            finally:
                db.close()

        try:
            logger.info("[Startup] Checking and syncing today's market data in background...")
            await asyncio.to_thread(do_startup_sync)
        except Exception as e:
            logger.error(f"[Startup] Market data sync task failed: {e}")

        # RSS Crawler will run on daily schedule (7:15 VNT), no need to block startup.
        pass
        
        # C. Warm up forecast cache
        await job_warm_forecast_cache()

    import asyncio
    asyncio.create_task(run_startup_jobs())
    logger.info("[Startup] Startup background jobs scheduled.")

    yield  # App is running immediately

    # --- Shutdown ---
    scheduler.shutdown(wait=False)
    logger.info("[Scheduler] APScheduler stopped.")


# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------

app = FastAPI(title=settings.PROJECT_NAME, lifespan=lifespan)

# Setup CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_origin_regex=r"https://.*\.trycloudflare\.com",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(data.router, prefix="/api/data", tags=["Data"])
app.include_router(document.router, prefix="/api/document", tags=["Document"])
app.include_router(forecast.router, prefix="/api/forecast", tags=["Forecast"])
app.include_router(chat.router, prefix="/api/chat", tags=["Chat"])
app.include_router(alerts.router, prefix="/api/alerts", tags=["Alerts"])
app.include_router(sap.router, prefix="/api/sap", tags=["SAP (Mock)"])
app.include_router(freight.router, prefix="/api/freight", tags=["Freight Routes (Mock)"])
app.include_router(ddp.router, prefix="/api/ddp", tags=["DDP Engine"])
app.include_router(hot_market.router, prefix="/api/hot-market", tags=["Hot Market"])
app.include_router(inventory.router, prefix="/api/inventory", tags=["Inventory Recommendation"])
app.include_router(arbitrage.router, prefix="/api/arbitrage", tags=["Arbitrage Engine"])
app.include_router(financing_cost.router, prefix="/api/financing-cost", tags=["Financing Cost"])
app.include_router(data_lake.router, prefix="/api/data-lake", tags=["Data Lake"])
app.include_router(intelligence.router, prefix="/api/intelligence", tags=["Intelligence Platform v2"])
app.include_router(v1.router, prefix="/api/v1", tags=["Stavian Intelligence Platform v3 (PP Resin Focus)"])


@app.get("/")
def read_root():
    return {"message": "Welcome to Stavian Price Predictor API"}
