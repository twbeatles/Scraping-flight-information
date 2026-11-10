"""Shared imports/constants for MainWindow mixins."""

import sys  # noqa: F401 # hub re-export (main_window.py)
import os
import time  # noqa: F401 # hub re-export (filtering.py, search_single.py)
import webbrowser  # noqa: F401 # hub re-export (ui_bootstrap.py)
import logging
from datetime import datetime, timedelta  # noqa: F401 # hub re-export (auto_alert.py, exports.py, search_date_range.py, search_multi.py)

from PySide6.QtWidgets import (  # noqa: F401 # hub re-export (main_window.py, exports.py)
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QDateEdit,
    QSpinBox,
    QComboBox,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QMessageBox,
    QProgressBar,
    QFrame,
    QRadioButton,
    QButtonGroup,
    QAbstractItemView,
    QSizePolicy,
    QTabWidget,
    QTextEdit,
    QListWidget,
    QListWidgetItem,
    QDialog,
    QFileDialog,
    QLineEdit,
    QGroupBox,
    QGridLayout,
    QCheckBox,
    QSlider,
    QMenu,
    QCalendarWidget,
    QScrollArea,
    QToolButton,
    QInputDialog,
)
from PySide6.QtCore import QDate, Qt, QThread, Signal, QSize, Slot, QTimer, QSettings  # noqa: F401 # hub re-export (calendar.py)
from PySide6.QtGui import QFont, QColor, QIcon, QPalette, QShortcut, QKeySequence, QAction, QTextCharFormat  # noqa: F401 # hub re-export (favorites.py)

os.environ["QT_LOGGING_RULES"] = "qt.qpa.css.warning=false"

from scraper_v2 import FlightSearcher, FlightResult  # noqa: F401 # hub re-export (main_window.py)
import config  # noqa: F401 # hub re-export (main_window.py, filtering.py, search_date_range.py, search_multi.py)
import scraper_config  # noqa: F401 # hub re-export (filtering.py, search_single.py, ui_bootstrap.py)
from database import FlightDatabase  # noqa: F401 # hub re-export (main_window.py)
from ui.styles import DARK_THEME, LIGHT_THEME  # noqa: F401 # hub re-export (main_window.py, app_lifecycle.py)
from ui.components import (  # noqa: F401 # hub re-export (ui_bootstrap_sections.py)
    NoWheelSpinBox,
    NoWheelComboBox,
    NoWheelDateEdit,
    NoWheelTabWidget,
    FilterPanel,
    ResultTable,
    LogViewer,
    SearchPanel,
)
from ui.workers import SearchWorker, MultiSearchWorker, DateRangeWorker, AlertAutoCheckWorker  # noqa: F401 # hub re-export (main_window.py, search_single.py)
from ui.dialogs import (  # noqa: F401 # hub re-export (calendar.py)
    CalendarViewDialog,
    CombinationSelectorDialog,
    MultiDestDialog,
    MultiDestResultDialog,
    DateRangeDialog,
    DateRangeResultDialog,
    ShortcutsDialog,
    PriceAlertDialog,
    SettingsDialog,
)

logger = logging.getLogger(__name__)
MODERN_THEME = DARK_THEME
MAX_PRICE_FILTER = 99_990_000
