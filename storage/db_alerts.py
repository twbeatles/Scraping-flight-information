"""Price alert operations for FlightDatabase."""

import logging
import sqlite3
from datetime import datetime
from typing import Any, Dict, List

import config
from storage.models import (
    PriceAlert,
)

logger = logging.getLogger(__name__)


class AlertsMixin:
    def add_price_alert(
        self: Any,
        origin: str,
        dest: str,
        dep_date: str,
        return_date: str | None,
        target_price: int,
        cabin_class: str = "ECONOMY",
        adults: int = 1,
        child: int = 0,
        infant: int = 0,
    ) -> int:
        """가격 알림 추가"""
        normalized_params = config.normalize_search_params(
            {
                "origin": origin,
                "dest": dest,
                "dep": dep_date,
                "ret": return_date,
                "adults": adults,
                "child": child,
                "infant": infant,
                "cabin_class": cabin_class,
            }
        )
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO price_alerts
                (origin, destination, departure_date, return_date, target_price, cabin_class, adults, child, infant, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    normalized_params.get("origin", ""),
                    normalized_params.get("dest", ""),
                    normalized_params.get("dep", ""),
                    normalized_params.get("ret"),
                    target_price,
                    normalized_params.get("cabin_class", "ECONOMY"),
                    normalized_params.get("adults", 1),
                    normalized_params.get("child", 0),
                    normalized_params.get("infant", 0),
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )
            conn.commit()
            return cursor.lastrowid

    def get_active_alerts(self: Any) -> List[PriceAlert]:
        """활성화된 가격 알림 조회"""
        with self._get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM price_alerts 
                WHERE is_active = 1 AND triggered = 0
                ORDER BY created_at DESC
            """)
            rows = cursor.fetchall()
            return [PriceAlert(**dict(row)) for row in rows]

    def get_all_alerts(self: Any) -> List[PriceAlert]:
        """모든 가격 알림 조회"""
        with self._get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM price_alerts ORDER BY created_at DESC")
            rows = cursor.fetchall()
            return [PriceAlert(**dict(row)) for row in rows]

    def get_alert_check_summary(self: Any) -> Dict[str, Any]:
        """자동 가격 알림 점검 상태 요약."""
        alerts = self.get_all_alerts()
        active = [alert for alert in alerts if alert.is_active and not alert.triggered]
        checked = [alert for alert in alerts if alert.last_checked]
        failed = [alert for alert in alerts if getattr(alert, "last_error", "")]
        latest_checked = max((str(alert.last_checked) for alert in checked), default="")
        latest_error = ""
        if failed:
            failed.sort(
                key=lambda alert: str(alert.last_checked or alert.created_at or ""),
                reverse=True,
            )
            latest = failed[0]
            latest_error = f"{latest.origin}->{latest.destination}: {latest.last_error}"
        return {
            "total_count": len(alerts),
            "active_count": len(active),
            "last_checked": latest_checked,
            "last_error": latest_error,
        }

    def update_alert_check(
        self: Any,
        alert_id: int,
        current_price: int | None,
        last_error: str = "",
    ) -> bool:
        """알림 마지막 체크 시간 및 가격 업데이트"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            checked_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            if current_price is None:
                cursor.execute(
                    """
                    UPDATE price_alerts
                    SET last_checked = ?, last_error = ?
                    WHERE id = ?
                    """,
                    (checked_at, last_error or "", alert_id),
                )
            else:
                cursor.execute(
                    """
                    UPDATE price_alerts
                    SET last_checked = ?, last_price = ?, last_error = ?
                    WHERE id = ?
                    """,
                    (checked_at, current_price, last_error or "", alert_id),
                )
            conn.commit()
            return cursor.rowcount > 0

    def mark_alert_triggered(self: Any, alert_id: int) -> bool:
        """알림 발동 상태로 표시"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                UPDATE price_alerts 
                SET triggered = 1, is_active = 0, last_error = ''
                WHERE id = ?
            """,
                (alert_id,),
            )
            conn.commit()
            return cursor.rowcount > 0

    def delete_alert(self: Any, alert_id: int) -> bool:
        """가격 알림 삭제"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM price_alerts WHERE id = ?", (alert_id,))
            conn.commit()
            return cursor.rowcount > 0

    def toggle_alert_active(self: Any, alert_id: int, is_active: bool) -> bool:
        """가격 알림 활성화/비활성화"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                UPDATE price_alerts SET is_active = ? WHERE id = ?
            """,
                (1 if is_active else 0, alert_id),
            )
            conn.commit()
            return cursor.rowcount > 0

    # ===== 마지막 검색 결과 저장/복원 =====


__all__ = ["AlertsMixin"]
