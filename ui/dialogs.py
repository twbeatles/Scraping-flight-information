"""Facade exports for UI dialogs."""

from ui.dialogs_base import (
    MAX_DATE_RANGE_DAYS,
    MAX_MULTI_DESTINATIONS,
    _validate_route_and_dates,
)
from ui.dialogs_calendar import CalendarViewDialog
from ui.dialogs_combination import CombinationSelectorDialog
from ui.dialogs_search import (
    DateRangeDialog,
    DateRangeResultDialog,
    MultiDestDialog,
    MultiDestResultDialog,
)
from ui.dialogs_tools import (
    PriceAlertDialog,
    SettingsDialog,
    ShortcutsDialog,
)

__all__ = [
    "MAX_MULTI_DESTINATIONS",
    "MAX_DATE_RANGE_DAYS",
    "_validate_route_and_dates",
    "CalendarViewDialog",
    "CombinationSelectorDialog",
    "MultiDestDialog",
    "DateRangeDialog",
    "MultiDestResultDialog",
    "DateRangeResultDialog",
    "ShortcutsDialog",
    "PriceAlertDialog",
    "SettingsDialog",
]
