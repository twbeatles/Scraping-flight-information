"""Dialogs for Flight Bot"""

import logging
from datetime import datetime
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

import config
from scraping.models import effective_flight_price
from ui.styles import theme_for
from ui.theme_tokens import tokens_for

logger = logging.getLogger(__name__)


def cheapest_flight(flights: list[Any]) -> Any:
    """비교가(혜택 반영)가 가장 낮은 항공편. 가격 미확인(0)은 뒤로 보낸다."""

    return min(
        flights, key=lambda f: effective_flight_price(f) or float("inf"), default=None
    )


def _lowest(flights: list[Any]) -> int:
    best = cheapest_flight(flights)
    return effective_flight_price(best) if best is not None else 0


def _mark_best(item: QTableWidgetItem, widget: Any) -> None:
    item.setForeground(QColor(tokens_for(widget)["success"]))
    font = item.font()
    font.setBold(True)
    item.setFont(font)


def _prepare_table(table: QTableWidget) -> None:
    table.setAlternatingRowColors(True)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    vertical = table.verticalHeader()
    if vertical is not None:
        vertical.setVisible(False)


class MultiDestResultDialog(QDialog):
    """다중 목적지 검색 결과 비교 다이얼로그"""

    def __init__(self, results: dict, parent=None):
        super().__init__(parent)
        self.results = results  # {dest: [FlightResult]}
        self.setWindowTitle("다중 목적지 비교 결과")
        self.setMinimumSize(700, 500)
        self.setStyleSheet(theme_for(self))
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        # Summary Table
        summary_label = QLabel("목적지별 최저가 (혜택 반영)")
        summary_label.setObjectName("section_title")
        layout.addWidget(summary_label)

        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(
            ["목적지", "최저가", "항공사", "출발시간", "결과 수"]
        )
        header = self.table.horizontalHeader()
        if header is not None:
            header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        _prepare_table(self.table)

        # Sort by lowest price
        sorted_results = sorted(
            self.results.items(),
            key=lambda x: _lowest(x[1]) or float("inf"),
        )

        self.table.setRowCount(len(sorted_results))

        for i, (dest, flights) in enumerate(sorted_results):
            dest_name = config.AIRPORTS.get(dest, dest)
            self.table.setItem(i, 0, QTableWidgetItem(f"{dest} ({dest_name})"))

            if flights:
                best = cheapest_flight(flights)
                price_item = QTableWidgetItem(f"{_lowest(flights):,}원")
                if i == 0:
                    _mark_best(price_item, self)
                self.table.setItem(i, 1, price_item)
                self.table.setItem(i, 2, QTableWidgetItem(best.airline))
                self.table.setItem(i, 3, QTableWidgetItem(best.departure_time))
                self.table.setItem(i, 4, QTableWidgetItem(str(len(flights))))
            else:
                self.table.setItem(i, 1, QTableWidgetItem("결과 없음"))
                self.table.setItem(i, 2, QTableWidgetItem("-"))
                self.table.setItem(i, 3, QTableWidgetItem("-"))
                self.table.setItem(i, 4, QTableWidgetItem("0"))

        layout.addWidget(self.table)

        # Best recommendation
        if sorted_results and sorted_results[0][1]:
            best_dest = sorted_results[0][0]
            best_price = _lowest(sorted_results[0][1])
            rec_label = QLabel(
                f"가장 싼 목적지: {config.AIRPORTS.get(best_dest, best_dest)} ({best_dest}) {best_price:,}원"
            )
            rec_label.setObjectName("recommendation")
            layout.addWidget(rec_label)

        # Close button
        btn_close = QPushButton("닫기")
        btn_close.clicked.connect(self.accept)
        layout.addWidget(btn_close, 0, Qt.AlignmentFlag.AlignRight)


class DateRangeResultDialog(QDialog):
    """날짜 범위 검색 결과 다이얼로그"""

    def __init__(self, results: dict, parent=None):
        super().__init__(parent)
        self.results = results  # {date: (price, airline)}
        self.setWindowTitle("날짜별 최저가 결과")
        self.setMinimumSize(600, 500)
        self.setStyleSheet(theme_for(self))
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        summary_label = QLabel("날짜별 최저가")
        summary_label.setObjectName("section_title")
        layout.addWidget(summary_label)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["날짜", "요일", "최저가", "항공사"])
        header = self.table.horizontalHeader()
        if header is not None:
            header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        _prepare_table(self.table)

        sorted_dates = sorted(self.results.items(), key=lambda x: x[0])
        self.table.setRowCount(len(sorted_dates))

        min_price = min((p for p, a in self.results.values() if p > 0), default=0)

        weekdays = ["월", "화", "수", "목", "금", "토", "일"]

        for i, (date, (price, airline)) in enumerate(sorted_dates):
            # Format date
            try:
                dt = datetime.strptime(date, "%Y%m%d")
                date_str = dt.strftime("%Y-%m-%d")
                weekday = weekdays[dt.weekday()]
            except Exception:
                date_str = date
                weekday = "-"

            self.table.setItem(i, 0, QTableWidgetItem(date_str))
            self.table.setItem(i, 1, QTableWidgetItem(weekday))

            if price > 0:
                price_item = QTableWidgetItem(f"{price:,}원")
                if price == min_price:
                    _mark_best(price_item, self)
                self.table.setItem(i, 2, price_item)
                self.table.setItem(i, 3, QTableWidgetItem(airline))
            else:
                self.table.setItem(i, 2, QTableWidgetItem("결과 없음"))
                self.table.setItem(i, 3, QTableWidgetItem("-"))

        layout.addWidget(self.table)

        # Best date
        valid_results = [(d, p, a) for d, (p, a) in self.results.items() if p > 0]
        if valid_results:
            best = min(valid_results, key=lambda x: x[1])
            try:
                best_dt = datetime.strptime(best[0], "%Y%m%d")
                best_str = f"{best_dt:%Y-%m-%d} ({weekdays[best_dt.weekday()]})"
            except Exception as e:
                logger.debug(f"Date format error: {e}")
                best_str = best[0]
            rec_label = QLabel(f"가장 싼 날: {best_str} {best[1]:,}원 ({best[2]})")
            rec_label.setObjectName("recommendation")
            layout.addWidget(rec_label)

        btn_close = QPushButton("닫기")
        btn_close.clicked.connect(self.accept)
        layout.addWidget(btn_close, 0, Qt.AlignmentFlag.AlignRight)
