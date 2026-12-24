"""Search panel UI construction mixin."""

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from ui.airport_options import populate_airport_combo
from ui.components_primitives import (
    AirportComboBox,
    DateField,
    NoWheelComboBox,
    NoWheelSpinBox,
)
from ui.icons import set_button_icon
from ui.search_panel_shared import SEARCH_BUTTON_TEXT, SearchPanelMixinBase


class SearchPanelBuildMixin(SearchPanelMixinBase):
    def _init_ui(self) -> None:
        # 결과 표가 한 화면에 함께 보이도록 세 줄로 압축한다:
        # 여정·노선·프로필 / 구간·날짜 / 승객·좌석·검색
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(16, 12, 16, 14)

        layout.addLayout(self._build_trip_row())
        layout.addLayout(self._build_route_row())
        layout.addLayout(self._build_passenger_row())
        self._apply_tab_order()

    def _build_trip_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(10)

        self.rb_round = QRadioButton("왕복")
        self.rb_oneway = QRadioButton("편도")
        self.rb_round.setChecked(True)
        self.rb_group = QButtonGroup()
        self.rb_group.addButton(self.rb_round)
        self.rb_group.addButton(self.rb_oneway)
        self.rb_group.buttonClicked.connect(self._toggle_return_date)
        row.addWidget(self.rb_round)
        row.addWidget(self.rb_oneway)

        sep = QFrame()
        sep.setObjectName("v_separator")
        sep.setFixedSize(1, 18)
        row.addSpacing(6)
        row.addWidget(sep)
        row.addSpacing(6)

        self.rb_domestic = QRadioButton("국내선")
        self.rb_intl = QRadioButton("국제선")
        self.rb_intl.setChecked(True)  # 기본값: 국제선
        self.flight_type_group = QButtonGroup()
        self.flight_type_group.addButton(self.rb_domestic)
        self.flight_type_group.addButton(self.rb_intl)
        self.flight_type_group.buttonClicked.connect(self._on_flight_type_changed)
        row.addWidget(self.rb_domestic)
        row.addWidget(self.rb_intl)
        row.addStretch()

        self.cb_profiles = NoWheelComboBox()
        self.cb_profiles.setPlaceholderText("프로필 선택")
        self.cb_profiles.setMinimumWidth(160)
        self.cb_profiles.setToolTip("저장해 둔 검색 조건(프로필)을 불러옵니다")
        self.cb_profiles.setAccessibleName("검색 조건 프로필")
        self.cb_profiles.currentIndexChanged.connect(self._load_selected_profile)
        self._refresh_profiles()

        self.btn_save_profile = QPushButton("프로필 저장")
        self.btn_save_profile.setObjectName("tool_btn")
        self.btn_save_profile.setToolTip("현재 검색 조건을 프로필로 저장합니다")
        self.btn_save_profile.setAccessibleName("현재 검색 조건을 프로필로 저장")
        self.btn_save_profile.clicked.connect(self._save_current_profile)
        set_button_icon(self.btn_save_profile, "bookmark")
        row.addWidget(self.cb_profiles)
        row.addWidget(self.btn_save_profile)
        return row

    def _build_route_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(8)

        self.cb_origin = self._create_airport_combo(include_presets=True)
        self.cb_dest = self._create_airport_combo("NRT", include_presets=True)

        self.btn_swap = QPushButton()
        self.btn_swap.setObjectName("icon_btn")
        self.btn_swap.setToolTip("출발지와 도착지 바꾸기")
        self.btn_swap.setAccessibleName("출발지와 도착지 바꾸기")
        self.btn_swap.setFixedWidth(36)
        self.btn_swap.clicked.connect(self._swap_airports)
        set_button_icon(self.btn_swap, "swap")

        self.date_dep = DateField()
        self.date_dep.setMinimumDate(QDate.currentDate())
        self.date_dep.setDate(QDate.currentDate().addDays(7))
        self.date_ret = DateField()
        self.date_ret.setMinimumDate(QDate.currentDate())
        self.date_ret.setDate(QDate.currentDate().addDays(10))
        # 가는 날이 오는 날을 넘어가면 오는 날을 같이 밀어준다
        self.date_dep.dateChanged.connect(self._on_dep_date_changed)

        row.addWidget(self._airport_field("출발지", self.cb_origin), 5)
        row.addWidget(self.btn_swap, 0, Qt.AlignmentFlag.AlignBottom)
        row.addWidget(self._airport_field("도착지", self.cb_dest), 5)
        row.addSpacing(8)
        row.addWidget(self._labeled_widget("가는 날", self.date_dep), 3)
        row.addWidget(self._labeled_widget("오는 날", self.date_ret), 3)
        return row

    def _build_passenger_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(8)

        self.spin_adults = NoWheelSpinBox()
        self.spin_adults.setRange(1, 9)
        self.spin_child = NoWheelSpinBox()
        self.spin_child.setRange(0, 9)
        self.spin_infant = NoWheelSpinBox()
        self.spin_infant.setRange(0, 9)
        for text, spin, hint in (
            ("성인", self.spin_adults, "만 12세 이상"),
            ("소아", self.spin_child, "만 2~11세"),
            ("유아", self.spin_infant, "만 2세 미만, 성인 1명당 1명까지"),
        ):
            spin.setSuffix("명")
            spin.setMinimumWidth(84)
            spin.setToolTip(f"{text}: {hint} (총 9명까지)")
            spin.setAccessibleName(f"{text} 인원")
            row.addWidget(self._labeled_widget(text, spin))

        self.cb_cabin_class = NoWheelComboBox()
        self.cb_cabin_class.addItem("이코노미", "ECONOMY")
        self.cb_cabin_class.addItem("비즈니스", "BUSINESS")
        self.cb_cabin_class.addItem("일등석", "FIRST")
        self.cb_cabin_class.setMinimumWidth(130)
        self.cb_cabin_class.setToolTip("좌석 등급을 선택하세요 (가격이 다릅니다)")
        # 출발 시간대는 결과의 필터 패널에서 고른다 (기본값: 설정의 선호 시간)
        row.addSpacing(8)
        row.addWidget(self._labeled_widget("좌석 등급", self.cb_cabin_class))
        row.addStretch()

        self.btn_force_refresh = QPushButton("새로 조회")
        self.btn_force_refresh.setObjectName("tool_btn")
        self.btn_force_refresh.setMinimumHeight(36)
        self.btn_force_refresh.setToolTip(
            "같은 조건을 방금 검색했다면 저장된 결과가 다시 표시됩니다.\n"
            "이 버튼은 저장된 결과를 쓰지 않고 새로 조회합니다 (Ctrl+Shift+Enter)"
        )
        self.btn_force_refresh.clicked.connect(self._on_force_refresh_search)
        set_button_icon(self.btn_force_refresh, "refresh")

        self.btn_search = QPushButton(SEARCH_BUTTON_TEXT)
        self.btn_search.setObjectName("primary_btn")
        self.btn_search.setMinimumSize(230, 36)
        self.btn_search.setToolTip("Ctrl+Enter로도 검색할 수 있습니다")
        self.btn_search.clicked.connect(self._on_search)
        set_button_icon(self.btn_search, "search")

        row.addWidget(self.btn_force_refresh, 0, Qt.AlignmentFlag.AlignBottom)
        row.addWidget(self.btn_search, 0, Qt.AlignmentFlag.AlignBottom)
        return row

    def _apply_tab_order(self) -> None:
        # Tab 키 이동을 화면 순서와 맞춘다. 프로필은 가끔 쓰므로 맨 뒤로 보낸다.
        tab_chain = [
            self.rb_round,
            self.rb_oneway,
            self.rb_domestic,
            self.rb_intl,
            self.cb_origin,
            self.btn_swap,
            self.cb_dest,
            self.date_dep,
            self.date_ret,
            self.spin_adults,
            self.spin_child,
            self.spin_infant,
            self.cb_cabin_class,
            self.btn_search,
            self.btn_force_refresh,
            self.cb_profiles,
            self.btn_save_profile,
        ]
        for first, second in zip(tab_chain, tab_chain[1:], strict=False):
            self.setTabOrder(first, second)

    def _airport_field(self, label: str, combo: QComboBox) -> QWidget:
        button = QPushButton()
        button.setObjectName("icon_btn")
        button.setFixedWidth(34)
        button.setToolTip("목록에 없는 공항 코드 추가/삭제")
        button.setAccessibleName(f"{label} 공항 코드 추가 또는 삭제")
        button.clicked.connect(lambda: self._manage_preset(combo))
        set_button_icon(button, "plus")

        box = QWidget()
        box_layout = QHBoxLayout(box)
        box_layout.setContentsMargins(0, 0, 0, 0)
        box_layout.setSpacing(4)
        box_layout.addWidget(combo, 1)
        box_layout.addWidget(button)
        return self._labeled_widget(label, box, combo)

    def _create_airport_combo(
        self,
        default_code: str = "ICN",
        include_presets: bool = False,
    ) -> QComboBox:
        cb = AirportComboBox()
        cb.setToolTip("공항 코드나 도시 이름 일부를 입력해 찾을 수 있습니다")
        populate_airport_combo(
            cb,
            self.prefs,
            is_domestic=False,
            include_presets=include_presets,
            default_code=default_code,
        )
        return cb

    def _labeled_widget(
        self, label_text: str, widget: QWidget, field: QWidget | None = None
    ) -> QWidget:
        container = QWidget()
        vbox = QVBoxLayout(container)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(4)
        lbl = QLabel(label_text)
        lbl.setObjectName("field_label")
        # 스크린리더가 입력란을 라벨 이름으로 읽도록 연결한다
        target = field or widget
        if not target.accessibleName():
            target.setAccessibleName(label_text)
        lbl.setBuddy(target)
        vbox.addWidget(lbl)
        vbox.addWidget(widget)
        return container
