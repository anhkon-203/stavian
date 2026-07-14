"""
Schema cho EvidenceBundle — single source of truth cho FE render căn cứ định lượng.
Không breaking: tất cả field là optional (NotRequired), service nào chưa build vẫn OK.
"""
from typing import TypedDict, NotRequired, Optional, List, Dict, Any, Union


class EvidenceInput(TypedDict, total=False):
    """Một input đã dùng trong tính toán."""
    name: str              # "current_stock"
    value: Union[float, int, str, bool, None]
    unit: NotRequired[str] # "T", "USD/tấn", "USD/FEU", "%"
    source: str            # "sap.inventory_lot", "forecast.ensemble"
    source_id: NotRequired[Union[str, int]]
    timestamp: NotRequired[str]  # ISO 8601


class EvidenceThreshold(TypedDict, total=False):
    """Ngưỡng quyết định."""
    op: str          # ">=", "<=", "==", "in_range"
    value: Union[float, int, List[float]]
    met: bool


class EvidenceStep(TypedDict, total=False):
    """Một bước trong chuỗi tính toán."""
    label_vi: str
    label_en: str
    formula: str                    # "current_stock >= safety_stock_threshold"
    inputs: List[EvidenceInput]
    result: Union[float, int, str, bool, None]
    threshold: NotRequired[EvidenceThreshold]
    note: NotRequired[str]
    order: int


class EvidenceBundle(TypedDict, total=False):
    """Toàn bộ căn cứ cho 1 quyết định AI."""
    steps: List[EvidenceStep]
    summary_vi: str
    summary_en: str
    data_freshness: Dict[str, Any]   # {"oldest": ISO, "newest": ISO, "sources_count": N}
    data_gaps: NotRequired[List[str]]  # ["forecast_unavailable"]


def empty_bundle() -> Dict[str, Any]:
    """Bundle rỗng — dùng khi service không build được (backward compat)."""
    return {
        "steps": [],
        "summary_vi": "",
        "summary_en": "",
        "data_freshness": {"sources_count": 0},
    }
