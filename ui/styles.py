"""Theme exports."""

from typing import Any

from ui.styles_dark import DARK_THEME
from ui.styles_light import LIGHT_THEME
from ui.theme_tokens import is_dark_widget

MODERN_THEME = DARK_THEME


def theme_for(widget: Any) -> str:
    """다이얼로그가 부모 창과 같은 테마를 쓰도록 QSS를 고른다."""

    return DARK_THEME if is_dark_widget(widget) else LIGHT_THEME


__all__ = [
    "DARK_THEME",
    "LIGHT_THEME",
    "MODERN_THEME",
    "theme_for",
]
