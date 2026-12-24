"""색 토큰의 단일 출처. 위젯 코드와 QSS는 여기 이름만 쓰고 색상 값을 직접 쓰지 않는다."""

from __future__ import annotations

from typing import Any

FONT_FAMILIES = ["Pretendard", "Malgun Gothic", "Segoe UI"]

DARK_TOKENS: dict[str, str] = {
    "name": "dark",
    "bg": "#0d1220",
    "surface": "#151c2e",
    "input": "#1c2539",
    "border": "#2c3853",
    "control_border": "#687a9e",
    "text": "#e6ebf5",
    "muted": "#a3b0c8",
    "disabled": "#6b7894",
    "accent": "#22d3ee",
    "accent_hover": "#67e8f9",
    "accent_pressed": "#0eb5d0",
    "on_accent": "#06202a",
    "accent_soft": "#143447",
    "hover": "#222d45",
    "selection": "#1f4a63",
    "row_alt": "#182034",
    "success": "#4ade80",
    "success_soft": "#16352f",
    "warning": "#fbbf24",
    "danger": "#f87171",
}

LIGHT_TOKENS: dict[str, str] = {
    "name": "light",
    "bg": "#f4f6fa",
    "surface": "#ffffff",
    "input": "#ffffff",
    "border": "#d8dee8",
    "control_border": "#8390a5",
    "text": "#1a2433",
    "muted": "#55637a",
    "disabled": "#8b96a8",
    "accent": "#2563eb",
    "accent_hover": "#1d4ed8",
    "accent_pressed": "#1e40af",
    "on_accent": "#ffffff",
    "accent_soft": "#e3ecfd",
    "hover": "#eaeff8",
    "selection": "#d3e2fd",
    "row_alt": "#f8fafd",
    "success": "#146c35",
    "success_soft": "#e4f5ea",
    "warning": "#92550a",
    "danger": "#b91c1c",
}


def is_dark_widget(widget: Any) -> bool:
    """위젯이 속한 창의 테마. 부모 창에 테마 정보가 없으면 다크로 본다."""

    current = widget
    while current is not None:
        flag = getattr(current, "is_dark_theme", None)
        if isinstance(flag, bool):
            return flag
        parent = getattr(current, "parentWidget", None)
        current = parent() if callable(parent) else None
    return True


def tokens_for(widget: Any) -> dict[str, str]:
    return DARK_TOKENS if is_dark_widget(widget) else LIGHT_TOKENS
