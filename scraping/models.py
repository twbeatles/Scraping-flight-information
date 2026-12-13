"""Scraper data models."""

from dataclasses import asdict, dataclass
from typing import Any, Dict


def _coerce_int(value: Any, default: int = 0) -> int:
    """Best-effort int coercion for result fields from JSON/DB payloads."""
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        pass
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _coerce_float(value: Any, default: float = 0.0) -> float:
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _coerce_trip_flag(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    text = str(value or "").strip().lower()
    return text in {"1", "true", "yes", "y", "on"}


@dataclass
class FlightResult:
    """항공권 검색 결과."""

    airline: str
    price: int  # 총 가격 (왕복 합산)
    currency: str = "KRW"
    departure_time: str = ""
    arrival_time: str = ""
    duration: str = ""
    stops: int = 0
    flight_number: str = ""
    source: str = "Interpark"

    # 귀국편 정보 (왕복인 경우)
    return_departure_time: str = ""
    return_arrival_time: str = ""
    return_duration: str = ""
    return_stops: int = 0
    is_round_trip: bool = False

    # 국내선용: 가는편/오는편 가격 분리
    outbound_price: int = 0
    return_price: int = 0
    return_airline: str = ""
    benefit_price: int = 0
    benefit_label: str = ""

    # 공항 / 수하물 / 좌석 / 일정 메타 (API 확장 필드)
    departure_airport: str = ""
    arrival_airport: str = ""
    return_departure_airport: str = ""
    return_arrival_airport: str = ""
    baggage: str = ""
    return_baggage: str = ""
    seat_availability: int = 0
    arrival_day_offset: int = 0
    return_arrival_day_offset: int = 0
    recommendation_tag: str = ""

    confidence: float = 0.0
    extraction_source: str = ""

    def __post_init__(self) -> None:
        """Guarantee numeric/bool invariants for downstream formatting.

        Session files and DB rows can carry mistyped values; coerce once at
        construction so `effective_flight_price` and `:,` formatting never
        raise on a stored result.
        """
        self.price = _coerce_int(self.price)
        self.stops = _coerce_int(self.stops)
        self.outbound_price = _coerce_int(self.outbound_price)
        self.return_price = _coerce_int(self.return_price)
        self.return_stops = _coerce_int(self.return_stops)
        self.benefit_price = _coerce_int(self.benefit_price)
        self.seat_availability = _coerce_int(self.seat_availability)
        self.arrival_day_offset = _coerce_int(self.arrival_day_offset)
        self.return_arrival_day_offset = _coerce_int(
            self.return_arrival_day_offset
        )
        self.confidence = _coerce_float(self.confidence)
        self.is_round_trip = _coerce_trip_flag(self.is_round_trip)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def effective_flight_price(flight: FlightResult | Any) -> int:
    """비교·알림용 실질 가격. 혜택가가 있으면 기본가와 더 낮은 값을 사용한다."""

    if isinstance(flight, FlightResult):
        # `__post_init__`에서 이미 정수가 보장되므로 재강제를 건너뛴다.
        # 직접 대입으로 오염된 값에는 기존 강제 경로를 그대로 쓴다.
        price = (
            flight.price
            if type(flight.price) is int
            else _coerce_int(flight.price)
        )
        benefit = (
            flight.benefit_price
            if type(flight.benefit_price) is int
            else _coerce_int(flight.benefit_price)
        )
    else:
        price = _coerce_int(getattr(flight, "price", 0))
        benefit = _coerce_int(getattr(flight, "benefit_price", 0))
    if benefit > 0:
        if price > 0:
            return min(price, benefit)
        return benefit
    return price
