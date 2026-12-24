"""ui/assets의 QSS용 PNG(화살표·체크)를 테마 토큰 색으로 다시 만든다.

토큰의 muted/text/on_accent 색을 바꿨을 때만 실행한다: python scripts/build_ui_glyphs.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QPointF, Qt  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QColor,
    QGuiApplication,
    QPainter,
    QPen,
    QPixmap,
    QPolygonF,
)

from ui.theme_tokens import DARK_TOKENS, LIGHT_TOKENS  # noqa: E402

GLYPHS = {
    "chevron-down": ("muted", [(2, 4), (6, 8), (10, 4)]),
    "chevron-up": ("muted", [(2, 8), (6, 4), (10, 8)]),
    "chevron-left": ("text", [(8, 2), (4, 6), (8, 10)]),
    "chevron-right": ("text", [(4, 2), (8, 6), (4, 10)]),
    "check": ("on_accent", [(2, 6), (5, 9), (10, 3)]),
}


def main() -> int:
    app = QGuiApplication.instance() or QGuiApplication([])
    del app
    out = ROOT / "ui" / "assets"
    out.mkdir(exist_ok=True)
    for tokens in (DARK_TOKENS, LIGHT_TOKENS):
        for name, (role, points) in GLYPHS.items():
            for scale, suffix in ((1, ""), (2, "@2x")):
                pixmap = QPixmap(12 * scale, 12 * scale)
                pixmap.fill(Qt.GlobalColor.transparent)
                painter = QPainter(pixmap)
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                painter.scale(scale, scale)
                pen = QPen(QColor(tokens[role]), 1.8)
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                painter.setPen(pen)
                painter.drawPolyline(QPolygonF([QPointF(x, y) for x, y in points]))
                painter.end()
                pixmap.save(str(out / f"{name}-{tokens['name']}{suffix}.png"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
