"""UI/UX 흐름 회귀 테스트: 실제 MainWindow로 검색 → 결과/빈 상태/오류/취소 흐름을 확인한다.

설정 파일과 DB는 tmp_path로 격리한다.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QDate
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import QMessageBox, QPushButton

import config
from app.mainwindow.ui_bootstrap_sections import (
    INITIAL_EMPTY_TEXT,
    LOADING_EMPTY_TEXT,
    SEARCH_PANEL_COLLAPSED_TEXT,
    SEARCH_PANEL_EXPANDED_TEXT,
    WINDOW_MIN_HEIGHT,
    WINDOW_MIN_WIDTH,
)
from app.mainwindow.worker_lifecycle import CANCELLED_EMPTY_TEXT
from scraper_v2 import FlightResult
from storage.flight_database import FlightDatabase
from ui.dialogs_tools_shortcuts import SHORTCUT_ROWS


class _IdleWorker:
    """SearchWorker 대역: 시작만 기록하고 네트워크를 쓰지 않는다."""

    instances: list["_IdleWorker"] = []

    class _Signal:
        def __init__(self):
            self.slots = []

        def connect(self, slot):
            self.slots.append(slot)

    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs
        self.started = False
        self.cancelled = False
        self.running = False
        self.progress = self._Signal()
        self.finished = self._Signal()
        self.error = self._Signal()
        self.manual_mode_signal = self._Signal()
        _IdleWorker.instances.append(self)

    def start(self):
        self.started = True
        self.running = True

    def isRunning(self):
        return self.running

    def cancel(self):
        self.cancelled = True
        self.running = False

    def requestInterruption(self):
        return None

    def wait(self, *_):
        return True


@pytest.fixture
def window(qapp, tmp_path, monkeypatch):
    del qapp
    prefs_path = str(tmp_path / "user_preferences.json")
    db_path = str(tmp_path / "flight_data.db")
    real_prefs = config.PreferenceManager
    monkeypatch.setattr(
        config, "PreferenceManager", lambda *a, **k: real_prefs(filepath=prefs_path)
    )
    monkeypatch.setattr(
        "app.main_window.FlightDatabase", lambda *a, **k: FlightDatabase(db_path)
    )
    monkeypatch.setattr("app.mainwindow.search_single.SearchWorker", _IdleWorker)
    _IdleWorker.instances.clear()

    from app.main_window import MainWindow

    win = MainWindow()
    yield win
    win._alert_auto_timer.stop()
    win.db.close_all_connections()
    win.deleteLater()


def _placeholder(win) -> str:
    item = win.table.item(0, 0)
    return item.text() if item is not None else ""


def _set_route(win, origin="ICN", dest="NRT"):
    panel = win.search_panel
    panel.rb_intl.setChecked(True)
    panel._on_flight_type_changed()
    panel.cb_origin.setCurrentIndex(panel.cb_origin.findData(origin))
    panel.cb_dest.setCurrentIndex(panel.cb_dest.findData(dest))
    panel.date_dep.setDate(QDate.currentDate().addDays(14))
    panel.date_ret.setDate(QDate.currentDate().addDays(18))


def _flight(airline, price, **kwargs):
    return FlightResult(
        airline=airline,
        price=price,
        departure_time="10:00",
        arrival_time="12:30",
        **kwargs,
    )


def test_window_fits_small_screens_and_starts_with_guidance(window):
    min_size = window.minimumSize()
    assert min_size.width() <= 1024 and min_size.height() <= 680
    assert (min_size.width(), min_size.height()) == (
        WINDOW_MIN_WIDTH,
        WINDOW_MIN_HEIGHT,
    )
    # 첫 화면의 빈 표는 '결과 없음'이 아니라 무엇을 하면 되는지 안내한다
    assert _placeholder(window) == INITIAL_EMPTY_TEXT
    assert window.btn_cancel_search.isHidden()


def test_header_groups_rare_actions_into_more_menu(window):
    menu = window.btn_more.menu()
    assert menu is not None
    labels = [a.text() for a in menu.actions() if not a.isSeparator()]
    assert any("캘린더" in text for text in labels)
    assert any("저장" in text for text in labels)
    assert any("불러오기" in text for text in labels)
    assert any("단축키" in text for text in labels)
    # 아이콘만 있던 저장/불러오기/단축키 버튼은 헤더에서 빠졌다
    icon_only = {"💾", "📂", "⌨️"}
    assert not [
        b for b in window.findChildren(QPushButton) if b.text().strip() in icon_only
    ]
    # 설정 버튼은 하나만 남는다 (검색 패널의 중복 버튼 제거)
    settings_buttons = [
        b for b in window.findChildren(QPushButton) if "설정" == b.text().split()[-1]
    ]
    assert len(settings_buttons) == 1


def test_theme_menu_item_announces_target_theme(window):
    before_dark = window.is_dark_theme
    window._toggle_theme()
    assert window.is_dark_theme is not before_dark
    expected = "라이트 테마로 전환" if window.is_dark_theme else "다크 테마로 전환"
    assert expected in window.act_theme.text()
    assert window.act_theme.toolTip() == expected
    assert window.act_theme in window.btn_more.menu().actions()


def test_search_panel_fields_have_accessible_names(window):
    panel = window.search_panel
    assert panel.cb_origin.accessibleName() == "출발지"
    assert panel.cb_dest.accessibleName() == "도착지"
    assert panel.date_dep.accessibleName() == "가는 날"
    assert panel.spin_infant.accessibleName() == "유아 인원"
    assert panel.btn_swap.accessibleName()


def test_registered_shortcuts_match_help_dialog(window):
    keys = {s.key().toString() for s in window.findChildren(QShortcut)}
    for expected in (
        "Ctrl+Return",
        "Ctrl+Shift+Return",
        "Esc",
        "Ctrl+F",
        "Ctrl+Shift+F",
        "F5",
        "Ctrl+1",
        "Ctrl+4",
    ):
        assert expected in keys, expected
    help_keys = " ".join(key for key, _ in SHORTCUT_ROWS)
    assert "Ctrl + Shift + Enter" in help_keys
    assert "Ctrl + 1 ~ 4" in help_keys


def test_tab_shortcut_switches_tabs(window):
    shortcuts = {s.key().toString(): s for s in window.findChildren(QShortcut)}
    shortcuts["Ctrl+3"].activated.emit()
    assert window.tabs.currentIndex() == 2
    shortcuts["Ctrl+1"].activated.emit()
    assert window.tabs.currentIndex() == 0


def test_toggle_search_panel_uses_clear_verbs(window):
    assert window.btn_toggle_search.text() == SEARCH_PANEL_EXPANDED_TEXT
    window._toggle_search_panel()
    assert window.search_panel.isHidden()
    assert window.btn_toggle_search.text() == SEARCH_PANEL_COLLAPSED_TEXT
    window._toggle_search_panel()
    assert not window.search_panel.isHidden()
    assert window.btn_toggle_search.text() == SEARCH_PANEL_EXPANDED_TEXT


def test_search_flow_keeps_results_tab_and_shows_loading_then_results(window):
    _set_route(window)
    window.tabs.setCurrentIndex(3)

    window.search_panel._on_search()

    assert len(_IdleWorker.instances) == 1
    worker = _IdleWorker.instances[0]
    assert worker.started
    assert worker.args[:2] == ("ICN", "NRT")
    # 검색 중: 결과 탭 유지 + 로딩 안내 + 취소 버튼 노출 + 검색 버튼 비활성
    assert window.tabs.currentIndex() == 0
    assert _placeholder(window) == LOADING_EMPTY_TEXT
    assert not window.btn_cancel_search.isHidden()
    assert not window.search_panel.btn_search.isEnabled()

    window._search_finished([_flight("B항공", 250_000), _flight("A항공", 180_000)])

    assert window.btn_cancel_search.isHidden()
    assert window.search_panel.btn_search.isEnabled()
    assert window.tabs.currentIndex() == 0
    assert window.table.rowCount() == 2
    assert "A항공" in window.table.item(0, 0).text()
    assert "최저 180,000원" in window.result_summary_label.text()


def test_empty_search_shows_inline_guidance_without_modal(window, monkeypatch):
    def _no_modal(*_a, **_k):
        raise AssertionError("결과 0건은 모달 없이 표 안내로 보여준다")

    monkeypatch.setattr(QMessageBox, "information", _no_modal)
    _set_route(window)
    window.search_panel._on_search()

    window._search_finished([])

    assert window.btn_cancel_search.isHidden()
    assert "검색 조건을 확인해주세요" in _placeholder(window)
    assert "결과 없음" in window.result_summary_label.text()


def test_search_error_leaves_actionable_message_in_table(window, monkeypatch):
    monkeypatch.setattr(
        QMessageBox, "critical", lambda *a, **k: QMessageBox.StandardButton.Ok
    )
    _set_route(window)
    window.search_panel._on_search()

    window._search_error("network error: connection reset")

    assert window.btn_cancel_search.isHidden()
    assert "네트워크" in _placeholder(window)
    assert window.search_panel.btn_search.isEnabled()


def test_cancel_button_stops_search_without_confirmation(window, monkeypatch):
    def _no_question(*_a, **_k):
        raise AssertionError("취소 버튼은 확인 창 없이 바로 취소한다")

    monkeypatch.setattr(QMessageBox, "question", _no_question)
    _set_route(window)
    window.search_panel._on_search()
    worker = _IdleWorker.instances[-1]
    window.worker = worker

    window.btn_cancel_search.click()

    assert worker.cancelled
    assert window.btn_cancel_search.isHidden()
    assert window.progress_bar.format() == "검색 취소됨"
    assert _placeholder(window) == CANCELLED_EMPTY_TEXT
    assert window.search_panel.btn_search.isEnabled()


def test_escape_still_asks_before_cancelling(window, monkeypatch):
    asked = []

    def _answer_no(*_a, **_k):
        asked.append(True)
        return QMessageBox.StandardButton.No

    monkeypatch.setattr(QMessageBox, "question", _answer_no)
    _set_route(window)
    window.search_panel._on_search()
    worker = _IdleWorker.instances[-1]
    window.worker = worker

    window._on_escape()

    assert asked
    assert not worker.cancelled
    assert not window.btn_cancel_search.isHidden()


def test_validation_error_moves_focus_to_offending_field(window, monkeypatch):
    monkeypatch.setattr(
        QMessageBox, "warning", lambda *a, **k: QMessageBox.StandardButton.Ok
    )
    focused = []
    monkeypatch.setattr(
        window.search_panel, "_focus_field", lambda widget: focused.append(widget)
    )
    _set_route(window, "ICN", "ICN")

    window.search_panel._on_search()

    assert focused == [window.search_panel.cb_dest]
    assert _IdleWorker.instances == []

    _set_route(window)
    window.search_panel.spin_adults.setValue(1)
    window.search_panel.spin_infant.setValue(2)
    window.search_panel._on_search()

    assert focused[-1] is window.search_panel.spin_infant
    assert _IdleWorker.instances == []


def test_restored_dates_are_future_dates(window):
    # 검색 흐름 보존: 과거 날짜는 입력 단계에서 막힌다
    yesterday = QDate.currentDate().addDays(-1)
    window.search_panel.date_dep.setDate(yesterday)
    assert window.search_panel.date_dep.date() >= QDate.currentDate()
