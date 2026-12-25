"""Last-search snapshot save/restore operations."""

import logging
import sqlite3
from datetime import datetime
from typing import Any, Dict, List

import config
from scraper_v2 import FlightResult

logger = logging.getLogger(__name__)


LAST_SEARCH_SNAPSHOT_LIMIT = 2000


class LastSearchMixin:
    def save_last_search_results(
        self: Any, search_params: Dict[str, Any], results: List[Any]
    ):
        """마지막 검색 결과를 DB에 저장 (프로그램 재시작 시 복원용)"""
        normalized_params = config.normalize_search_params(search_params)
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # 기존 결과 삭제
            cursor.execute("DELETE FROM last_search_results")
            cursor.execute("DELETE FROM last_search_meta")

            # 메타데이터 저장
            cursor.execute(
                """
                INSERT OR REPLACE INTO last_search_meta 
                (id, origin, destination, departure_date, return_date, adults, child, infant, cabin_class, is_domestic, searched_at, result_count)
                VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    normalized_params.get("origin", ""),
                    normalized_params.get("dest", ""),
                    normalized_params.get("dep", ""),
                    normalized_params.get("ret"),
                    normalized_params.get("adults", 1),
                    normalized_params.get("child", 0),
                    normalized_params.get("infant", 0),
                    normalized_params.get("cabin_class", "ECONOMY"),
                    1 if normalized_params.get("is_domestic", False) else 0,
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    len(results),
                ),
            )

            # 결과 저장 (검색 상한 정책과 동일한 최대 건수 — 잘림은 로그에 남긴다)
            limit = LAST_SEARCH_SNAPSHOT_LIMIT
            actual_count = min(len(results), limit)
            if len(results) > limit:
                logger.info(
                    f"마지막 검색 결과 저장: {actual_count}/{len(results)}건 "
                    f"(상한 {limit}건)"
                )

            rows = [
                (
                    flight.airline,
                    flight.price,
                    flight.departure_time,
                    flight.arrival_time,
                    flight.stops,
                    flight.source,
                    getattr(flight, "return_departure_time", ""),
                    getattr(flight, "return_arrival_time", ""),
                    getattr(flight, "return_stops", 0),
                    1 if getattr(flight, "is_round_trip", False) else 0,
                    getattr(flight, "outbound_price", 0),
                    getattr(flight, "return_price", 0),
                    getattr(flight, "return_airline", ""),
                    getattr(flight, "benefit_price", 0),
                    getattr(flight, "benefit_label", ""),
                    float(getattr(flight, "confidence", 0.0) or 0.0),
                    getattr(flight, "extraction_source", ""),
                    getattr(flight, "duration", ""),
                    getattr(flight, "return_duration", ""),
                    getattr(flight, "flight_number", ""),
                    getattr(flight, "currency", "KRW"),
                    getattr(flight, "departure_airport", ""),
                    getattr(flight, "arrival_airport", ""),
                    getattr(flight, "return_departure_airport", ""),
                    getattr(flight, "return_arrival_airport", ""),
                    getattr(flight, "baggage", ""),
                    getattr(flight, "return_baggage", ""),
                    getattr(flight, "seat_availability", 0),
                    getattr(flight, "arrival_day_offset", 0),
                    getattr(flight, "return_arrival_day_offset", 0),
                    getattr(flight, "recommendation_tag", ""),
                )
                for flight in results[:limit]
            ]
            cursor.executemany(
                """
                INSERT INTO last_search_results
                (airline, price, departure_time, arrival_time, stops, source,
                 return_departure_time, return_arrival_time, return_stops,
                 is_round_trip, outbound_price, return_price, return_airline,
                 benefit_price, benefit_label, confidence, extraction_source,
                 duration, return_duration, flight_number, currency,
                 departure_airport, arrival_airport,
                 return_departure_airport, return_arrival_airport,
                 baggage, return_baggage, seat_availability,
                 arrival_day_offset, return_arrival_day_offset,
                 recommendation_tag)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )

            conn.commit()
            logger.info(f"마지막 검색 결과 저장: {actual_count}/{len(results)}건")

    def get_last_search_results(self: Any) -> tuple:
        """저장된 마지막 검색 결과 복원

        Returns:
            tuple: (search_params, results, searched_at, hours_ago)
        """
        # FlightResult import is now global

        with self._get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            # 메타데이터 조회
            cursor.execute("SELECT * FROM last_search_meta WHERE id = 1")
            meta_row = cursor.fetchone()

            if not meta_row:
                return {}, [], "", 0

            meta = dict(meta_row)
            search_params = config.normalize_search_params(
                {
                    "origin": meta.get("origin", ""),
                    "dest": meta.get("destination", ""),
                    "dep": meta.get("departure_date", ""),
                    "ret": meta.get("return_date"),
                    "adults": meta.get("adults", 1),
                    "child": meta.get("child", 0),
                    "infant": meta.get("infant", 0),
                    "cabin_class": meta.get("cabin_class", "ECONOMY"),
                    "is_domestic": bool(meta.get("is_domestic", 0)),
                }
            )
            searched_at = meta.get("searched_at", "")

            # 경과 시간 계산
            hours_ago = 0
            if searched_at:
                try:
                    search_time = datetime.strptime(searched_at, "%Y-%m-%d %H:%M:%S")
                    delta = datetime.now() - search_time
                    hours_ago = delta.total_seconds() / 3600
                except Exception:
                    pass

            # 결과 조회
            cursor.execute("SELECT * FROM last_search_results ORDER BY price ASC")
            rows = cursor.fetchall()

            results = []
            for row in rows:
                r = dict(row)
                flight = FlightResult(
                    airline=r.get("airline", ""),
                    price=r.get("price", 0),
                    departure_time=r.get("departure_time", ""),
                    arrival_time=r.get("arrival_time", ""),
                    stops=r.get("stops", 0),
                    source=r.get("source", "Cached"),
                    return_departure_time=r.get("return_departure_time", ""),
                    return_arrival_time=r.get("return_arrival_time", ""),
                    return_stops=r.get("return_stops", 0),
                    is_round_trip=bool(r.get("is_round_trip", 0)),
                    outbound_price=r.get("outbound_price", 0),
                    return_price=r.get("return_price", 0),
                    return_airline=r.get("return_airline", ""),
                    benefit_price=r.get("benefit_price", 0),
                    benefit_label=r.get("benefit_label", ""),
                    confidence=float(r.get("confidence", 0.0) or 0.0),
                    extraction_source=r.get("extraction_source", ""),
                    duration=r.get("duration", "") or "",
                    return_duration=r.get("return_duration", "") or "",
                    flight_number=r.get("flight_number", "") or "",
                    currency=r.get("currency", "KRW") or "KRW",
                    departure_airport=r.get("departure_airport", "") or "",
                    arrival_airport=r.get("arrival_airport", "") or "",
                    return_departure_airport=r.get("return_departure_airport", "")
                    or "",
                    return_arrival_airport=r.get("return_arrival_airport", "") or "",
                    baggage=r.get("baggage", "") or "",
                    return_baggage=r.get("return_baggage", "") or "",
                    seat_availability=r.get("seat_availability", 0) or 0,
                    arrival_day_offset=r.get("arrival_day_offset", 0) or 0,
                    return_arrival_day_offset=r.get("return_arrival_day_offset", 0)
                    or 0,
                    recommendation_tag=r.get("recommendation_tag", "") or "",
                )
                results.append(flight)

            return search_params, results, searched_at, hours_ago

    def clear_last_search_results(self: Any):
        """저장된 마지막 검색 결과 삭제"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM last_search_results")
            cursor.execute("DELETE FROM last_search_meta")
            conn.commit()


__all__ = ["LastSearchMixin"]
