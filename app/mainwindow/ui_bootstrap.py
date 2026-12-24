"""UiBootstrapMixin methods extracted from MainWindow."""

from typing import Any

from app.mainwindow.shared import (
    QKeySequence,
    QShortcut,
    scraper_config,
    webbrowser,
)
from app.mainwindow.ui_bootstrap_sections import (
    AUTO_COLLAPSE_HEIGHT,
    SEARCH_PANEL_COLLAPSED_TEXT,
    SEARCH_PANEL_EXPANDED_TEXT,
    add_filter_progress_section,
    add_header_section,
    add_manual_mode_section,
    add_results_section,
    add_search_panel_section,
    create_scroll_container,
    finalize_window_layout,
)
from ui.icons import set_button_icon


class UiBootstrapMixin:
    def _init_ui(self: Any):
        scroll, container, main_layout = create_scroll_container()
        add_header_section(self, main_layout)
        add_search_panel_section(self, main_layout)
        add_filter_progress_section(self, main_layout)
        # 수동 모드 안내는 바로 조치해야 하므로 결과 표 아래가 아니라 위에 둔다
        add_manual_mode_section(self, main_layout)
        add_results_section(self, main_layout)
        finalize_window_layout(self, scroll, container)

    def _toggle_search_panel(self: Any):
        """검색 패널 접기/펼치기 토글"""
        # isVisible()은 창이 아직 안 보일 때 False라서 isHidden()으로 판단한다
        self._set_search_panel_visible(self.search_panel.isHidden())

    def _set_search_panel_visible(self: Any, visible: bool):
        self.search_panel.setVisible(visible)
        self.btn_toggle_search.setText(
            SEARCH_PANEL_EXPANDED_TEXT if visible else SEARCH_PANEL_COLLAPSED_TEXT
        )
        self.btn_toggle_search.setChecked(visible)
        set_button_icon(
            self.btn_toggle_search, "chevron-up" if visible else "chevron-down"
        )

    def _collapse_search_panel_for_results(self: Any):
        """낮은 창에서는 결과가 나오면 검색 조건을 접어 표에 자리를 내준다."""
        if self.height() < AUTO_COLLAPSE_HEIGHT:
            self._set_search_panel_visible(False)

    def _search_from_shortcut(self: Any):
        # 접힌 채로 검색하면 어떤 조건인지, 어디가 틀렸는지 볼 수 없다
        self._set_search_panel_visible(True)
        self.search_panel._on_search()

    def _sync_flight_actions(self: Any):
        """결과 탭에서 고른 항공편이 있을 때만 행 동작 버튼을 켠다."""
        on_results = self.tabs.currentIndex() == 0
        selected = on_results and self.table.selected_flight_row() >= 0
        self.btn_open_flight.setEnabled(selected)
        self.btn_favorite_flight.setEnabled(selected)

    def _open_selected_flight(self: Any):
        row = self.table.selected_flight_row()
        if row >= 0:
            self._on_table_double_click(row, 0)

    def _favorite_selected_flight(self: Any):
        row = self.table.selected_flight_row()
        if self.tabs.currentIndex() == 0 and row >= 0:
            self._add_to_favorites(row)

    def _setup_shortcuts(self: Any):
        """키보드 단축키 설정"""
        shortcut_search = QShortcut(QKeySequence("Ctrl+Return"), self)
        shortcut_search.activated.connect(self._search_from_shortcut)

        shortcut_force_search = QShortcut(QKeySequence("Ctrl+Shift+Return"), self)
        shortcut_force_search.activated.connect(self._start_force_refresh_search)

        shortcut_refresh = QShortcut(QKeySequence("F5"), self)
        shortcut_refresh.activated.connect(self._apply_filter)

        shortcut_esc = QShortcut(QKeySequence("Escape"), self)
        shortcut_esc.activated.connect(self._on_escape)

        shortcut_filter = QShortcut(QKeySequence("Ctrl+F"), self)
        shortcut_filter.activated.connect(
            lambda: self.filter_panel.cb_airline_category.setFocus()
        )

        shortcut_toggle_panel = QShortcut(QKeySequence("Ctrl+Shift+F"), self)
        shortcut_toggle_panel.activated.connect(self._toggle_search_panel)

        shortcut_favorite = QShortcut(QKeySequence("Ctrl+D"), self)
        shortcut_favorite.activated.connect(self._favorite_selected_flight)

        # Ctrl+1~4: 결과 / 즐겨찾기 / 로그 / 검색 기록 탭으로 바로 이동
        for index in range(self.tabs.count()):
            shortcut_tab = QShortcut(QKeySequence(f"Ctrl+{index + 1}"), self)
            shortcut_tab.activated.connect(lambda i=index: self.tabs.setCurrentIndex(i))

    def _start_force_refresh_search(self: Any):
        """Start a one-shot cache-bypassing search from the shortcut."""
        if hasattr(self, "search_panel"):
            self._set_search_panel_visible(True)
            self.search_panel._on_force_refresh_search()

    def _on_table_double_click(self: Any, row, col):
        """테이블 더블클릭 - 현재 조건 검색 페이지 다시 열기."""
        flight = self.table.get_flight_at_row(row)
        if not flight:
            return

        origin = self.current_search_params.get("origin", "ICN")
        dest = self.current_search_params.get("dest", "NRT")
        dep = self.current_search_params.get("dep", "")
        ret = self.current_search_params.get("ret", "")
        cabin = (self.current_search_params.get("cabin_class") or "ECONOMY").upper()
        if cabin not in {"ECONOMY", "BUSINESS", "FIRST"}:
            cabin = "ECONOMY"

        try:
            adults = int(self.current_search_params.get("adults", 1))
        except Exception:
            adults = 1
        adults = max(1, adults)

        url = scraper_config.build_interpark_search_url(
            origin,
            dest,
            dep,
            ret or None,
            cabin=cabin,
            adults=adults,
            infant=int(self.current_search_params.get("infant", 0) or 0),
            child=int(self.current_search_params.get("child", 0) or 0),
        )

        webbrowser.open(url)
        self.log_viewer.append_log(
            f"브라우저에서 현재 조건 검색 열기: {flight.airline}"
        )

    # --- Favorites Tab ---
