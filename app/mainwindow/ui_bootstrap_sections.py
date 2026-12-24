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
    QPushButton,
    QScrollArea,
    Qt,
    QVBoxLayout,
    QWidget,
    ResultTable,
    SearchPanel,
)
from ui.components_primitives import StatusProgressBar
from ui.icons import set_button_icon

CONTAINER_MIN_WIDTH = 980
WINDOW_MIN_WIDTH = 1024
WINDOW_MIN_HEIGHT = 680
TABS_MIN_HEIGHT = 220
# 창이 이보다 낮으면 검색이 끝났을 때 검색 조건을 접어 결과를 넓게 보여준다
AUTO_COLLAPSE_HEIGHT = 900

SEARCH_PANEL_EXPANDED_TEXT = "검색 조건 접기"
SEARCH_PANEL_COLLAPSED_TEXT = "검색 조건 펼치기"
MANUAL_MODE_ACTIVE_TEXT = (
    "<b>수동 모드</b> - 자동 수집이 실패해 브라우저를 열어 두었습니다. "
    "브라우저에 항공권 목록이 보이면 <b>[데이터 추출하기]</b>를 누르세요."
)
READY_STATUS_TEXT = (
    "준비 완료 | Ctrl+Enter: 검색 · Esc: 검색 취소 · Ctrl+1~4: 탭 이동 · "
    "더보기 메뉴에서 단축키 전체 보기"
)
LOADING_EMPTY_TEXT = (
    "항공권을 검색하고 있습니다. 진행 상황은 표 위와 [로그] 탭에서 볼 수 있습니다."
)
INITIAL_EMPTY_TEXT = (
    "출발지·도착지·날짜를 고른 뒤 [최저가 항공권 검색하기]를 누르세요 (Ctrl+Enter)."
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
    scroll.setFrameShape(QFrame.Shape.NoFrame)

    container = QWidget()
    container.setObjectName("main_container")
    # 노트북(1366x768) 화면에서도 가로 스크롤 없이 쓸 수 있게 최소 폭을 낮춘다.
    container.setMinimumWidth(CONTAINER_MIN_WIDTH)

    main_layout = QVBoxLayout(container)
    main_layout.setContentsMargins(16, 10, 16, 10)
    main_layout.setSpacing(8)
    return scroll, container, main_layout


def add_header_section(window: Any, main_layout: QVBoxLayout) -> None:
    header = QWidget()
    h_layout = QHBoxLayout(header)
    h_layout.setContentsMargins(0, 0, 0, 0)
    h_layout.setSpacing(8)

    title = QLabel("항공권 최저가 검색기")
    title.setObjectName("title")
    title.setToolTip("인터파크 항공권을 조회해 최저가를 비교합니다")
    h_layout.addWidget(title)
    h_layout.addSpacing(8)

    window.btn_toggle_search = QPushButton(SEARCH_PANEL_EXPANDED_TEXT)
    window.btn_toggle_search.setObjectName("tool_btn")
    window.btn_toggle_search.setToolTip(
        "검색 조건 영역을 접어 결과 표를 넓게 봅니다 (Ctrl+Shift+F)"
    )
    window.btn_toggle_search.setCheckable(True)
    window.btn_toggle_search.setChecked(True)
    window.btn_toggle_search.clicked.connect(window._toggle_search_panel)
    set_button_icon(window.btn_toggle_search, "chevron-up")
    h_layout.addWidget(window.btn_toggle_search)
    h_layout.addStretch()

    # 자주 쓰는 고급 검색만 헤더에 두고, 가끔 쓰는 동작은 '더보기' 메뉴로 모은다.
    for text, icon, tooltip, slot in (
        (
            "다중 목적지",
            "globe",
            "여러 목적지를 한 번에 비교 검색",
            window._open_multi_dest_search,
        ),
        (
            "날짜 범위",
            "calendar",
            "날짜 범위에서 최저가 찾기 (검색 후 캘린더로도 볼 수 있습니다)",
            window._open_date_range_search,
        ),
        (
            "가격알림",
            "bell",
            "목표 가격 설정 및 알림 관리",
            window._open_price_alert_dialog,
        ),
        (
            "설정",
            "settings",
            "공항 프리셋·프로필·선호 시간·알림 등 설정",
            window._open_main_settings,
        ),
    ):
        button = QPushButton(text)
        button.setObjectName("secondary_btn")
        button.setToolTip(tooltip)
        button.clicked.connect(slot)
        set_button_icon(button, icon)
        h_layout.addWidget(button)

    window.btn_more = QPushButton("더보기")
    window.btn_more.setObjectName("menu_btn")
    window.btn_more.setToolTip(
        "캘린더 보기, 결과 파일 저장/불러오기, 테마 전환, 단축키"
    )
    window.btn_more.setAccessibleName("더보기 메뉴")
    more_menu = QMenu(window.btn_more)
    act_calendar = more_menu.addAction("날짜별 가격 캘린더 보기")
    act_calendar.setToolTip("날짜 범위 검색 후 사용할 수 있습니다")
    act_calendar.triggered.connect(window._show_calendar_view)
    more_menu.addSeparator()
    act_save = more_menu.addAction("검색 결과를 파일로 저장...")
    act_save.triggered.connect(window._save_session)
    act_load = more_menu.addAction("저장한 검색 결과 불러오기...")
    act_load.triggered.connect(window._load_session)
    more_menu.addSeparator()
    window.act_theme = more_menu.addAction("")
    window.act_theme.triggered.connect(window._toggle_theme)
    update_theme_button(window)
    act_shortcuts = more_menu.addAction("키보드 단축키 보기")
    act_shortcuts.triggered.connect(window._show_shortcuts)
    window.btn_more.setMenu(more_menu)
    h_layout.addWidget(window.btn_more)

    main_layout.addWidget(header)


def update_theme_button(window: Any) -> None:
    """테마 메뉴 항목은 '누르면 바뀌는 테마'를 문구로 알린다."""

    action = getattr(window, "act_theme", None)
    if action is None:
        return
    label = "라이트 테마로 전환" if window.is_dark_theme else "다크 테마로 전환"
    action.setText(label)
    action.setToolTip(label)


def add_search_panel_section(window: Any, main_layout: QVBoxLayout) -> None:
    window.search_panel = SearchPanel(window.prefs)
    window.search_panel.search_requested.connect(window._start_search)
    main_layout.addWidget(window.search_panel)


def add_filter_progress_section(window: Any, main_layout: QVBoxLayout) -> None:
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

    # 진행 상태 + 취소 버튼. 검색 중에만 자리를 차지한다 (set_cancel_available).
    window.search_status_row = QWidget()
    status_layout = QHBoxLayout(window.search_status_row)
    status_layout.setContentsMargins(0, 0, 0, 0)
    status_layout.setSpacing(12)

    window.progress_label = QLabel("")
    window.progress_label.setTextFormat(Qt.TextFormat.PlainText)
    window.progress_label.setAccessibleName("검색 진행 상태")
    window.progress_bar = StatusProgressBar()
    window.progress_bar.setAccessibleName("검색 진행 막대")
    window.progress_bar.setFixedWidth(200)
    window.progress_bar.message_changed.connect(window.progress_label.setText)
    status_layout.addWidget(window.progress_bar)
    status_layout.addWidget(window.progress_label, 1)

    window.btn_cancel_search = QPushButton("검색 취소")
    window.btn_cancel_search.setObjectName("secondary_btn")
    window.btn_cancel_search.setToolTip("진행 중인 검색을 멈춥니다 (Esc)")
    window.btn_cancel_search.setVisible(False)
    window.btn_cancel_search.clicked.connect(window._cancel_search_from_button)
    set_button_icon(window.btn_cancel_search, "stop")
    status_layout.addWidget(window.btn_cancel_search)

    window.search_status_row.setVisible(False)
    main_layout.addWidget(window.search_status_row)


def add_results_section(window: Any, main_layout: QVBoxLayout) -> None:
    result_header = QWidget()
    rh_layout = QHBoxLayout(result_header)
    rh_layout.setContentsMargins(0, 0, 0, 0)
    rh_layout.setSpacing(8)

    # 조회 조건 · 표시/전체 건수 · 최저가 · 누락 경고를 표 바로 위에 보여준다
    window.result_summary_label = QLabel(
        "검색을 실행하면 결과 요약이 여기에 표시됩니다."
    )
    window.result_summary_label.setObjectName("result_summary")
    window.result_summary_label.setTextFormat(Qt.TextFormat.RichText)
    window.result_summary_label.setWordWrap(True)
    window.result_summary_label.setToolTip(
        "가격은 혜택가가 있으면 기본가와 혜택가 중 낮은 값(비교가)을 기준으로 합니다."
    )
    rh_layout.addWidget(window.result_summary_label, 1)

    # 고른 항공편에 대한 동작. 더블클릭·우클릭으로만 두면 찾기 어렵다.
    window.btn_open_flight = QPushButton("인터파크에서 열기")
    window.btn_open_flight.setToolTip(
        "같은 조건의 인터파크 검색 페이지를 브라우저로 엽니다 (Enter 또는 더블클릭)"
    )
    window.btn_open_flight.clicked.connect(window._open_selected_flight)
    set_button_icon(window.btn_open_flight, "external")
    window.btn_favorite_flight = QPushButton("즐겨찾기 추가")
    window.btn_favorite_flight.setToolTip("고른 항공편을 즐겨찾기에 저장 (Ctrl+D)")
    window.btn_favorite_flight.clicked.connect(window._favorite_selected_flight)
    set_button_icon(window.btn_favorite_flight, "star")
    btn_export_csv = QPushButton("CSV 저장")
    btn_export_csv.setObjectName("tool_btn")
    btn_export_csv.setToolTip("전체 검색 결과를 CSV 파일로 저장")
    btn_export_csv.clicked.connect(window._export_to_csv)
    set_button_icon(btn_export_csv, "download")
    btn_copy = QPushButton("전체 복사")
    btn_copy.setObjectName("tool_btn")
    btn_copy.setToolTip("검색 결과를 최대 50건까지 클립보드에 복사")
    btn_copy.clicked.connect(window._copy_results_to_clipboard)
    set_button_icon(btn_copy, "copy")
    for button in (
        window.btn_open_flight,
        window.btn_favorite_flight,
        btn_export_csv,
        btn_copy,
    ):
        rh_layout.addWidget(button)

    main_layout.addWidget(result_header)

    window.tabs = NoWheelTabWidget()
    window.tabs.setMinimumHeight(TABS_MIN_HEIGHT)

    window.table = ResultTable()
    window.table.set_empty_message(INITIAL_EMPTY_TEXT)
    window.table.setAccessibleName("검색 결과 표")
    window.table.favorite_requested.connect(window._add_to_favorites)
    window.table.open_requested.connect(
        lambda row: window._on_table_double_click(row, 0)
    )
    window.table.cellDoubleClicked.connect(window._on_table_double_click)
    window.table.itemSelectionChanged.connect(window._sync_flight_actions)
    window.tabs.addTab(window.table, "검색 결과")

    window.favorites_tab = window._create_favorites_tab()
    window.tabs.addTab(window.favorites_tab, "즐겨찾기")

    window.log_viewer = LogViewer()
    window.tabs.addTab(window.log_viewer, "로그")

    window.history_list = window.create_history_tab()
    window.tabs.addTab(window.history_list, "검색 기록")

    main_layout.addWidget(window.tabs, 1)
    # 창에 붙은 뒤에 그려야 현재 테마의 색을 쓴다
    window.table.update_data([])
    window._sync_flight_actions()
    # 다른 탭에서는 보이지 않는 결과 행에 동작하지 않게 한다
    window.tabs.currentChanged.connect(lambda _index: window._sync_flight_actions())


def add_manual_mode_section(window: Any, main_layout: QVBoxLayout) -> None:
    window.manual_frame = QFrame()
    window.manual_frame.setObjectName("manual_banner")
    window.manual_frame.setVisible(False)

    m_layout = QHBoxLayout(window.manual_frame)
    m_layout.setContentsMargins(14, 8, 10, 8)
    m_layout.setSpacing(8)
    window.manual_status_label = QLabel(MANUAL_MODE_ACTIVE_TEXT)
    window.manual_status_label.setWordWrap(True)
    m_layout.addWidget(window.manual_status_label, 1)

    btn_extract = QPushButton("데이터 추출하기")
    btn_extract.setToolTip("브라우저에 보이는 항공권 목록을 결과 표로 가져옵니다")
    btn_extract.setObjectName("manual_btn")
    btn_extract.clicked.connect(window._manual_extract)
    set_button_icon(btn_extract, "download")

    btn_close_browser = QPushButton("브라우저 닫기")
    btn_close_browser.setToolTip("수동 모드를 끝내고 브라우저를 닫습니다")
    btn_close_browser.clicked.connect(window._close_active_browser)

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
