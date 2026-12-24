"""버튼용 선 아이콘 (24px 격자, 굵기 2). 테마가 바뀌면 `refresh_icons`로 다시 칠한다."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QByteArray, QRectF, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QAbstractButton

from ui.theme_tokens import tokens_for

_PATHS: dict[str, str] = {
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 4 6 4 9s-1 6-4 9c-3-3-4-6-4-9s1-6 4-9z"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "bell": '<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4zM10 21h4"/>',
    "settings": '<path d="M4 7h9M19 7h1M4 17h1M11 17h9"/><circle cx="16" cy="7" r="3"/><circle cx="8" cy="17" r="3"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M16 16l5 5"/>',
    "refresh": '<path d="M20 11a8 8 0 1 0-2 6M20 4v7h-7"/>',
    "swap": '<path d="M4 8h16M16 4l4 4-4 4M20 16H4M8 12l-4 4 4 4"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "bookmark": '<path d="M6 3h12v18l-6-5-6 5z"/>',
    "star": '<path d="M12 3l2.8 5.7 6.2.9-4.5 4.4 1.1 6.2L12 17.3l-5.6 2.9 1.1-6.2L3 9.6l6.200-.9z"/>',
    "external": '<path d="M14 4h6v6M20 4l-9 9M18 14v6H4V6h6"/>',
    "download": '<path d="M12 4v11M7 11l5 5 5-5M4 20h16"/>',
    "copy": '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M15 9V4H4v11h5"/>',
    "stop": '<rect x="6" y="6" width="12" height="12" rx="1"/>',
    "trash": '<path d="M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14M10 11v6M14 11v6"/>',
    "reset": '<path d="M4 11a8 8 0 1 1 2 6M4 4v7h7"/>',
    "chevron-up": '<path d="M5 15l7-7 7 7"/>',
    "chevron-down": '<path d="M5 9l7 7 7-7"/>',
}

_PRIMARY_NAMES = {"primary_btn", "manual_btn"}
_SIZE = 16
_TEXT_GAP = 4
ICON_NAMES = tuple(_PATHS)


def make_icon(name: str, color: str, size: int = 16, gap: int = 0) -> QIcon:
    """gap은 글자와 띄울 오른쪽 여백 (QPushButton에는 아이콘 간격 설정이 없다)."""

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="2" stroke-linecap="round" '
        f'stroke-linejoin="round">{_PATHS[name]}</svg>'
    )
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    icon = QIcon()
    for scale in (1, 2, 3):
        pixmap = QPixmap((size + gap) * scale, size * scale)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        renderer.render(painter, QRectF(0, 0, size * scale, size * scale))
        painter.end()
        pixmap.setDevicePixelRatio(scale)
        icon.addPixmap(pixmap)
    return icon


def set_button_icon(button: QAbstractButton, name: str) -> None:
    button.setProperty("fb_icon", name)
    _tint(button)


def _tint(button: QAbstractButton) -> None:
    name = button.property("fb_icon")
    if not name:
        return
    tokens = tokens_for(button)
    role = "on_accent" if button.objectName() in _PRIMARY_NAMES else "text"
    gap = _TEXT_GAP if button.text() else 0
    button.setIconSize(QSize(_SIZE + gap, _SIZE))
    button.setIcon(make_icon(str(name), tokens[role], _SIZE, gap))


def refresh_icons(root: Any) -> None:
    for button in root.findChildren(QAbstractButton):
        _tint(button)
