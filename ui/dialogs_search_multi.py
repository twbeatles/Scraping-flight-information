"""Dialogs for Flight Bot"""

import logging

from PySide6.QtCore import QDate, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

import config
from ui.airport_options import get_airport_options, populate_airport_combo
from ui.components_primitives import DateField, NoWheelComboBox, NoWheelSpinBox
from ui.dialogs_base import (
    MAX_MULTI_DESTINATIONS,
    _validate_route_and_dates,
    inherited_passenger_note,
)
from ui.icons import refresh_icons, set_button_icon
from ui.styles import theme_for

logger = logging.getLogger(__name__)


class MultiDestDialog(QDialog):
    """다중 목적지 선택 다이얼로그"""

    search_requested = Signal(
        str, list, str, str, int, str
    )  # origin, dests, dep, ret, adults, cabin_class

    def __init__(self, parent=None, prefs=None):
        super().__init__(parent)
        self.prefs = prefs
        self.setWindowTitle("다중 목적지 검색")
        self.setMinimumSize(620, 560)
        self.setStyleSheet(theme_for(self))
        self._init_ui()
        refresh_icons(self)

    def _init_ui(self):
        layout = QVBoxLayout(self)

        # Instructions
        layout.addWidget(
            QLabel(
                f"목적지를 2~{MAX_MULTI_DESTINATIONS}곳 골라 최저가를 한 번에 비교합니다."
            )
        )

        # Flight Type
        type_layout = QHBoxLayout()
        type_layout.addWidget(QLabel("노선:"))
        self.rb_domestic = QRadioButton("국내선")
        self.rb_intl = QRadioButton("국제선")
        self.rb_intl.setChecked(True)
        self.flight_type_group = QButtonGroup(self)
        self.flight_type_group.addButton(self.rb_domestic)
        self.flight_type_group.addButton(self.rb_intl)
        self.flight_type_group.buttonClicked.connect(self._refresh_airports)
        type_layout.addWidget(self.rb_domestic)
        type_layout.addWidget(self.rb_intl)
        type_layout.addStretch()
        layout.addLayout(type_layout)

        # Origin
        origin_layout = QHBoxLayout()
        origin_layout.addWidget(QLabel("출발지:"))
        self.cb_origin = NoWheelComboBox()
        self.cb_origin.currentIndexChanged.connect(self._on_origin_changed)
        origin_layout.addWidget(self.cb_origin, 1)
        layout.addLayout(origin_layout)

        # Destination Checkboxes
        dest_header = QHBoxLayout()
        self.lbl_selected = QLabel("")
        dest_header.addWidget(self.lbl_selected)
        dest_header.addStretch()
        btn_none = QPushButton("선택 해제")
        btn_none.setObjectName("tool_btn")
        btn_none.clicked.connect(lambda: self._toggle_all(False))
        dest_header.addWidget(btn_none)
        layout.addLayout(dest_header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        dest_widget = QWidget()
        self.dest_layout = QGridLayout(dest_widget)

        self.dest_checkboxes = {}

        scroll.setWidget(dest_widget)
        layout.addWidget(scroll, 1)

        # Dates
        date_layout = QHBoxLayout()
        date_layout.addWidget(QLabel("가는 날:"))
        self.date_dep = DateField()
        self.date_dep.setMinimumDate(QDate.currentDate())
        self.date_dep.setDate(QDate.currentDate().addDays(7))
        date_layout.addWidget(self.date_dep, 1)

        date_layout.addWidget(QLabel("오는 날:"))
        self.date_ret = DateField()
        self.date_ret.setMinimumDate(QDate.currentDate())
        self.date_ret.setDate(QDate.currentDate().addDays(10))
        date_layout.addWidget(self.date_ret, 1)
        layout.addLayout(date_layout)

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

        pax_note = inherited_passenger_note(self.parent())
        if pax_note:
            note = QLabel(pax_note)
            note.setObjectName("subtitle")
            layout.addWidget(note)

        # Action Buttons (Cancel left, Action right - UX standard)
        action_layout = QHBoxLayout()
        action_layout.addStretch()

        btn_cancel = QPushButton("취소")
        btn_cancel.setObjectName("secondary_btn")
        btn_cancel.clicked.connect(self.reject)
        action_layout.addWidget(btn_cancel)

        btn_search = QPushButton("다중 검색 시작")
        btn_search.setObjectName("primary_btn")
        set_button_icon(btn_search, "search")
        btn_search.clicked.connect(self._on_search)
        action_layout.addWidget(btn_search)

        layout.addLayout(action_layout)
        self.btn_search = btn_search
        self._refresh_airports()

    def _toggle_all(self, checked):
        for cb in self.dest_checkboxes.values():
            if cb.isEnabled():
                cb.setChecked(checked)

    def _on_origin_changed(self):
        """출발지를 목적지 선택 목록에서 자동 제외."""
        origin = self.cb_origin.currentData()
        for code, cb in self.dest_checkboxes.items():
            is_origin = code == origin
            if is_origin:
                cb.setChecked(False)
            cb.setEnabled(not is_origin)
        if hasattr(self, "btn_search"):
            self._update_selected_count()

    def _refresh_airports(self):
        checked_codes = {
            code for code, cb in self.dest_checkboxes.items() if cb.isChecked()
        }
        is_domestic = self.rb_domestic.isChecked()
        current_origin = self.cb_origin.currentData()
        populate_airport_combo(
            self.cb_origin,
            self.prefs,
            is_domestic=is_domestic,
            include_presets=True,
            current_code=str(current_origin or ""),
            default_code="GMP" if is_domestic else "ICN",
        )

        while self.dest_layout.count():
            item = self.dest_layout.takeAt(0)
            if item is not None:
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()

        self.dest_checkboxes = {}
        row, col = 0, 0
        for code, name in get_airport_options(
            self.prefs, is_domestic=is_domestic, include_presets=True
        ):
            cb = QCheckBox(f"{code} ({name})")
            cb.setProperty("code", code)
            cb.setChecked(code in checked_codes)
            cb.toggled.connect(self._update_selected_count)
            self.dest_checkboxes[code] = cb
            self.dest_layout.addWidget(cb, row, col)
            col += 1
            if col >= 3:
                col = 0
                row += 1
        self._on_origin_changed()

    def _update_selected_count(self, *_):
        """몇 곳을 골랐는지와 남은 조건을 바로 보여준다 (제출 후 경고로 알리지 않게)."""
        count = sum(
            cb.isEnabled() and cb.isChecked() for cb in self.dest_checkboxes.values()
        )
        text = f"도착지 {count}곳 선택"
        if count < 2:
            text += f" (2곳 이상, 최대 {MAX_MULTI_DESTINATIONS}곳)"
        elif count > MAX_MULTI_DESTINATIONS:
            text += f" (최대 {MAX_MULTI_DESTINATIONS}곳까지, {count - MAX_MULTI_DESTINATIONS}곳을 빼 주세요)"
        self.lbl_selected.setText(text)
        self.btn_search.setEnabled(2 <= count <= MAX_MULTI_DESTINATIONS)

    def _on_search(self):
        selected = [
            code
            for code, cb in self.dest_checkboxes.items()
            if cb.isEnabled() and cb.isChecked()
        ]

        if len(selected) < 2:
            QMessageBox.warning(
                self, "선택 오류", "최소 2개 이상의 목적지를 선택하세요."
            )
            return

        if len(selected) > MAX_MULTI_DESTINATIONS:
            QMessageBox.warning(
                self,
                "선택 오류",
                f"최대 {MAX_MULTI_DESTINATIONS}개 목적지만 선택할 수 있습니다.",
            )
            return

        origin = self.cb_origin.currentData()
        dep_date = self.date_dep.date()
        ret_date = self.date_ret.date()

        if origin in selected:
            QMessageBox.warning(
                self, "선택 오류", "출발지는 도착지 목록에 포함할 수 없습니다."
            )
            return

        if self.rb_domestic.isChecked():
            if origin not in config.DOMESTIC_AIRPORT_CODES or any(
                dest not in config.DOMESTIC_AIRPORT_CODES for dest in selected
            ):
                QMessageBox.warning(
                    self,
                    "입력 오류",
                    "국내선 모드에서는 국내 공항/도시 코드만 사용할 수 있습니다.",
                )
                return

        if not _validate_route_and_dates(self, origin, selected[0], dep_date, ret_date):
            return

        dep = dep_date.toString("yyyyMMdd")
        ret = ret_date.toString("yyyyMMdd")
        adults = self.spin_adults.value()
        cabin_class = self.cb_cabin_class.currentData() or "ECONOMY"

        self.search_requested.emit(origin, selected, dep, ret, adults, cabin_class)
        self.accept()
