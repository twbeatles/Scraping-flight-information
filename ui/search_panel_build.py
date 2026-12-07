"""Search panel UI construction mixin."""

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from ui.airport_options import populate_airport_combo
from ui.components_primitives import NoWheelComboBox, NoWheelDateEdit, NoWheelSpinBox
from ui.search_panel_shared import SEARCH_BUTTON_TEXT, SearchPanelMixinBase


class SearchPanelBuildMixin(SearchPanelMixinBase):
    def _init_ui(self) -> None:
        # Use GridLayout for better alignment
        layout = QGridLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)

        # --- Row 0: Header & Controls ---
        head_layout = QHBoxLayout()

        # Trip Type
        self.rb_round = QRadioButton("왕복")
        self.rb_oneway = QRadioButton("편도")
        self.rb_round.setChecked(True)
        self.rb_group = QButtonGroup()
        self.rb_group.addButton(self.rb_round)
        self.rb_group.addButton(self.rb_oneway)
        self.rb_group.buttonClicked.connect(self._toggle_return_date)

        head_layout.addWidget(QLabel("여정:"))
        head_layout.addWidget(self.rb_round)
        head_layout.addWidget(self.rb_oneway)

        # Separator
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setStyleSheet("color: #30475e; margin: 0 10px;")
        head_layout.addWidget(sep)

        # Flight Type (Domestic/International)
        self.rb_domestic = QRadioButton("🇰🇷 국내선")
        self.rb_intl = QRadioButton("✈️ 국제선")
        self.rb_intl.setChecked(True)  # 기본값: 국제선
        self.flight_type_group = QButtonGroup()
        self.flight_type_group.addButton(self.rb_domestic)
        self.flight_type_group.addButton(self.rb_intl)
        self.flight_type_group.buttonClicked.connect(self._on_flight_type_changed)

        head_layout.addWidget(QLabel("노선:"))
        head_layout.addWidget(self.rb_domestic)
        head_layout.addWidget(self.rb_intl)

        head_layout.addStretch()

        # Profile Controls (Aligned Right)
        self.cb_profiles = NoWheelComboBox()
        self.cb_profiles.setPlaceholderText("프로필 선택")
        self.cb_profiles.setMinimumWidth(150)
        self.cb_profiles.currentIndexChanged.connect(self._load_selected_profile)
        self._refresh_profiles()

        btn_save_profile = QPushButton("💾 프로필 저장")
        btn_save_profile.setToolTip("현재 검색 조건 프로필로 저장")
        btn_save_profile.setObjectName("tool_btn")
        btn_save_profile.clicked.connect(self._save_current_profile)

        # 설정은 상단 헤더의 '⚙️ 설정' 하나로 연다 (같은 다이얼로그를 여는 버튼이 둘이었다)
        self.cb_profiles.setToolTip("저장해 둔 검색 조건(프로필)을 불러옵니다")
        self.cb_profiles.setAccessibleName("검색 조건 프로필")
        btn_save_profile.setAccessibleName("현재 검색 조건을 프로필로 저장")
        head_layout.addWidget(self.cb_profiles)
        head_layout.addWidget(btn_save_profile)

        layout.addLayout(head_layout, 0, 0, 1, 3)

        # --- Row 1: Origin & Destination ---
        # Origin
        self.cb_origin = self._create_airport_combo(include_presets=True)
        btn_preset_origin = QPushButton("➕")
        btn_preset_origin.setToolTip("목록에 없는 공항 코드 추가/삭제")
        btn_preset_origin.setAccessibleName("출발지 공항 코드 추가 또는 삭제")
        btn_preset_origin.setObjectName("tool_btn")
        btn_preset_origin.setFixedWidth(40)
        btn_preset_origin.clicked.connect(lambda: self._manage_preset(self.cb_origin))

        origin_layout = QHBoxLayout()
        origin_layout.setContentsMargins(0, 0, 0, 0)
        origin_layout.setSpacing(5)
        origin_layout.addWidget(self.cb_origin)
        origin_layout.addWidget(btn_preset_origin)
        origin_container = QWidget()
        origin_container.setLayout(origin_layout)

        layout.addWidget(
            self._labeled_widget("출발지", origin_container, self.cb_origin), 1, 0
        )

        # Swap origin/destination
        self.btn_swap = QPushButton("⇄")
        self.btn_swap.setObjectName("tool_btn")
        self.btn_swap.setToolTip("출발지와 도착지 바꾸기")
        self.btn_swap.setAccessibleName("출발지와 도착지 바꾸기")
        self.btn_swap.setFixedWidth(44)
        self.btn_swap.clicked.connect(self._swap_airports)
        layout.addWidget(self.btn_swap, 1, 1, Qt.AlignmentFlag.AlignBottom)

        # Destination
        self.cb_dest = self._create_airport_combo("NRT", include_presets=True)
        btn_preset_dest = QPushButton("➕")
        btn_preset_dest.setToolTip("목록에 없는 공항 코드 추가/삭제")
        btn_preset_dest.setAccessibleName("도착지 공항 코드 추가 또는 삭제")
        btn_preset_dest.setObjectName("tool_btn")
        btn_preset_dest.setFixedWidth(40)
        btn_preset_dest.clicked.connect(lambda: self._manage_preset(self.cb_dest))

        dest_layout = QHBoxLayout()
        dest_layout.setContentsMargins(0, 0, 0, 0)
        dest_layout.setSpacing(5)
        dest_layout.addWidget(self.cb_dest)
        dest_layout.addWidget(btn_preset_dest)
        dest_container = QWidget()
        dest_container.setLayout(dest_layout)

        layout.addWidget(
            self._labeled_widget("도착지", dest_container, self.cb_dest), 1, 2
        )

        # --- Row 2: Dates ---
        self.date_dep = NoWheelDateEdit()
        self.date_dep.setCalendarPopup(True)
        self.date_dep.setDisplayFormat("yyyy-MM-dd")
        self.date_dep.setMinimumDate(QDate.currentDate())
        self.date_dep.setDate(QDate.currentDate().addDays(7))
        layout.addWidget(self._labeled_widget("가는 날", self.date_dep), 2, 0)

        self.date_ret = NoWheelDateEdit()
        self.date_ret.setCalendarPopup(True)
        self.date_ret.setDisplayFormat("yyyy-MM-dd")
        self.date_ret.setMinimumDate(QDate.currentDate())
        self.date_ret.setDate(QDate.currentDate().addDays(10))
        layout.addWidget(self._labeled_widget("오는 날", self.date_ret), 2, 2)
        # 가는 날이 오는 날을 넘어가면 오는 날을 같이 밀어준다
        self.date_dep.dateChanged.connect(self._on_dep_date_changed)

        # --- Row 3: Passengers, Cabin Class & Time ---
        # Passengers
        passenger_layout = QHBoxLayout()
        self.spin_adults = NoWheelSpinBox()
        self.spin_adults.setRange(1, 9)
        self.spin_adults.setSuffix("명")
        self.spin_child = NoWheelSpinBox()
        self.spin_child.setRange(0, 9)
        self.spin_child.setSuffix("명")
        self.spin_infant = NoWheelSpinBox()
        self.spin_infant.setRange(0, 9)
        self.spin_infant.setSuffix("명")
        for text, spin, hint in (
            ("성인", self.spin_adults, "만 12세 이상"),
            ("소아", self.spin_child, "만 2~11세"),
            ("유아", self.spin_infant, "만 2세 미만, 성인 1명당 1명까지"),
        ):
            label = QLabel(text)
            label.setToolTip(hint)
            spin.setToolTip(f"{text}: {hint} (총 9명까지)")
            spin.setAccessibleName(f"{text} 인원")
            label.setBuddy(spin)
            passenger_layout.addWidget(label)
            passenger_layout.addWidget(spin)
        passenger_container = QWidget()
        passenger_container.setLayout(passenger_layout)
        layout.addWidget(
            self._labeled_widget("승객", passenger_container),
            3,
            0,
        )

        # Cabin Class (좌석등급)
        self.cb_cabin_class = NoWheelComboBox()
        self.cb_cabin_class.addItem("💺 이코노미", "ECONOMY")
        self.cb_cabin_class.addItem("💼 비즈니스", "BUSINESS")
        self.cb_cabin_class.addItem("👑 일등석", "FIRST")
        self.cb_cabin_class.setToolTip("좌석 등급을 선택하세요 (가격이 다릅니다)")

        # 출발 시간대는 결과의 필터 패널에서 고른다 (기본값: 설정의 선호 시간)
        layout.addWidget(self._labeled_widget("좌석 등급", self.cb_cabin_class), 3, 2)

        # --- Row 4: Search Button ---
        self.btn_search = QPushButton(SEARCH_BUTTON_TEXT)
        self.btn_search.setFixedHeight(54)
        self.btn_search.setToolTip("Ctrl+Enter로도 검색할 수 있습니다")
        self.btn_search.setStyleSheet("""
            QPushButton { 
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, 
                    stop:0 #667eea, stop:0.5 #764ba2, stop:1 #22d3ee);
                font-size: 16px; 
                border-radius: 14px; 
                font-weight: 700;
                letter-spacing: 0.5px;
                border: none;
            }
            QPushButton:hover { 
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, 
                    stop:0 #818cf8, stop:0.5 #a78bfa, stop:1 #67e8f9);
                border: 2px solid rgba(99, 102, 241, 0.4);
            }
            QPushButton:pressed {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, 
                    stop:0 #4f46e5, stop:0.5 #6d28d9, stop:1 #0891b2);
            }
        """)
        self.btn_search.clicked.connect(self._on_search)

        self.btn_force_refresh = QPushButton("🔄 캐시 무시 새로 조회")
        self.btn_force_refresh.setObjectName("tool_btn")
        self.btn_force_refresh.setFixedHeight(54)
        self.btn_force_refresh.setToolTip(
            "같은 조건을 방금 검색했다면 저장된 결과가 다시 표시됩니다.\n"
            "이 버튼은 저장된 결과를 쓰지 않고 새로 조회합니다 (Ctrl+Shift+Enter)"
        )
        self.btn_force_refresh.clicked.connect(self._on_force_refresh_search)

        action_row = QWidget()
        action_layout = QHBoxLayout(action_row)
        action_layout.setContentsMargins(0, 0, 0, 0)
        action_layout.setSpacing(10)
        action_layout.addWidget(self.btn_search, 3)
        action_layout.addWidget(self.btn_force_refresh, 1)
        layout.addWidget(action_row, 4, 0, 1, 3)

        # Column stretch
        layout.setColumnStretch(0, 10)
        layout.setColumnStretch(1, 1)
        layout.setColumnStretch(2, 10)
        layout.setColumnMinimumWidth(1, 30)

        # Tab 키 이동을 화면 순서(위→아래, 왼쪽→오른쪽)와 맞춘다.
        # 위젯 생성 순서대로 두면 프로필 콤보에서 출발지로 건너뛰는 등 순서가 어긋난다.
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
            btn_save_profile,
        ]
        for first, second in zip(tab_chain, tab_chain[1:], strict=False):
            self.setTabOrder(first, second)

    def _create_airport_combo(
        self,
        default_code: str = "ICN",
        include_presets: bool = False,
    ) -> QComboBox:
        cb = QComboBox()
        cb.setEditable(True)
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
        lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")
        # 스크린리더가 입력란을 라벨 이름으로 읽도록 연결한다
        target = field or widget
        if not target.accessibleName():
            target.setAccessibleName(label_text)
        lbl.setBuddy(target)
        vbox.addWidget(lbl)
        vbox.addWidget(widget)
        return container
