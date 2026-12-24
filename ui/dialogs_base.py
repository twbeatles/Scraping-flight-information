"""Dialogs for Flight Bot"""

import logging
from typing import Any, Optional

from PySide6.QtCore import QDate
from PySide6.QtWidgets import QMessageBox

try:
    import openpyxl

    HAS_OPENPYXL = True
except ImportError:
    openpyxl = None
    HAS_OPENPYXL = False


logger = logging.getLogger(__name__)

MAX_MULTI_DESTINATIONS = 5
MAX_DATE_RANGE_DAYS = 30


def _validate_route_and_dates(
    parent, origin: str, dest: str, dep_date: QDate, ret_date: Optional[QDate] = None
) -> bool:
    """공통 노선/날짜 검증"""
    if origin == dest:
        QMessageBox.warning(parent, "입력 오류", "출발지와 도착지가 같습니다.")
        return False

    today = QDate.currentDate()
    if dep_date < today:
        QMessageBox.warning(parent, "날짜 오류", "출발일이 오늘보다 이전입니다.")
        return False

    if ret_date is not None and ret_date < dep_date:
        QMessageBox.warning(parent, "날짜 오류", "귀국일이 출발일보다 이전입니다.")
        return False

    return True


def inherited_passenger_note(parent: Any) -> str:
    """고급 검색이 메인 화면의 소아·유아 인원을 함께 쓴다는 안내. 없으면 빈 문자열."""

    panel = getattr(parent, "search_panel", None)
    if panel is None or not hasattr(panel, "spin_child"):
        return ""
    child, infant = panel.spin_child.value(), panel.spin_infant.value()
    if not child and not infant:
        return ""
    return f"메인 화면에서 고른 소아 {child}명, 유아 {infant}명도 함께 검색합니다."


# --- Calendar View Dialog ---
