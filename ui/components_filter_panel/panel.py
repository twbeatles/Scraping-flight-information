"""Filter panel widget (SRP: widget assembly and signal wiring only).

State defaults/snapshots and time-range validation live in `state.py`.
"""

import logging

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from ui.components_filter_panel.state import (
    STOPS_OPTIONS,
    UNLIMITED_STOPS,
    adjust_time_range,
    build_filter_dict,
    stops_limit_to_flags,
)
from ui.components_primitives import (
    MaxPriceSpinBox,
    NoWheelComboBox,
    NoWheelSpinBox,
)
from ui.icons import set_button_icon

logger = logging.getLogger(__name__)


class FilterPanel(QFrame):
    filter_changed = Signal(
        dict
    )  # {direct_only, include_layover, airline_category, max_stops}

    def __init__(self):
        super().__init__()
        self.setObjectName("card")

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 10, 16, 10)
        main_layout.setSpacing(8)

        # 첫 줄: 자주 쓰는 경유·항공사·가격
        row1 = QHBoxLayout()
        row1.setSpacing(8)

        self.cb_stops = NoWheelComboBox()
        self.cb_stops.setToolTip("허용할 최대 경유 횟수 (가는편·오는편 각각 적용)")
        for label, limit in STOPS_OPTIONS:
            self.cb_stops.addItem(label, limit)
        self.cb_stops.setMinimumWidth(120)
        self.cb_stops.currentIndexChanged.connect(self._emit_filter)
        self._add_field(row1, "경유", self.cb_stops)

        self.cb_airline_category = NoWheelComboBox()
        self.cb_airline_category.setToolTip(
            "저비용: 제주항공, 진에어 등\n일반: 대한항공, 아시아나 등"
        )
        self.cb_airline_category.addItem("전체", "ALL")
        self.cb_airline_category.addItem("저비용 (LCC)", "LCC")
        self.cb_airline_category.addItem("일반 (FSC)", "FSC")
        self.cb_airline_category.setMinimumWidth(130)
        self.cb_airline_category.currentIndexChanged.connect(self._emit_filter)
        self._add_field(row1, "항공사", self.cb_airline_category)

        self.spin_min_price = NoWheelSpinBox()
        self.spin_min_price.setRange(0, 9999)
        self.spin_min_price.setValue(0)
        self.spin_min_price.setSuffix("만")
        self.spin_min_price.setMinimumWidth(90)
        self.spin_min_price.setToolTip("최소 가격 (만원 단위, 혜택 반영 비교가 기준)")
        self.spin_min_price.valueChanged.connect(self._emit_filter)
        self.spin_max_price = MaxPriceSpinBox(9999)
        self.spin_max_price.setMinimumWidth(110)
        self.spin_max_price.setToolTip(
            "최대 가격 (만원 단위, 혜택 반영 비교가 기준)\n숫자를 입력하면 상한이 적용됩니다"
        )
        self.spin_max_price.valueChanged.connect(self._emit_filter)
        self._add_range(row1, "가격", self.spin_min_price, self.spin_max_price)
        row1.addStretch()
        main_layout.addLayout(row1)

        # 둘째 줄: 출발 시간대
        row2 = QHBoxLayout()
        row2.setSpacing(8)
        self.spin_start_time, self.spin_end_time = self._time_pair()
        self._add_range(row2, "가는편 출발", self.spin_start_time, self.spin_end_time)
        self.spin_ret_start, self.spin_ret_end = self._time_pair()
        self._add_range(row2, "오는편 출발", self.spin_ret_start, self.spin_ret_end)
        row2.addStretch()

        btn_reset = QPushButton("필터 초기화")
        btn_reset.setToolTip("모든 필터를 처음 상태로 되돌립니다")
        btn_reset.setObjectName("tool_btn")
        btn_reset.clicked.connect(self._reset_filters)
        set_button_icon(btn_reset, "reset")
        row2.addWidget(btn_reset)
        main_layout.addLayout(row2)

    def _time_pair(self):
        start = NoWheelSpinBox()
        start.setRange(0, 23)
        end = NoWheelSpinBox()
        end.setRange(1, 24)
        end.setValue(24)
        for spin in (start, end):
            spin.setSuffix("시")
            spin.setMinimumWidth(80)
            spin.valueChanged.connect(self._on_time_changed)
        return start, end

    @staticmethod
    def _add_field(row, text, widget):
        label = QLabel(text)
        label.setObjectName("filter_label")
        label.setBuddy(widget)
        widget.setAccessibleName(f"{text} 필터")
        row.addWidget(label)
        row.addWidget(widget)
        row.addSpacing(12)

    @staticmethod
    def _add_range(row, text, low, high):
        label = QLabel(text)
        label.setObjectName("filter_label")
        label.setBuddy(low)
        low.setAccessibleName(f"{text} 시작값")
        high.setAccessibleName(f"{text} 끝값")
        tilde = QLabel("~")
        tilde.setObjectName("filter_label")
        row.addWidget(label)
        row.addWidget(low)
        row.addWidget(tilde)
        row.addWidget(high)
        row.addSpacing(12)

    def _on_time_changed(self):
        """시간 변경 시 유효성 검사 후 시그널 발생

        무한 재귀 방지를 위해 값 변경 시 시그널을 일시적으로 차단합니다.
        """
        # 가는편
        start = self.spin_start_time.value()
        end = self.spin_end_time.value()
        fixed_start, fixed_end = adjust_time_range(
            start, end, sender_is_start=(self.sender() == self.spin_start_time)
        )
        if (fixed_start, fixed_end) != (start, end):
            self.spin_start_time.blockSignals(True)
            self.spin_end_time.blockSignals(True)
            self.spin_start_time.setValue(fixed_start)
            self.spin_end_time.setValue(fixed_end)
            self.spin_start_time.blockSignals(False)
            self.spin_end_time.blockSignals(False)

        # 오는편
        r_start = self.spin_ret_start.value()
        r_end = self.spin_ret_end.value()
        fixed_r_start, fixed_r_end = adjust_time_range(
            r_start, r_end, sender_is_start=(self.sender() == self.spin_ret_start)
        )
        if (fixed_r_start, fixed_r_end) != (r_start, r_end):
            self.spin_ret_start.blockSignals(True)
            self.spin_ret_end.blockSignals(True)
            self.spin_ret_start.setValue(fixed_r_start)
            self.spin_ret_end.setValue(fixed_r_end)
            self.spin_ret_start.blockSignals(False)
            self.spin_ret_end.blockSignals(False)

        self._emit_filter()

    def _emit_filter(self):
        filters = self.get_current_filters()
        self.filter_changed.emit(filters)

    def _reset_filters(self):
        """필터 초기화 - 시그널 차단으로 다중 emit 방지"""
        # 모든 필터 위젯의 시그널 차단
        widgets = [
            self.cb_stops,
            self.cb_airline_category,
            self.spin_start_time,
            self.spin_end_time,
            self.spin_ret_start,
            self.spin_ret_end,
            self.spin_min_price,
            self.spin_max_price,
        ]
        for w in widgets:
            w.blockSignals(True)

        # 값 초기화
        self.cb_stops.setCurrentIndex(0)  # 전체
        self.cb_airline_category.setCurrentIndex(0)  # ALL
        self.spin_start_time.setValue(0)
        self.spin_end_time.setValue(24)
        self.spin_ret_start.setValue(0)
        self.spin_ret_end.setValue(24)
        self.spin_min_price.setValue(0)
        self.spin_max_price.setValue(9999)

        # 시그널 재활성화
        for w in widgets:
            w.blockSignals(False)

        # 마지막에 한 번만 emit
        self._emit_filter()

    def set_departure_time_range(self, start: int, end: int) -> None:
        """가는편 출발 시간대를 시그널 없이 설정한다 (설정의 선호 시간 초기화용)."""
        start = max(0, min(int(start), 23))
        end = max(start + 1, min(int(end), 24))
        for spin, value in ((self.spin_start_time, start), (self.spin_end_time, end)):
            spin.blockSignals(True)
            spin.setValue(value)
            spin.blockSignals(False)

    def get_current_filters(self):
        stops_data = self.cb_stops.currentData()
        max_stops = UNLIMITED_STOPS if stops_data is None else int(stops_data)
        direct_only, include_layover = stops_limit_to_flags(max_stops)
        return build_filter_dict(
            direct_only=direct_only,
            include_layover=include_layover,
            airline_category=self.cb_airline_category.currentData(),
            max_stops=max_stops,
            start_time=self.spin_start_time.value(),
            end_time=self.spin_end_time.value(),
            ret_start_time=self.spin_ret_start.value(),
            ret_end_time=self.spin_ret_end.value(),
            min_price_manwon=self.spin_min_price.value(),
            max_price_manwon=self.spin_max_price.value(),
        )
