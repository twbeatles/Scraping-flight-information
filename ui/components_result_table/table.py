"""Result table widget (SRP: widget lifecycle and row orchestration only).

Cell content, context menu, and export dialogs live in sibling modules.
"""

import logging

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QKeyEvent, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QTableWidget,
    QTableWidgetItem,
)

from ui.components_result_table import context_menu, export_view
from ui.components_result_table.formatting import (
    build_airline_item,
    build_airport_item,
    build_baggage_item,
    build_duration_item,
    build_empty_item,
    build_price_item,
    build_seats_item,
    build_stops_item,
    compute_effective_prices,
    create_palette,
    format_arrival_text,
)
from ui.components_result_table.table_config import (
    COL_AIRLINE,
    COL_AIRPORT,
    COL_ARR,
    COL_BAGGAGE,
    COL_DEP,
    COL_DURATION,
    COL_PRICE,
    COL_RET_ARR,
    COL_RET_DEP,
    COL_RET_STOPS,
    COL_SEATS,
    COL_SOURCE,
    COL_STOPS,
    COLUMN_LABELS,
    DEFAULT_ROW_HEIGHT,
    INITIAL_WIDTHS,
    MIN_SECTION_SIZE,
    PLACEHOLDER_ROW_HEIGHT,
    PLACEHOLDER_TEXT,
    STRETCH_COLUMN,
)
from ui.theme_tokens import tokens_for

logger = logging.getLogger(__name__)


class ResultTable(QTableWidget):
    favorite_requested = Signal(int)  # row index
    open_requested = Signal(int)  # row index

    def __init__(self):
        super().__init__()
        self.results_data = []  # Store flight results for access
        self._empty_message = PLACEHOLDER_TEXT
        self._palette = create_palette(tokens_for(self))

        self.setColumnCount(len(COLUMN_LABELS))
        self.setHorizontalHeaderLabels(COLUMN_LABELS)

        # 열 너비 설정: 내용에 맞게 자동 조절 + 마지막 열 스트레치
        header = self.horizontalHeader()
        if header is not None:
            header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        for idx, width in enumerate(INITIAL_WIDTHS):
            if idx == STRETCH_COLUMN:
                if header is not None:
                    header.setSectionResizeMode(idx, QHeaderView.ResizeMode.Stretch)
            else:
                self.setColumnWidth(idx, width)

        # 최소 너비 설정 (HiDPI 대응)
        if header is not None:
            header.setMinimumSectionSize(MIN_SECTION_SIZE)
            # 기본 정렬은 비교가 오름차순. 지정하지 않으면 Qt가 0번 열 기준으로 정렬한다.
            header.setSortIndicator(COL_PRICE, Qt.SortOrder.AscendingOrder)

        v_header = self.verticalHeader()
        if v_header is not None:
            v_header.setVisible(False)
            v_header.setDefaultSectionSize(DEFAULT_ROW_HEIGHT)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setAlternatingRowColors(True)
        # 줄바꿈을 끄지 않으면 "대한항공 + …"처럼 단어째 잘려 두 번째 항공사를 알 수 없다
        self.setWordWrap(False)
        self.setSortingEnabled(True)

        # Enable context menu
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

    def set_empty_message(self, message=None):
        """다음 빈 결과 렌더링에 쓸 안내 문구. None이면 기본 문구로 되돌린다."""
        self._empty_message = message or PLACEHOLDER_TEXT

    def update_data(self, results):
        # 대량 업데이트 최적화
        self.setUpdatesEnabled(False)
        self.setSortingEnabled(False)
        self.results_data = results
        # 테마와 부모 창은 생성 뒤에 정해지므로 그릴 때마다 색을 다시 고른다
        self._palette = create_palette(tokens_for(self))
        # 행 번호로 남은 선택이 다른 항공편을 가리키지 않게 한다
        self.clearSelection()
        self.setCurrentCell(-1, -1)

        # Handle empty results - show placeholder
        if not results:
            self.setRowCount(1)
            placeholder_item = QTableWidgetItem(self._empty_message)
            placeholder_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            placeholder_item.setForeground(self._palette["color_placeholder"])
            placeholder_item.setFont(self._palette["font_placeholder"])
            placeholder_item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.setSpan(0, 0, 1, self.columnCount())
            self.setItem(0, 0, placeholder_item)
            self.setRowHeight(0, PLACEHOLDER_ROW_HEIGHT)
            self.setSortingEnabled(False)
            self.setUpdatesEnabled(True)
            return

        # Clear any previous span
        self.clearSpans()
        self.setRowCount(len(results))
        # 빈 표 안내가 늘려 둔 첫 행 높이를 되돌린다
        self.setRowHeight(0, DEFAULT_ROW_HEIGHT)

        # Effective price (benefit-aware) for badge/color consistency with alerts.
        effective_prices, min_price = compute_effective_prices(results)

        for i, flight in enumerate(results):
            eff_price = effective_prices[i]
            self.setItem(i, COL_AIRLINE, build_airline_item(flight, i))
            self.setItem(
                i,
                COL_PRICE,
                build_price_item(flight, eff_price, min_price, self._palette),
            )

            # Outbound
            self._set_time_item(i, COL_DEP, flight.departure_time)
            arr_text = format_arrival_text(
                flight.arrival_time, getattr(flight, "arrival_day_offset", 0)
            )
            self._set_time_item(i, COL_ARR, arr_text)

            # Stops - highlight direct flights
            self.setItem(i, COL_STOPS, build_stops_item(flight.stops, self._palette))

            # Inbound
            if hasattr(flight, "is_round_trip") and flight.is_round_trip:
                self._set_time_item(i, COL_RET_DEP, flight.return_departure_time)
                ret_arr = format_arrival_text(
                    flight.return_arrival_time,
                    getattr(flight, "return_arrival_day_offset", 0),
                )
                self._set_time_item(i, COL_RET_ARR, ret_arr)
                self.setItem(
                    i,
                    COL_RET_STOPS,
                    build_stops_item(flight.return_stops, self._palette),
                )
            else:
                self.setItem(i, COL_RET_DEP, build_empty_item())
                self.setItem(i, COL_RET_ARR, build_empty_item())
                self.setItem(i, COL_RET_STOPS, build_empty_item())

            # Duration / airports / baggage / seats / source
            self.setItem(i, COL_DURATION, build_duration_item(flight))
            self.setItem(i, COL_AIRPORT, build_airport_item(flight))
            self.setItem(i, COL_BAGGAGE, build_baggage_item(flight))
            self.setItem(i, COL_SEATS, build_seats_item(flight))
            self.setItem(i, COL_SOURCE, QTableWidgetItem(flight.source))

            # 최저가 행 배경색 강조 (혜택 반영 비교가 기준)
            if eff_price == min_price:
                for col in range(self.columnCount()):
                    item = self.item(i, col)
                    if item:
                        item.setBackground(self._palette["highlight_color"])
                        item.setFont(self._palette["font_highlight"])

        self.setSortingEnabled(True)
        self.setUpdatesEnabled(True)  # 렌더링 다시 활성화

    def _set_time_item(self, row, col, text):
        item = QTableWidgetItem(text)
        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setItem(row, col, item)

    def refresh_theme(self):
        """테마가 바뀌면 셀 색을 새 토큰으로 다시 그린다."""
        header = self.horizontalHeader()
        column, order = header.sortIndicatorSection(), header.sortIndicatorOrder()
        self.update_data(self.results_data)
        if self.results_data:
            self.sortItems(column, order)

    def selected_flight_row(self) -> int:
        """선택된 항공편의 행 번호. 선택이 없거나 안내 문구 행이면 -1."""
        rows = self.selectionModel().selectedRows()
        if not rows or self.get_flight_at_row(rows[0].row()) is None:
            return -1
        return rows[0].row()

    def event(self, e: QEvent) -> bool:
        # 표에 포커스가 있을 때 Ctrl+C는 이 표가 먼저 처리한다
        if (
            e.type() == QEvent.Type.ShortcutOverride
            and isinstance(e, QKeyEvent)
            and e.matches(QKeySequence.StandardKey.Copy)
        ):
            e.accept()
            return True
        return super().event(e)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        row = self.selected_flight_row()
        if row >= 0:
            if event.matches(QKeySequence.StandardKey.Copy):
                self._copy_row_info(row)
                return
            if (
                event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
                and not event.modifiers() & Qt.KeyboardModifier.ControlModifier
            ):
                self.open_requested.emit(row)
                return
        super().keyPressEvent(event)

    def _show_context_menu(self, pos):
        context_menu.show_context_menu(self, pos)

    def _copy_row_info(self, row):
        context_menu.copy_row_info(self, row)

    def export_to_excel(self):
        export_view.export_to_excel(self)

    def export_to_csv(self):
        export_view.export_to_csv(self)

    def get_flight_at_row(self, row):
        """Get flight data for the given visual row"""
        if 0 <= row < len(self.results_data):
            # Account for sorting - get original index from item data
            item = self.item(row, 0)
            if item:
                orig_idx = item.data(Qt.ItemDataRole.UserRole + 1)
                if orig_idx is not None and 0 <= orig_idx < len(self.results_data):
                    return self.results_data[orig_idx]
        return None
