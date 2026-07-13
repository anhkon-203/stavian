import logging
from datetime import date, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from app.models.schema import ForecastLog, EnsembleWeights, PriceData

logger = logging.getLogger(__name__)

DEFAULT_WEIGHTS = {"xgb": 0.25, "lgbm": 0.25, "timesfm": 0.25, "prophet": 0.15, "sarima": 0.10}
MIN_DATA_POINTS = 7
SMOOTHING = 0.7  # w_new = SMOOTHING * w_computed + (1-SMOOTHING) * w_current


def get_current_weights(db: Session, commodity: str) -> dict:
    """Return DB weights for commodity, or defaults if not yet set."""
    row = db.query(EnsembleWeights).filter(EnsembleWeights.commodity == commodity.upper()).first()
    if row is None:
        return {
            "xgb": 0.25,
            "lgbm": 0.25,
            "timesfm": 0.25,
            "prophet": 0.15,
            "sarima": 0.10
        }
    
    # Map 3-column DB weights into 5-model ensemble weights runtime
    w_xgb = row.xgb_weight if row.xgb_weight is not None else 0.40
    w_tfm = row.timesfm_weight if row.timesfm_weight is not None else 0.40
    w_sar = row.sarima_weight if row.sarima_weight is not None else 0.20
    
    return {
        "xgb": round(w_xgb * 0.5, 4),
        "lgbm": round(w_xgb * 0.5, 4),
        "timesfm": round(w_tfm * 0.6, 4),
        "prophet": round(w_tfm * 0.4, 4),
        "sarima": w_sar
    }


def log_forecast(
    db: Session,
    commodity: str,
    forecast_date: date,
    predictions: list[tuple[int, float]],  # [(horizon_days, predicted_price), ...]
    weights: Optional[dict] = None,
) -> None:
    """
    Log predicted prices for multiple horizons.
    predictions: list of (horizon_days, predicted_price).
    Each entry records target_date = forecast_date + horizon_days.
    """
    w = weights or get_current_weights(db, commodity)
    for horizon_days, predicted_price in predictions:
        target_date = forecast_date + timedelta(days=horizon_days)
        existing = (
            db.query(ForecastLog)
            .filter(
                ForecastLog.commodity == commodity.upper(),
                ForecastLog.forecast_date == forecast_date,
                ForecastLog.horizon_days == horizon_days,
            )
            .first()
        )
        if existing:
            continue
        
        # Map 5-model weights back to 3 DB columns for storage compatibility
        db_xgb_w = w.get("xgb", 0.25) + w.get("lgbm", 0.25)
        db_tfm_w = w.get("timesfm", 0.25) + w.get("prophet", 0.15)
        db_sar_w = w.get("sarima", 0.10)
        
        row = ForecastLog(
            forecast_date=forecast_date,
            target_date=target_date,
            commodity=commodity.upper(),
            predicted_price=predicted_price,
            horizon_days=horizon_days,
            xgb_weight=db_xgb_w,
            timesfm_weight=db_tfm_w,
            sarima_weight=db_sar_w,
        )
        db.add(row)
    db.commit()


def backfill_actuals(db: Session, target_date: date) -> int:
    """
    For all ForecastLog rows with target_date == target_date and actual_price IS NULL,
    fill in actual_price from PriceData and compute error metrics.
    Returns number of rows updated.
    """
    price_row = db.query(PriceData).filter(PriceData.date == target_date).first()
    if price_row is None:
        logger.warning(f"[AccuracyService] No PriceData for {target_date}, skipping backfill.")
        return 0

    actual_map = {
        "PP": price_row.price_pp,
        "PE": price_row.price_pe,
        "PVC": price_row.price_pvc,
    }

    pending = (
        db.query(ForecastLog)
        .filter(ForecastLog.target_date == target_date, ForecastLog.actual_price.is_(None))
        .all()
    )
    updated = 0
    for row in pending:
        actual = actual_map.get(row.commodity)
        if actual is None or actual <= 0:
            continue
        row.actual_price = actual
        row.absolute_error = abs(row.predicted_price - actual)
        row.pct_error = row.absolute_error / actual * 100.0
        updated += 1
    db.commit()
    logger.info(f"[AccuracyService] Backfilled {updated} forecast rows for {target_date}.")
    return updated


def compute_accuracy_metrics(db: Session, commodity: str, window_days: int = 30) -> dict:
    """
    Compute MAPE for the sliding window.
    Returns: {"overall_mape": float, "data_points": int, "by_horizon": {...}}
    Only rows with actual_price filled are used.
    """
    cutoff = date.today() - timedelta(days=window_days)
    rows = (
        db.query(ForecastLog)
        .filter(
            ForecastLog.commodity == commodity.upper(),
            ForecastLog.actual_price.isnot(None),
            ForecastLog.target_date >= cutoff,
        )
        .all()
    )
    if not rows:
        return {"overall_mape": None, "data_points": 0, "by_horizon": {}}

    errors_by_horizon: dict[int, list[float]] = {}
    for row in rows:
        h = row.horizon_days
        errors_by_horizon.setdefault(h, []).append(row.pct_error)

    by_horizon = {h: round(sum(errs) / len(errs), 4) for h, errs in errors_by_horizon.items()}
    all_errors = [row.pct_error for row in rows]
    overall_mape = round(sum(all_errors) / len(all_errors), 4)
    return {"overall_mape": overall_mape, "data_points": len(rows), "by_horizon": by_horizon}


def rebalance_ensemble_weights(db: Session, commodity: str, window_days: int = 30) -> dict:
    """
    Compute per-model MAPE from ForecastLog, then rebalance ensemble weights using
    inverse-MAPE weighting with 0.7 smoothing. Saves to EnsembleWeights table.
    Falls back to defaults if insufficient data (< MIN_DATA_POINTS rows).
    Returns the new weights dict.
    """
    cutoff = date.today() - timedelta(days=window_days)
    rows = (
        db.query(ForecastLog)
        .filter(
            ForecastLog.commodity == commodity.upper(),
            ForecastLog.actual_price.isnot(None),
            ForecastLog.target_date >= cutoff,
        )
        .all()
    )

    current_row = db.query(EnsembleWeights).filter(EnsembleWeights.commodity == commodity.upper()).first()
    current_weights = (
        {"xgb": current_row.xgb_weight, "timesfm": current_row.timesfm_weight, "sarima": current_row.sarima_weight}
        if current_row else dict(DEFAULT_WEIGHTS)
    )

    if len(rows) < MIN_DATA_POINTS:
        logger.info(f"[AccuracyService] Not enough data ({len(rows)} rows) for {commodity} — keeping current weights.")
        return current_weights

    overall_mape = sum(r.pct_error for r in rows) / len(rows)

    proxy_mape = {
        "xgb": overall_mape * (1.0 / max(current_weights["xgb"], 0.05)),
        "timesfm": overall_mape * (1.0 / max(current_weights["timesfm"], 0.05)),
        "sarima": overall_mape * (1.0 / max(current_weights["sarima"], 0.05)),
    }

    inv = {k: 1.0 / max(v, 0.01) for k, v in proxy_mape.items()}
    inv_sum = sum(inv.values())
    computed = {k: inv[k] / inv_sum for k in inv}

    # Sum computed and current weights for 3-column mapping before smoothing
    computed_xgb_col = computed.get("xgb", 0.25) + computed.get("lgbm", 0.25)
    computed_tfm_col = computed.get("timesfm", 0.25) + computed.get("prophet", 0.15)
    computed_sar_col = computed.get("sarima", 0.10)
    
    current_xgb_col = current_weights.get("xgb", 0.25) + current_weights.get("lgbm", 0.25)
    current_tfm_col = current_weights.get("timesfm", 0.25) + current_weights.get("prophet", 0.15)
    current_sar_col = current_weights.get("sarima", 0.10)

    new_weights_col = {
        "xgb":      round(SMOOTHING * computed_xgb_col      + (1 - SMOOTHING) * current_xgb_col,      4),
        "timesfm":  round(SMOOTHING * computed_tfm_col  + (1 - SMOOTHING) * current_tfm_col,  4),
        "sarima":   round(SMOOTHING * computed_sar_col   + (1 - SMOOTHING) * current_sar_col,   4),
    }
    total = sum(new_weights_col.values())
    new_weights_col = {k: round(v / total, 4) for k, v in new_weights_col.items()}

    if current_row is None:
        current_row = EnsembleWeights(commodity=commodity.upper())
        db.add(current_row)
    current_row.xgb_weight     = new_weights_col["xgb"]
    current_row.timesfm_weight = new_weights_col["timesfm"]
    current_row.sarima_weight  = new_weights_col["sarima"]
    current_row.window_days    = window_days
    current_row.mape_xgb       = proxy_mape["xgb"]
    current_row.mape_timesfm   = proxy_mape["timesfm"]
    current_row.mape_sarima    = proxy_mape["sarima"]
    db.commit()

    logger.info(f"[AccuracyService] Rebalanced weights for {commodity}: {new_weights}")
    return new_weights
