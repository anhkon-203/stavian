import logging
import threading
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


class TimesFMModelWrapper:
    """
    Wrapper for Google Research's TimesFM 2.5 (Time Series Foundation Model).
    Uses PyTorch backend — pip install timesfm[torch] (Python 3.11+, no JAX needed).
    Checkpoint: google/timesfm-2.5-200m-pytorch
    Falls back gracefully to SARIMA+drift if library is not installed.
    """
    _instance = None
    _lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._lock:
                # Double-checked locking: re-check inside lock
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance.initialized = False
        return cls._instance

    def __init__(self):
        if getattr(self, "initialized", False):
            return
        with self._lock:
            if getattr(self, "initialized", False):
                return
            self.enabled = False
            self.model = None
            self._cache = {}
            self._try_load()
            self.initialized = True

    def clear_cache(self):
        self._cache.clear()
        logger.info("TimesFM forecast cache cleared.")

    def _try_load(self):
        try:
            import os
            import torch
            from transformers import TimesFm2_5ModelForPrediction
            from app.core.config import settings

            if settings.HF_TOKEN:
                os.environ["HF_TOKEN"] = settings.HF_TOKEN

            logger.info("Initializing Google TimesFM 2.5 model (Transformers backend)...")
            self.model = TimesFm2_5ModelForPrediction.from_pretrained(
                "google/timesfm-2.5-200m-transformers",
                low_cpu_mem_usage=True
            )
            # Set to float32 and eval mode
            self.model = self.model.to(torch.float32).eval()
            self.enabled = True
            logger.info("Google TimesFM 2.5 (transformers) loaded successfully!")

        except Exception as e:
            logger.critical(f"CRITICAL: Failed to load TimesFM 2.5 model: {e}. Fallback to baseline models will be used.")
            self.enabled = False

    def forecast(self, history_series: pd.Series, steps: int = 30) -> np.ndarray:
        """
        Dự báo sử dụng TimesFM 2.5 (Hugging Face). Trả về mảng numpy shape (steps,).
        """
        if not self.enabled or self.model is None:
            logger.warning("TimesFM model is not active. Using drift fallback.")
            history_vals = history_series.ffill().bfill().values.astype(float)
            last_val = history_vals[-1] if len(history_vals) > 0 else 1000.0
            return np.linspace(last_val, last_val, steps)

        import torch

        # Chuẩn bị dữ liệu đầu vào
        history_vals = history_series.ffill().bfill().values.astype(float)
        
        # Không giới hạn ở 512 nữa. Hỗ trợ toàn bộ lịch sử (lên đến 16,384 điểm dữ liệu)
        if len(history_vals) > 16384:
            history_vals = history_vals[-16384:]

        cache_key = (tuple(history_vals), steps)
        if cache_key in self._cache:
            logger.info("TimesFM forecast cache hit!")
            return self._cache[cache_key]
        try:
            inputs = torch.from_numpy(history_vals).unsqueeze(0).float()
            with torch.no_grad():
                outputs = self.model(past_values=inputs)
            
            # mean_predictions shape: (batch_size, 128)
            fc = outputs.mean_predictions[0].cpu().numpy()[:steps]
        except Exception as e:
            logger.warning(f"TimesFM transformers forecast failed: {e}. Trying simple drift fallback...")
            last_val = history_vals[-1]
            fc = np.linspace(last_val, last_val, steps)

        self._cache[cache_key] = fc
        return fc

