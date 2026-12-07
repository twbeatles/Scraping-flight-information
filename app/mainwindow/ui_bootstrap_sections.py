"""Section builders for the main window bootstrap UI."""

from __future__ import annotations

from typing import Any, Tuple

from app.mainwindow.shared import (
    FilterPanel,
    LogViewer,
    NoWheelTabWidget,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QProgressBar,
    QPushButton,
    QScrollArea,
    Qt,
    QVBoxLayout,
    QWidget,
    ResultTable,
    SearchPanel,
)

CONTAINER_MIN_WIDTH = 980
WINDOW_MIN_WIDTH = 1024
WINDOW_MIN_HEIGHT = 680

SEARCH_PANEL_EXPANDED_TEXT = "▼ 검색 조건 접기"
SEARCH_PANEL_COLLAPSED_TEXT = "▶ 검색 조건 펼치기"
MANUAL_MODE_ACTIVE_TEXT = (
    "🖐️ <b>수동 모드</b> - 자동 수집이 실패해 브라우저를 열어 두었습니다. "
    "브라우저에 항공권 목록이 보이면 <b>[데이터 추출하기]</b>를 누르세요."
)
READY_STATUS_TEXT = (
    "준비 완료 | Ctrl+Enter: 검색 · Esc: 검색 취소 · Ctrl+1~4: 탭 이동 · "
    "더보기 메뉴에서 단축키 전체 보기"
)
LOADING_EMPTY_TEXT = "⏳ 항공권을 검색하고 있습니다... 진행 상황은 위 상태 표시줄과 '📋 로그' 탭에서 볼 수 있습니다."
INITIAL_EMPTY_TEXT = (
    "✈️ 출발지·도착지·날짜를 고른 뒤 [최저가 항공권 검색하기]를 누르세요 (Ctrl+Enter)."
)


def fit_window_to_screen(window: Any) -> None:
    """첫 실행 크기를 사용 가능한 화면 영역 안으로 맞춘다 (최대 1440x960)."""

    try:
        screen = window.screen()
        available = screen.availableGeometry() if screen is not None else None
    except Exception:
        available = None
    if available is None or available.width() <= 0 or available.height() <= 0:
        return
    width = max(WINDOW_MIN_WIDTH, min(1440, int(available.width() * 0.92)))
    height = max(WINDOW_MIN_HEIGHT, min(960, int(available.height() * 0.92)))
    window.resize(min(width, available.width()), min(height, available.height()))


def create_scroll_container() -> Tuple[QScrollArea, QWidget, QVBoxLayout]:
    """Create the outer scroll container and root layout."""

    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    scroll.setStyleSheet(
        """
        QScrollArea {
            border: none;
            background: transparent;
        }
        QScrollArea > QWidget > QWidget {
            background: transparent;
        }
        """
    )

    container = QWidget()
    container.setObjectName("main_container")
    # 선택자 없이 'background: transparent'를 주면 모든 자식 버튼 배경까지 지워져
    # 라이트 테마의 흰 글자 버튼이 보이지 않는다. 배치용 컨테이너(.QWidget: 하위
    # 클래스 제외)와 라벨·라디오·체크박스만 투명하게 두고 버튼·입력란은 테마를 따른다.
    container.setStyleSheet(
        """
        QWidget#main_container,
        QWidget#main_container .QWidget,
        QWidget#main_container QLabel,
        QWidget#main_container QRadioButton,
        QWidget#main_container QCheckBox {
            background: transparent;
        }
        """
    )
    # 노트북(1366x768) 화면에서도 가로 스크롤 없이 쓸 수 있게 최소 폭을 낮춘다.
    container.setMinimumWidth(CONTAINER_MIN_WIDTH)

    main_layout = QVBoxLayout(container)
    main_layout.setContentsMargins(24, 24, 24, 24)
    main_layout.setSpacing(18)
    return scroll, container, main_layout


def add_header_section(window: Any, main_layout: QVBoxLayout) -> None:
    header = QWidget()
    h_layout = QHBoxLayout(header)
    h_layout.setContentsMargins(0, 0, 0, 10)

    v_title = QVBoxLayout()
    title = QLabel("✈️ 항공권 최저가 검색기")
    title.setObjectName("title")
    subtitle = QLabel("인터파크 항공권을 조회해 최저가를 비교합니다")
    subtitle.setObjectName("subtitle")
    v_title.addWidget(title)
    v_title.addWidget(subtitle)

    h_layout.addLayout(v_title)
    h_layout.addStretch()

    # 자주 쓰는 고급 검색만 헤더에 두고, 가끔 쓰는 동작은 '더보기' 메뉴로 모은다.
    btn_multi = QPushButton("🌍 다중 목적지")
    btn_multi.setToolTip("여러 목적지를 한 번에 비교 검색")
    btn_multi.clicked.connect(window._open_multi_dest_search)
    h_layout.addWidget(btn_multi)

    btn_date = QPushButton("📅 날짜 범위")
    btn_date.setToolTip("날짜 범위에서 최저가 찾기 (검색 후 캘린더로도 볼 수 있습니다)")
    btn_date.clicked.connect(window._open_date_range_search)
    h_layout.addWidget(btn_date)

    btn_alert = QPushButton("🔔 가격알림")
    btn_alert.setObjectName("secondary_btn")
    btn_alert.setToolTip("목표 가격 설정 및 알림 관리")
    btn_alert.clicked.connect(window._open_price_alert_dialog)
    h_layout.addWidget(btn_alert)

    btn_main_settings = QPushButton("⚙️ 설정")
    btn_main_settings.setToolTip("공항 프리셋·프로필·선호 시간·알림 등 설정")
    btn_main_settings.clicked.connect(window._open_main_settings)
    h_layout.addWidget(btn_main_settings)

    window.btn_more = QPushButton("더보기")
    window.btn_more.setObjectName("secondary_btn")
    window.btn_more.setToolTip(
        "캘린더 보기, 결과 파일 저장/불러오기, 테마 전환, 단축키"
    )
    window.btn_more.setAccessibleName("더보기 메뉴")
    more_menu = QMenu(window.btn_more)
    act_calendar = more_menu.addAction("🗓️ 날짜별 가격 캘린더 보기")
    act_calendar.setToolTip("날짜 범위 검색 후 사용할 수 있습니다")
    act_calendar.triggered.connect(window._show_calendar_view)
    more_menu.addSeparator()
    act_save = more_menu.addAction("💾 검색 결과를 파일로 저장...")
    act_save.triggered.connect(window._save_session)
    act_load = more_menu.addAction("📂 저장한 검색 결과 불러오기...")
    act_load.triggered.connect(window._load_session)
    more_menu.addSeparator()
    # 테마 전환은 가끔 쓰는 동작이라 메뉴로 옮겨 좁은 창에서 제목이 가려지지 않게 한다
    window.act_theme = more_menu.addAction("")
    window.act_theme.triggered.connect(window._toggle_theme)
    update_theme_button(window)
    act_shortcuts = more_menu.addAction("⌨️ 키보드 단축키 보기")
    act_shortcuts.triggered.connect(window._show_shortcuts)
    window.btn_more.setMenu(more_menu)
    h_layout.addWidget(window.btn_more)

    main_layout.addWidget(header)


def update_theme_button(window: Any) -> None:
    """테마 메뉴 항목은 '누르면 바뀌는 테마'를 문구로 알린다."""

    action = getattr(window, "act_theme", None)
    if action is None:
        return
    if window.is_dark_theme:
        label = "라이트 테마로 전환"
        action.setText(f"☀️ {label}")
    else:
        label = "다크 테마로 전환"
        action.setText(f"🌙 {label}")
    action.setToolTip(label)


def add_search_panel_section(window: Any, main_layout: QVBoxLayout) -> None:
    toggle_container = QWidget()
    toggle_layout = QHBoxLayout(toggle_container)
    toggle_layout.setContentsMargins(0, 0, 0, 0)

    window.btn_toggle_search = QPushButton(SEARCH_PANEL_EXPANDED_TEXT)
    window.btn_toggle_search.setObjectName("tool_btn")
    window.btn_toggle_search.setToolTip(
        "검색 조건 영역을 접어 결과 표를 넓게 봅니다 (Ctrl+Shift+F)"
    )
    window.btn_toggle_search.setCheckable(True)
    window.btn_toggle_search.setChecked(True)
    window.btn_toggle_search.clicked.connect(window._toggle_search_panel)
    toggle_layout.addWidget(window.btn_toggle_search)
    toggle_layout.addStretch()
    main_layout.addWidget(toggle_container)

    window.search_panel = SearchPanel(window.prefs)
    window.search_panel.search_requested.connect(window._start_search)
    main_layout.addWidget(window.search_panel)


def add_filter_progress_section(window: Any, main_layout: QVBoxLayout) -> None:
    # 필터 패널 안에 '🎯 필터' 제목이 이미 있으므로 바깥 제목은 두지 않는다.
    window.filter_panel = FilterPanel()
    # 가는편 출발 시간대의 기본값은 설정의 선호 시간이다 (시그널 연결 전에 채운다)
    try:
        preferred = window.prefs.get_preferred_time()
        window.filter_panel.set_departure_time_range(
            preferred.get("departure_start", 0), preferred.get("departure_end", 24)
        )
    except Exception:
        pass
    window.filter_panel.filter_changed.connect(window._schedule_filter_apply)
    main_layout.addWidget(window.filter_panel)

    # 진행 상태 + 취소 버튼. 취소는 Esc로도 가능하지만 버튼이 없으면 찾기 어렵다.
    status_row = QWidget()
    status_layout = QHBoxLayout(status_row)
    status_layout.setContentsMargins(0, 0, 0, 0)
    status_layout.setSpacing(10)

    window.progress_bar = QProgressBar()
    window.progress_bar.setFormat("✨ 준비됨")
    window.progress_bar.setMinimumHeight(40)
    window.progress_bar.setAccessibleName("검색 진행 상태")
    # 색은 테마(QSS)에 맡긴다. 인라인 색을 넣으면 라이트 테마에서 글자가 안 보인다.
    status_layout.addWidget(window.progress_bar, 1)

    window.btn_cancel_search = QPushButton("⏹ 검색 취소")
    window.btn_cancel_search.setObjectName("secondary_btn")
    window.btn_cancel_search.setMinimumHeight(40)
    window.btn_cancel_search.setToolTip("진행 중인 검색을 멈춥니다 (Esc)")
    window.btn_cancel_search.setVisible(False)
    window.btn_cancel_search.clicked.connect(window._cancel_search_from_button)
    status_layout.addWidget(window.btn_cancel_search)

    main_layout.addWidget(status_row)


def add_results_section(window: Any, main_layout: QVBoxLayout) -> None:
    result_header = QWidget()
    rh_layout = QHBoxLayout(result_header)
    rh_layout.setContentsMargins(0, 0, 0, 0)

    result_label = QLabel("검색 결과")
    result_label.setObjectName("section_title")
    rh_layout.addWidget(result_label)
    rh_layout.addStretch()

    btn_export_csv = QPushButton("📥 CSV 저장")
    btn_export_csv.setObjectName("tool_btn")
    btn_export_csv.setToolTip("검색 결과를 CSV 파일로 저장")
    btn_export_csv.clicked.connect(window._export_to_csv)
    rh_layout.addWidget(btn_export_csv)

    btn_copy = QPushButton("📋 복사")
    btn_copy.setObjectName("tool_btn")
    btn_copy.setToolTip("검색 결과를 클립보드에 복사")
    btn_copy.clicked.connect(window._copy_results_to_clipboard)
    rh_layout.addWidget(btn_copy)

    main_layout.addWidget(result_header)

    # 조회 조건 · 표시/전체 건수 · 최저가 · 누락 경고를 표 바로 위에 보여준다
    window.result_summary_label = QLabel(
        "검색을 실행하면 결과 요약이 여기에 표시됩니다."
    )
    window.result_summary_label.setObjectName("subtitle")
    window.result_summary_label.setWordWrap(True)
    window.result_summary_label.setToolTip(
        "가격은 혜택가가 있으면 기본가와 혜택가 중 낮은 값(비교가)을 기준으로 합니다."
    )
    main_layout.addWidget(window.result_summary_label)

    window.tabs = NoWheelTabWidget()
    window.tabs.setMinimumHeight(400)

    window.table = ResultTable()
    window.table.set_empty_message(INITIAL_EMPTY_TEXT)
    window.table.update_data([])
    window.table.setAccessibleName("검색 결과 표")
    window.table.favorite_requested.connect(window._add_to_favorites)
    window.table.cellDoubleClicked.connect(window._on_table_double_click)
    window.tabs.addTab(window.table, "🔍 검색 결과")

    window.favorites_tab = window._create_favorites_tab()
    window.tabs.addTab(window.favorites_tab, "⭐ 즐겨찾기")

    window.log_viewer = LogViewer()
    window.tabs.addTab(window.log_viewer, "📋 로그")

    window.history_list = window.create_history_tab()
    window.tabs.addTab(window.history_list, "📚 검색 기록")

    main_layout.addWidget(window.tabs, 1)


def add_manual_mode_section(window: Any, main_layout: QVBoxLayout) -> None:
    window.manual_frame = QFrame()
    window.manual_frame.setObjectName("card")
    window.manual_frame.setVisible(False)

    m_layout = QHBoxLayout(window.manual_frame)
    window.manual_status_label = QLabel(MANUAL_MODE_ACTIVE_TEXT)
    window.manual_status_label.setWordWrap(True)
    m_layout.addWidget(window.manual_status_label)

    btn_extract = QPushButton("데이터 추출하기")
    btn_extract.setToolTip("브라우저에 보이는 항공권 목록을 결과 표로 가져옵니다")
    btn_extract.setObjectName("manual_btn")
    btn_extract.clicked.connect(window._manual_extract)

    btn_close_browser = QPushButton("브라우저 닫기")
    btn_close_browser.setToolTip("수동 모드를 끝내고 브라우저를 닫습니다")
    btn_close_browser.setObjectName("secondary_btn")
    btn_close_browser.clicked.connect(window._close_active_browser)

    m_layout.addStretch()
    m_layout.addWidget(btn_extract)
    m_layout.addWidget(btn_close_browser)
    main_layout.addWidget(window.manual_frame)


def finalize_window_layout(
    window: Any, scroll: QScrollArea, container: QWidget
) -> None:
    scroll.setWidget(container)
    window.setCentralWidget(scroll)

    status_bar = window.statusBar()
    if status_bar is not None:
        status_bar.showMessage(READY_STATUS_TEXT)
