"""Price history and search log operations."""

import logging
import sqlite3
from datetime import datetime, timedelta
from typing import Any, Dict, List

from storage.models import (
    PriceHistoryItem,
)

logger = logging.getLogger(__name__)


class HistoryLogsMixin:
    def add_price_history(
        self: Any,
        origin: str,
        dest: str,
        dep_date: str,
        price: int,
        airline: str | None = None,
    ):
        """가격 히스토리 추가"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO price_history 
                (origin, destination, departure_date, airline, price, recorded_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """,
                (
                    origin,
                    dest,
                    dep_date,
                    airline,
                    price,
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )
            conn.commit()

    def add_price_history_batch(
        self: Any, origin: str, dest: str, dep_date: str, results: List[Any]
    ):
        """Store the cheapest valid result from dict or FlightResult-like rows."""
        if not results:
            return

        min_price: int | None = None
        min_airline: str | None = None

        for item in results:
            if isinstance(item, dict):
                price = item.get("price")
                airline = item.get("airline")
            else:
                price = getattr(item, "price", None)
                airline = getattr(item, "airline", None)

            if price is None:
                continue

            try:
                price_int = int(price)
            except (TypeError, ValueError):
                continue

            if price_int <= 0:
                continue

            if min_price is None or price_int < min_price:
                min_price = price_int
                min_airline = str(airline) if airline is not None else None

        if min_price is None:
            return

        self.add_price_history(origin, dest, dep_date, min_price, min_airline)

    def get_price_history(
        self: Any, origin: str, dest: str, days: int = 30
    ) -> List[PriceHistoryItem]:
        """노선별 가격 히스토리 조회"""
        cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")

        with self._get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT * FROM price_history 
                WHERE origin = ? AND destination = ? AND recorded_at >= ?
                ORDER BY recorded_at ASC
            """,
                (origin, dest, cutoff),
            )
            rows = cursor.fetchall()
            return [PriceHistoryItem(**dict(row)) for row in rows]

    def get_price_trend(
        self: Any, origin: str, dest: str, dep_date: str | None = None
    ) -> Dict[str, Any]:
        """가격 변동 추이 분석"""
        history = self.get_price_history(origin, dest, days=30)

        if not history:
            return {"trend": "unknown", "change": 0, "data": []}

        prices = [h.price for h in history]

        # 최근 vs 이전 비교
        if len(prices) >= 2:
            recent = prices[-1]
            prev = prices[-2]
            change = recent - prev
            trend = "up" if change > 0 else ("down" if change < 0 else "stable")
        else:
            change = 0
            trend = "stable"

        return {
            "trend": trend,
            "change": change,
            "min": min(prices),
            "max": max(prices),
            "avg": sum(prices) // len(prices),
            "current": prices[-1] if prices else 0,
            "data": [(h.recorded_at, h.price) for h in history],
        }

    # ===== 검색 로그 =====
    def log_search(
        self: Any,
        origin: str,
        dest: str,
        dep_date: str,
        return_date: str | None = None,
        adults: int = 1,
        result_count: int = 0,
        min_price: int | None = None,
    ):
        """검색 로그 저장"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO search_logs 
                (origin, destination, departure_date, return_date, adults, 
                 result_count, min_price, searched_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    origin,
                    dest,
                    dep_date,
                    return_date,
                    adults,
                    result_count,
                    min_price,
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )
            conn.commit()

    def get_popular_routes(self: Any, limit: int = 10) -> List[Dict[str, Any]]:
        """인기 노선 조회 (검색 빈도 기준)"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT origin, destination, COUNT(*) as count,
                       AVG(min_price) as avg_price
                FROM search_logs
                GROUP BY origin, destination
                ORDER BY count DESC
                LIMIT ?
            """,
                (limit,),
            )
            rows = cursor.fetchall()
            return [
                {"origin": r[0], "destination": r[1], "count": r[2], "avg_price": r[3]}
                for r in rows
            ]

    # ===== 유틸리티 =====
    def get_stats(self: Any) -> Dict[str, int]:
        """데이터베이스 통계"""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("SELECT COUNT(*) FROM favorites")
            fav_count = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM price_history")
            history_count = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM search_logs")
            log_count = cursor.fetchone()[0]

            return {
                "favorites": fav_count,
                "price_history": history_count,
                "search_logs": log_count,
            }


__all__ = ["HistoryLogsMixin"]
