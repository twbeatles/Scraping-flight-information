"""테마 토큰·배치·결과 행 동작 회귀 테스트 (2026-12-24 UI/UX 개편)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from scraper_v2 import FlightResult
from tests.test_ui_flow import _flight, _set_route, window  # noqa: F401
from ui.components_primitives import AirportComboBox, MaxPriceSpinBox
from ui.components_result_table import ResultTable
from ui.dialogs import (
    CalendarViewDialog,
    CombinationSelectorDialog,
    MultiDestDialog,
    MultiDestResultDialog,
)
from ui.icons import ICON_NAMES, make_icon
from ui.styles import DARK_THEME, LIGHT_THEME, theme_for
from ui.theme_qss import ASSET_DIR
from ui.theme_tokens import DARK_TOKENS, LIGHT_TOKENS

ROOT = Path(__file__).resolve().parents[1]


def _luminance(color: str) -> float:
    def channel(value: float) -> float:
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

    c = QColor(color)
    return (
        0.2126 * channel(c.redF())
        + 0.7152 * channel(c.greenF())
        + 0.0722 * channel(c.blueF())
    )


def _contrast(a: str, b: str) -> float:
    high, low = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


@pytest.mark.parametrize("tokens", [DARK_TOKENS, LIGHT_TOKENS], ids=["dark", "light"])
def test_text_tokens_meet_wcag_aa(tokens):
    pairs = [
        ("text", "bg"),
        ("text", "surface"),
        ("text", "selection"),
        ("muted", "bg"),
        ("muted", "surface"),
        ("warning", "surface"),
        ("warning", "row_alt"),
        ("warning", "selection"),
        ("success", "surface"),
        ("success", "success_soft"),
        ("on_accent", "accent"),
        ("on_accent", "accent_hover"),
        ("on_accent", "accent_pressed"),
        ("muted", "accent_soft"),
    ]
    for fg, bg in pairs:
        assert _contrast(tokens[fg], tokens[bg]) >= 4.5, (fg, bg)
    # 입력란 테두리와 포커스 표시는 3:1 이상
    for fg in ("control_border", "accent"):
        assert _contrast(tokens[fg], tokens["surface"]) >= 3.0, fg


def test_theme_qss_is_fully_resolved_and_assets_exist():
    assert set(DARK_TOKENS) == set(LIGHT_TOKENS)
    for theme in (DARK_THEME, LIGHT_THEME):
        assert not re.search(r"@[a-z_]+", theme)
        urls = re.findall(r"url\(fbassets:([^)]+)\)", theme)
        assert urls
        for name in urls:
            assert (ASSET_DIR / name).is_file(), name


def test_ui_code_has_no_hardcoded_colors():
    for path in [*ROOT.glob("ui/**/*.py"), *ROOT.glob("app/**/*.py")]:
        if path.name == "theme_tokens.py":
            continue
        assert not re.search(
            r"[\"' ]#[0-9a-fA-F]{6}\b", path.read_text(encoding="utf-8")
        ), path


def test_every_icon_renders(qapp):
    del qapp
    for name in ICON_NAMES:
        image = make_icon(name, "#000000").pixmap(16, 16).toImage()
        assert any(
            image.pixelColor(x, y).alpha() > 0
            for x in range(image.width())
            for y in range(image.height())
        ), name


def test_specs_bundle_theme_assets_and_svg():
    for spec in ("FlightBot_v2.5.spec", "FlightBot_Simple.spec", "flight_bot.spec"):
        text = (ROOT / spec).read_text(encoding="utf-8")
        for needed in ("ui/assets", "PySide6.QtSvg", "ui.theme_qss", "ui.theme_tokens"):
            assert needed in text, (spec, needed)


def test_dialog_follows_parent_theme(qapp):
    del qapp

    class _Window(QWidget):
        is_dark_theme = False

    parent = _Window()
    assert theme_for(QWidget(parent)) == LIGHT_THEME
    parent.is_dark_theme = True
    assert theme_for(QWidget(parent)) == DARK_THEME


def test_results_are_visible_without_scrolling_on_small_laptop(window):  # noqa: F811
    window.resize(1366, 768)
    window.show()
    _set_route(window)
    window.search_panel._on_search()
    assert not window.search_status_row.isHidden()
    window._search_finished([_flight(f"항공{i}", 100_000 + i) for i in range(30)])
    QApplication.processEvents()

    assert window.search_panel.isHidden()  # 낮은 창에서는 검색 조건을 접는다
    assert window.search_status_row.isHidden()
    assert window.centralWidget().verticalScrollBar().maximum() == 0
    assert window.table.viewport().height() // window.table.rowHeight(0) >= 10
    assert window.table.horizontalScrollBar().maximum() == 0

    # 실제 워커처럼 끝난 상태로 둔다 (실행 중이면 안내 모달이 열려 테스트가 멈춘다)
    window.worker.running = False
    # 단축키로 다시 검색하면 조건이 보이는 상태로 돌아온다
    window._search_from_shortcut()
    assert not window.search_panel.isHidden()


def test_progress_message_is_visible_while_busy(window):  # noqa: F811
    window.progress_bar.setRange(0, 0)
    window.progress_bar.setFormat("API 결과 확인 중")
    assert window.progress_label.text() == "API 결과 확인 중"


def test_row_actions_follow_selection(window, monkeypatch):  # noqa: F811
    opened: list[str] = []
    monkeypatch.setattr(
        "app.mainwindow.ui_bootstrap.webbrowser.open", lambda url: opened.append(url)
    )
    _set_route(window)
    window.search_panel.spin_child.setValue(1)
    window.search_panel._on_search()
    assert not window.btn_open_flight.isEnabled()
    window._search_finished([_flight("A항공", 100_000), _flight("B항공", 200_000)])
    assert not window.btn_open_flight.isEnabled()

    window.table.selectRow(1)
    assert window.btn_open_flight.isEnabled() and window.btn_favorite_flight.isEnabled()
    window.tabs.setCurrentIndex(1)
    assert not window.btn_open_flight.isEnabled()
    window.tabs.setCurrentIndex(0)
    window.btn_open_flight.click()
    # 검색한 인원 그대로 연다 (소아를 빠뜨리면 다른 가격이 보인다)
    assert len(opened) == 1 and "child=1" in opened[0]

    QTest.keyClick(window.table, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    assert "B항공" in QApplication.clipboard().text()
    QTest.keyClick(window.table, Qt.Key.Key_Return)
    assert len(opened) == 2

    # 필터로 목록이 바뀌면 선택이 다른 항공편으로 넘어가지 않고 풀린다
    window._apply_filter()
    assert not window.btn_open_flight.isEnabled()


def test_first_row_height_resets_after_placeholder(qapp):
    del qapp
    table = ResultTable()
    table.update_data([])
    table.update_data([_flight("A", 1), _flight("B", 2)])
    assert table.rowHeight(0) == table.rowHeight(1)


def test_airport_combo_finds_by_korean_name(qapp):
    del qapp
    combo = AirportComboBox()
    combo.addItem("ICN (인천)", "ICN")
    combo.addItem("KIX (오사카 간사이)", "KIX")
    completer = combo.completer()
    assert completer is not None
    completer.setCompletionPrefix("오사카")
    assert completer.completionCount() == 1
    assert completer.currentCompletion().startswith("KIX")


def test_max_price_reads_unlimited_and_accepts_typing(qapp):
    del qapp
    spin = MaxPriceSpinBox(9999)
    assert spin.text() == "제한 없음"
    spin.selectAll()
    QTest.keyClicks(spin, "35")
    assert spin.value() == 35
    assert spin.text() == "35만"
    spin.setValue(9999)
    assert spin.text() == "제한 없음"


def test_calendar_opens_on_first_priced_month(qapp):
    del qapp
    target = QDate.currentDate().addMonths(2)
    dialog = CalendarViewDialog({target.toString("yyyyMMdd"): (199_000, "A")})
    assert dialog.calendar.monthShown() == target.month()
    assert dialog.calendar.yearShown() == target.year()


def test_calendar_pick_keeps_searched_route(window):  # noqa: F811
    class _Worker:
        origin, dest, return_offset = "ICN", "KIX", 3
        adults, child, infant, cabin_class = 2, 0, 0, "ECONOMY"

        def isRunning(self):
            return False

    _set_route(window)
    window.date_worker = _Worker()
    picked = QDate.currentDate().addDays(20)
    window._on_calendar_date_selected(picked.toString("yyyyMMdd"))

    params = window.search_panel.get_search_params()
    assert (params["dest"], params["adults"]) == ("KIX", 2)
    assert params["ret"] == picked.addDays(3).toString("yyyyMMdd")
    window.date_worker = None


def test_multi_dest_result_ranks_by_benefit_price(qapp):
    del qapp
    benefit = FlightResult("A", 200_000, "10:00", "12:00", benefit_price=90_000)
    plain = FlightResult("B", 100_000, "10:00", "12:00")
    dialog = MultiDestResultDialog({"NRT": [plain], "KIX": [benefit]})
    dest, price = dialog.table.item(0, 0), dialog.table.item(0, 1)
    assert dest is not None and dest.text().startswith("KIX")
    assert price is not None and price.text() == "90,000원"


def test_multi_dest_dialog_guides_selection_count(qapp):
    del qapp
    dialog = MultiDestDialog()
    boxes = [box for box in dialog.dest_checkboxes.values() if box.isEnabled()]
    assert not dialog.btn_search.isEnabled()
    for box in boxes[:2]:
        box.setChecked(True)
    assert dialog.btn_search.isEnabled()
    for box in boxes[:6]:
        box.setChecked(True)
    assert not dialog.btn_search.isEnabled()
    assert "최대 5곳" in dialog.lbl_selected.text()


def test_combination_summary_uses_real_line_break(qapp):
    del qapp
    flight = _flight("A", 100_000)
    dialog = CombinationSelectorDialog([flight], [flight])
    dialog._on_outbound_selected(0)
    dialog._on_return_selected(0)
    assert "\n" in dialog.lbl_summary.text() and "\\n" not in dialog.lbl_summary.text()
