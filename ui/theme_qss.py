"""다크/라이트가 함께 쓰는 QSS 템플릿 (SRP: 토큰 -> QSS 섹션 변환).

테마별 QSS를 따로 두면 한쪽에만 있는 규칙이 생긴다. 규칙은 여기 한 번만 쓰고
색 차이는 `ui.theme_tokens`에서 온다.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QDir

from ui.theme_tokens import FONT_FAMILIES

ASSET_PREFIX = "fbassets"
ASSET_DIR = Path(__file__).resolve().parent / "assets"
# QSS의 url()은 data URI를 읽지 못하므로 화살표·체크 표시는 PNG 파일로 둔다.
QDir.setSearchPaths(ASSET_PREFIX, [str(ASSET_DIR)])

_FONT = ", ".join(f"'{family}'" for family in FONT_FAMILIES)

_TEMPLATES: dict[str, str] = {
    "BASE": """
/* ===== Base ===== */
QWidget {
    color: @text;
    font-family: @font;
    font-size: 14px;
}
QMainWindow, QDialog { background-color: @bg; }
QWidget:disabled { color: @disabled; }
QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
""",
    "TYPOGRAPHY": """
/* ===== Typography ===== */
QLabel { background: transparent; }
QLabel#title { font-size: 20px; font-weight: 700; }
QLabel#subtitle { font-size: 13px; color: @muted; }
QLabel#result_summary { font-size: 14px; }
QLabel#section_title { font-size: 15px; font-weight: 700; }
QLabel#field_label { font-size: 12px; color: @muted; }
QLabel#filter_label { font-size: 13px; color: @muted; }
QLabel#recommendation { font-size: 16px; font-weight: 700; color: @success; }
QLabel#warning_note { font-size: 13px; color: @warning; }
QLabel#key_cap {
    background-color: @input;
    border: 1px solid @border;
    border-radius: 4px;
    padding: 4px 8px;
    font-size: 13px;
    font-weight: 600;
}
""",
    "CARDS": """
/* ===== Panels ===== */
QFrame#card, QFrame#summary_panel {
    background-color: @surface;
    border: 1px solid @border;
    border-radius: 8px;
}
QFrame#manual_banner {
    background-color: @accent_soft;
    border: 1px solid @accent;
    border-radius: 8px;
}
QFrame#v_separator { background-color: @border; border: none; max-width: 1px; }
""",
    "INPUT": """
/* ===== Inputs ===== */
QComboBox, QDateEdit, QSpinBox, QLineEdit {
    background-color: @input;
    color: @text;
    border: 1px solid @control_border;
    border-radius: 6px;
    padding: 4px 8px;
    min-height: 24px;
    selection-background-color: @accent;
    selection-color: @on_accent;
}
QDateEdit, QSpinBox { max-height: 24px; }
QComboBox:hover, QDateEdit:hover, QSpinBox:hover, QLineEdit:hover {
    border-color: @accent;
}
QComboBox:focus, QDateEdit:focus, QSpinBox:focus, QLineEdit:focus {
    border: 2px solid @accent;
    padding: 3px 7px;
}
QComboBox:disabled, QDateEdit:disabled, QSpinBox:disabled, QLineEdit:disabled {
    background-color: @bg;
    color: @disabled;
    border-color: @border;
}
QComboBox QLineEdit, QComboBox QLineEdit:focus {
    border: none;
    padding: 0;
    background: transparent;
}
QComboBox::drop-down, QDateEdit::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: center right;
    border: none;
    width: 24px;
}
QComboBox::down-arrow, QDateEdit::down-arrow {
    image: url(fbassets:chevron-down-@name.png);
    width: 12px;
    height: 12px;
}
QSpinBox::up-button, QSpinBox::down-button {
    subcontrol-origin: border;
    border: none;
    width: 22px;
}
QSpinBox::up-button { subcontrol-position: top right; margin-top: 2px; }
QSpinBox::down-button { subcontrol-position: bottom right; margin-bottom: 2px; }
QSpinBox::up-button:hover, QSpinBox::down-button:hover { background: @hover; }
QSpinBox::up-arrow {
    image: url(fbassets:chevron-up-@name.png); width: 10px; height: 10px;
}
QSpinBox::down-arrow {
    image: url(fbassets:chevron-down-@name.png); width: 10px; height: 10px;
}
QComboBox QAbstractItemView, QListView#airport_popup {
    background-color: @surface;
    color: @text;
    border: 1px solid @control_border;
    selection-background-color: @selection;
    selection-color: @text;
    padding: 4px;
    outline: none;
}
""",
    "CHECKBOXES": """
/* ===== Checkboxes ===== */
QCheckBox {
    spacing: 8px;
    background: transparent;
    border: 1px solid transparent;
    border-radius: 4px;
    padding: 2px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid @control_border;
    background-color: @input;
}
QCheckBox::indicator:hover, QCheckBox::indicator:focus { border-color: @accent; }
QCheckBox::indicator:checked {
    background-color: @accent;
    border-color: @accent;
    image: url(fbassets:check-@name.png);
}
QCheckBox::indicator:disabled { border-color: @border; background-color: @bg; }
QCheckBox:focus { border-color: @accent; }
""",
    "RADIO": """
/* ===== Radio buttons ===== */
QRadioButton {
    spacing: 6px;
    background: transparent;
    border: 1px solid transparent;
    border-radius: 4px;
    padding: 2px;
}
QRadioButton::indicator {
    width: 16px;
    height: 16px;
    border-radius: 9px;
    border: 1px solid @control_border;
    background-color: @input;
}
QRadioButton::indicator:hover { border-color: @accent; }
QRadioButton::indicator:checked {
    border: 1px solid @accent;
    background-color: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
        stop:0 @accent, stop:0.55 @accent, stop:0.62 @input, stop:1 @input);
}
QRadioButton:focus { border-color: @accent; }
""",
    "BUTTONS": """
/* ===== Buttons: 기본은 중립, 화면마다 주 동작 하나만 primary_btn ===== */
QPushButton {
    background-color: @surface;
    color: @text;
    border: 1px solid @control_border;
    border-radius: 6px;
    padding: 5px 14px;
    min-height: 22px;
    font-size: 13px;
    font-weight: 600;
}
QPushButton:hover { background-color: @hover; border-color: @accent; }
QPushButton:pressed { background-color: @selection; }
QPushButton:focus { border: 2px solid @accent; padding: 4px 13px; }
QPushButton:disabled {
    background-color: transparent;
    color: @disabled;
    border-color: @border;
}
QPushButton#tool_btn, QPushButton#secondary_btn {
    background-color: transparent;
    border-color: @border;
}
QPushButton#tool_btn:hover, QPushButton#secondary_btn:hover {
    background-color: @hover;
    border-color: @accent;
}
QPushButton#tool_btn:focus, QPushButton#secondary_btn:focus {
    border-color: @accent;
}
QPushButton#icon_btn { padding: 5px; }
QPushButton#icon_btn:focus { padding: 4px; }
QPushButton::menu-indicator {
    image: url(fbassets:chevron-down-@name.png);
    subcontrol-position: center right;
    right: 8px;
    width: 10px;
    height: 10px;
}
QPushButton#menu_btn { padding-right: 26px; }
QPushButton#primary_btn, QPushButton#manual_btn, QMessageBox QPushButton:default {
    background-color: @accent;
    color: @on_accent;
    border: 1px solid @accent;
    font-weight: 700;
}
QPushButton#primary_btn { font-size: 14px; }
QPushButton#primary_btn:hover, QPushButton#manual_btn:hover,
QMessageBox QPushButton:default:hover {
    background-color: @accent_hover;
    border-color: @accent_hover;
}
QPushButton#primary_btn:pressed, QPushButton#manual_btn:pressed {
    background-color: @accent_pressed;
}
QPushButton#primary_btn:focus, QPushButton#manual_btn:focus {
    border: 2px solid @text;
}
QPushButton#primary_btn:disabled {
    background-color: @accent_soft;
    color: @muted;
    border-color: @border;
}
""",
    "TABLE": """
/* ===== Tables ===== */
QTableWidget {
    background-color: @surface;
    alternate-background-color: @row_alt;
    border: 1px solid @border;
    border-radius: 6px;
    gridline-color: @border;
    selection-background-color: @selection;
    selection-color: @text;
    font-size: 13px;
}
QTableWidget:focus { border-color: @accent; }
QTableWidget::item { padding: 2px 8px; }
QTableWidget::item:hover { background-color: @hover; }
QTableWidget::item:selected { background-color: @selection; color: @text; }
QHeaderView { background-color: @surface; }
QHeaderView::section {
    background-color: @surface;
    color: @muted;
    padding: 7px 8px;
    border: none;
    border-bottom: 1px solid @control_border;
    font-weight: 600;
    font-size: 12px;
}
QHeaderView::section:hover { color: @text; }
QHeaderView::up-arrow {
    image: url(fbassets:chevron-up-@name.png); width: 10px; height: 10px;
    subcontrol-position: center right;
}
QHeaderView::down-arrow {
    image: url(fbassets:chevron-down-@name.png); width: 10px; height: 10px;
    subcontrol-position: center right;
}
QTableCornerButton::section { background-color: @surface; border: none; }
""",
    "SCROLLBARS": """
/* ===== Scrollbars ===== */
QScrollBar:vertical { border: none; background: transparent; width: 12px; }
QScrollBar:horizontal { border: none; background: transparent; height: 12px; }
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {
    background: @control_border;
    border-radius: 4px;
    margin: 2px;
}
QScrollBar::handle:vertical { min-height: 32px; }
QScrollBar::handle:horizontal { min-width: 32px; }
QScrollBar::handle:hover { background: @accent; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
""",
    "TAB": """
/* ===== Tabs ===== */
QTabWidget::pane { border: none; border-top: 1px solid @border; }
QTabBar { background: transparent; }
QTabBar::tab {
    background: transparent;
    color: @muted;
    padding: 7px 16px;
    border: none;
    border-bottom: 2px solid transparent;
    font-size: 13px;
    font-weight: 600;
}
QTabBar::tab:selected { color: @text; border-bottom: 2px solid @accent; }
QTabBar::tab:hover:!selected { color: @text; background: @hover; }
QTabBar::tab:focus { color: @accent; }
""",
    "LOG": """
/* ===== Log view ===== */
QTextEdit#log_view {
    background-color: @surface;
    color: @muted;
    border: 1px solid @border;
    border-radius: 6px;
    font-size: 13px;
    padding: 8px;
    selection-background-color: @selection;
    selection-color: @text;
}
""",
    "PROGRESS": """
/* ===== Progress ===== */
QProgressBar {
    background: @border;
    border: none;
    border-radius: 3px;
    max-height: 6px;
    min-height: 6px;
}
QProgressBar::chunk { background: @accent; border-radius: 3px; }
""",
    "MENU": """
/* ===== Menus ===== */
QMenu {
    background-color: @surface;
    color: @text;
    border: 1px solid @control_border;
    padding: 4px;
}
QMenu::item { padding: 7px 24px 7px 14px; border-radius: 4px; }
QMenu::item:selected { background-color: @selection; }
QMenu::item:disabled { color: @disabled; }
QMenu::separator { height: 1px; background: @border; margin: 4px 8px; }
""",
    "TOOLTIPS": """
/* ===== Tooltips ===== */
QToolTip {
    background-color: @surface;
    color: @text;
    border: 1px solid @control_border;
    padding: 6px 8px;
    font-size: 12px;
}
""",
    "LIST": """
/* ===== Lists ===== */
QListWidget {
    background-color: @surface;
    alternate-background-color: @row_alt;
    border: 1px solid @border;
    border-radius: 6px;
    padding: 4px;
}
QListWidget:focus { border-color: @accent; }
QListWidget::item { padding: 7px 8px; border-radius: 4px; }
QListWidget::item:hover { background-color: @hover; }
QListWidget::item:selected { background-color: @selection; color: @text; }
""",
    "STATUS": """
/* ===== Status bar ===== */
QStatusBar {
    background-color: @surface;
    color: @muted;
    border-top: 1px solid @border;
    font-size: 12px;
}
""",
    "GROUPBOX": """
/* ===== Group boxes ===== */
QGroupBox {
    background-color: @surface;
    border: 1px solid @border;
    border-radius: 8px;
    margin-top: 24px;
    padding: 6px;
    font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 2px;
    top: 2px;
    color: @text;
}
""",
    "CALENDAR": """
/* ===== Calendar ===== */
QCalendarWidget QWidget#qt_calendar_navigationbar { background-color: @surface; }
QCalendarWidget QToolButton {
    color: @text;
    background: transparent;
    border: none;
    border-radius: 4px;
    padding: 5px 8px;
    font-weight: 600;
}
QCalendarWidget QToolButton:hover { background-color: @hover; }
QCalendarWidget QToolButton::menu-indicator { image: none; }
QToolButton#qt_calendar_prevmonth {
    qproperty-icon: url(fbassets:chevron-left-@name.png);
}
QToolButton#qt_calendar_nextmonth {
    qproperty-icon: url(fbassets:chevron-right-@name.png);
}
QCalendarWidget QAbstractItemView {
    background-color: @surface;
    alternate-background-color: @surface;
    color: @text;
    selection-background-color: @accent;
    selection-color: @on_accent;
    outline: none;
}
QCalendarWidget QAbstractItemView:disabled { color: @disabled; }
""",
}

SECTION_NAMES = tuple(_TEMPLATES)


def build_sections(tokens: dict[str, str]) -> dict[str, str]:
    """토큰을 채운 섹션별 QSS. 긴 이름부터 바꿔 접두어가 겹쳐도 안전하다."""

    values = {**tokens, "font": _FONT}
    sections: dict[str, str] = {}
    for name, template in _TEMPLATES.items():
        text = template
        for key in sorted(values, key=len, reverse=True):
            text = text.replace(f"@{key}", values[key])
        sections[name] = text
    return sections
