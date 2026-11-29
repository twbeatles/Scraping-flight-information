"""Search parameter normalization and route inference helpers."""

from datetime import datetime
from typing import Any, Dict

from core.airports import DOMESTIC_AIRPORT_CODES, _extract_airport_code

SEARCH_PARAMS_SCHEMA_VERSION = 2
VALID_CABIN_CLASSES = {"ECONOMY", "BUSINESS", "FIRST"}
MAX_TOTAL_PASSENGERS = 9


def _coerce_passenger_count(value: Any) -> int:
    try:
        return max(0, int(value or 0))
    except (TypeError, ValueError):
        return 0


def passenger_validation_error(
    adults: Any, child: Any = 0, infant: Any = 0
) -> str | None:
    """Return an error message for invalid passenger counts, else None.

    Single source of truth for the "infant <= adults" and "total <= 9"
    rules enforced by the search panel and the price-alert dialog.
    """

    adults_count = _coerce_passenger_count(adults)
    child_count = _coerce_passenger_count(child)
    infant_count = _coerce_passenger_count(infant)
    if infant_count > adults_count:
        return (
            "유아는 성인 1명당 1명까지 동반할 수 있습니다.\n"
            f"(성인 {adults_count}명, 유아 {infant_count}명)"
        )
    if adults_count + child_count + infant_count > MAX_TOTAL_PASSENGERS:
        return (
            f"한 번에 검색할 수 있는 인원은 최대 {MAX_TOTAL_PASSENGERS}명입니다.\n"
            f"(현재 {adults_count + child_count + infant_count}명)"
        )
    return None


def normalize_search_date(value: Any) -> str | None:
    text = str(value or "").strip()
    if not text:
        return None

    for fmt in ("%Y%m%d", "%Y-%m-%d", "%Y.%m.%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).strftime("%Y%m%d")
        except ValueError:
            continue
    return None


def _coerce_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"1", "true", "yes", "y", "on"}:
            return True
        if normalized in {"0", "false", "no", "n", "off"}:
            return False
    return default


def infer_is_domestic_route(origin: Any, dest: Any) -> bool:
    origin_code = _extract_airport_code(origin)
    dest_code = _extract_airport_code(dest)
    return origin_code in DOMESTIC_AIRPORT_CODES and dest_code in DOMESTIC_AIRPORT_CODES


def normalize_search_params(params: Dict[str, Any] | None) -> Dict[str, Any]:
    raw = params if isinstance(params, dict) else {}

    origin = _extract_airport_code(raw.get("origin", ""))
    dest = _extract_airport_code(raw.get("dest", raw.get("destination", "")))
    dep = normalize_search_date(
        raw.get("dep", raw.get("departure_date", raw.get("dep_date")))
    )
    ret = normalize_search_date(
        raw.get("ret", raw.get("return_date", raw.get("ret_date")))
    )

    try:
        adults = int(raw.get("adults", 1) or 1)
    except Exception:
        adults = 1
    adults = max(1, min(adults, 9))

    try:
        child = max(0, min(int(raw.get("child", 0) or 0), 9))
    except Exception:
        child = 0
    try:
        infant = max(0, min(int(raw.get("infant", 0) or 0), 9))
    except Exception:
        infant = 0

    cabin_class = str(
        raw.get("cabin_class", raw.get("cabin", "ECONOMY")) or "ECONOMY"
    ).upper()
    if cabin_class not in VALID_CABIN_CLASSES:
        cabin_class = "ECONOMY"

    inferred_domestic = infer_is_domestic_route(origin, dest)
    if "is_domestic" in raw and raw.get("is_domestic") is not None:
        is_domestic = _coerce_bool(raw.get("is_domestic"), inferred_domestic)
    else:
        is_domestic = inferred_domestic

    normalized = {
        "origin": origin,
        "dest": dest,
        "dep": dep or "",
        "ret": ret,
        "adults": adults,
        "child": child,
        "infant": infant,
        "cabin_class": cabin_class,
        "is_domestic": is_domestic,
    }
    timestamp = raw.get("timestamp")
    if timestamp:
        normalized["timestamp"] = str(timestamp)
    return normalized
