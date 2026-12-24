"""Dialogs for Flight Bot"""

import logging

from PySide6.QtCore import QDate, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
)

import config
from ui.airport_options import populate_airport_combo
from ui.components_primitives import DateField, NoWheelComboBox, NoWheelSpinBox
from ui.dialogs_base import MAX_DATE_RANGE_DAYS, inherited_passenger_note
from ui.icons import refresh_icons, set_button_icon
from ui.styles import theme_for

logger = logging.getLogger(__name__)


class DateRangeDialog(QDialog):
    """날짜 범위 검색 다이얼로그"""

    search_requested = Signal(
        str, str, list, int, int, str
    )  # origin, dest, dates, return_offset, adults, cabin_class

    def __init__(self, parent=None, prefs=None):
        super().__init__(parent)
        self.prefs = prefs
        self.setWindowTitle("날짜 범위 검색")
        self.setMinimumSize(560, 380)
        self.setStyleSheet(theme_for(self))
        self._init_ui()
        refresh_icons(self)

    def _init_ui(self):
        layout = QVBoxLayout(self)

        layout.addWidget(QLabel("날짜 범위를 지정하여 가장 저렴한 날짜를 찾습니다."))

        type_layout = QHBoxLayout()
        type_layout.addWidget(QLabel("노선:"))
        self.rb_domestic = QRadioButton("국내선")
        self.rb_intl = QRadioButton("국제선")
        self.rb_intl.setChecked(True)
        self.flight_type_group = QButtonGroup(self)
        self.flight_type_group.addButton(self.rb_domestic)
        self.flight_type_group.addButton(self.rb_intl)
        self.flight_type_group.buttonClicked.connect(self._refresh_airport_combos)
        type_layout.addWidget(self.rb_domestic)
        type_layout.addWidget(self.rb_intl)
        type_layout.addStretch()
        layout.addLayout(type_layout)

        # Origin & Dest
        route_layout = QHBoxLayout()
        route_layout.addWidget(QLabel("출발지:"))
        self.cb_origin = NoWheelComboBox()
        route_layout.addWidget(self.cb_origin, 1)

        route_layout.addWidget(QLabel("→"))

        route_layout.addWidget(QLabel("도착지:"))
        self.cb_dest = NoWheelComboBox()
        route_layout.addWidget(self.cb_dest, 1)
        layout.addLayout(route_layout)

        # Date Range
        layout.addWidget(QLabel("검색 날짜 범위:"))
        date_layout = QHBoxLayout()

        date_layout.addWidget(QLabel("시작:"))
        self.date_start = DateField()
        self.date_start.setMinimumDate(QDate.currentDate())
        self.date_start.setDate(QDate.currentDate().addDays(7))
        date_layout.addWidget(self.date_start, 1)

        date_layout.addWidget(QLabel("종료:"))
        self.date_end = DateField()
        self.date_end.setMinimumDate(QDate.currentDate())
        self.date_end.setDate(QDate.currentDate().addDays(14))
        date_layout.addWidget(self.date_end, 1)
        layout.addLayout(date_layout)

        # Trip Duration
        dur_layout = QHBoxLayout()
        dur_layout.addWidget(QLabel("여행 기간:"))
        self.spin_duration = NoWheelSpinBox()
        self.spin_duration.setRange(0, 30)
        self.spin_duration.setValue(3)
        self.spin_duration.setSuffix("박")
        dur_layout.addWidget(self.spin_duration)
        dur_layout.addWidget(QLabel("(0 = 편도)"))
        dur_layout.addStretch()
        layout.addLayout(dur_layout)

        # Adults
        adult_layout = QHBoxLayout()
        adult_layout.addWidget(QLabel("성인:"))
        self.spin_adults = NoWheelSpinBox()
        self.spin_adults.setRange(1, 9)
        adult_layout.addWidget(self.spin_adults)
        adult_layout.addWidget(QLabel("좌석:"))
        self.cb_cabin_class = NoWheelComboBox()
        self.cb_cabin_class.addItem("이코노미", "ECONOMY")
        self.cb_cabin_class.addItem("비즈니스", "BUSINESS")
        self.cb_cabin_class.addItem("일등석", "FIRST")
        adult_layout.addWidget(self.cb_cabin_class)
        adult_layout.addStretch()
        layout.addLayout(adult_layout)

        # Note
        note = QLabel(
            f"날짜 범위가 넓을수록 검색 시간이 오래 걸립니다. (최대 {MAX_DATE_RANGE_DAYS}일)"
        )
        note.setObjectName("warning_note")
        layout.addWidget(note)
        pax_note = inherited_passenger_note(self.parent())
        if pax_note:
            pax_label = QLabel(pax_note)
            pax_label.setObjectName("subtitle")
            layout.addWidget(pax_label)

        layout.addStretch()

        # Actions
        action_layout = QHBoxLayout()
        action_layout.addStretch()
        btn_search = QPushButton("날짜 검색 시작")
        btn_search.setObjectName("primary_btn")
        set_button_icon(btn_search, "search")
        btn_search.clicked.connect(self._on_search)
        btn_cancel = QPushButton("취소")
        btn_cancel.clicked.connect(self.reject)
        action_layout.addWidget(btn_cancel)
        action_layout.addWidget(btn_search)
        layout.addLayout(action_layout)
        self._refresh_airport_combos()

    def _refresh_airport_combos(self):
        is_domestic = self.rb_domestic.isChecked()
        populate_airport_combo(
            self.cb_origin,
            self.prefs,
            is_domestic=is_domestic,
            include_presets=True,
            default_code="GMP" if is_domestic else "ICN",
        )
        populate_airport_combo(
            self.cb_dest,
            self.prefs,
            is_domestic=is_domestic,
            include_presets=True,
            default_code="CJU" if is_domestic else "NRT",
        )

    def _on_search(self):
        start = self.date_start.date()
        end = self.date_end.date()
        today = QDate.currentDate()
        origin = self.cb_origin.currentData()
        dest = self.cb_dest.currentData()
        duration = self.spin_duration.value()
        adults = self.spin_adults.value()
        cabin_class = self.cb_cabin_class.currentData() or "ECONOMY"

        if origin == dest:
            QMessageBox.warning(self, "입력 오류", "출발지와 도착지가 같습니다.")
            return

        if self.rb_domestic.isChecked() and (
            origin not in config.DOMESTIC_AIRPORT_CODES
            or dest not in config.DOMESTIC_AIRPORT_CODES
        ):
            QMessageBox.warning(
                self,
                "입력 오류",
                "국내선 모드에서는 국내 공항/도시 코드만 사용할 수 있습니다.",
            )
            return

        if start < today:
            QMessageBox.warning(self, "날짜 오류", "시작 날짜가 오늘보다 이전입니다.")
            return

        if end < start:
            QMessageBox.warning(
                self, "날짜 오류", "종료 날짜는 시작 날짜와 같거나 이후여야 합니다."
            )
            return

        if duration > 0:
            max_return = end.addDays(duration)
            if max_return < today:
                QMessageBox.warning(
                    self,
                    "날짜 오류",
                    "여행 기간을 포함한 귀국일이 오늘보다 이전입니다.",
                )
                return

        # Generate date list (start == end 허용)
        dates = []
        current = start
        while current <= end:
            dates.append(current.toString("yyyyMMdd"))
            current = current.addDays(1)

        if len(dates) > MAX_DATE_RANGE_DAYS:
            QMessageBox.warning(
                self,
                "날짜 범위 초과",
                f"날짜 범위 검색은 최대 {MAX_DATE_RANGE_DAYS}일까지 가능합니다.",
            )
            return

        if len(dates) > 14:
            reply = QMessageBox.question(
                self,
                "확인",
                f"{len(dates)}일을 검색합니다. 시간이 오래 걸릴 수 있습니다.\n계속하시겠습니까?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        self.search_requested.emit(origin, dest, dates, duration, adults, cabin_class)
        self.accept()
