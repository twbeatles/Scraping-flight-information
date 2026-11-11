"""Shared imports/constants for MainWindow mixins."""

import logging
import os
import sys  # noqa: F401 # hub re-export (main_window.py)
import time  # noqa: F401 # hub re-export (filtering.py, search_single.py)
import webbrowser  # noqa: F401 # hub re-export (ui_bootstrap.py)
from datetime import datetime, timedelta  # noqa: F401 # hub re-export (auto_alert.py, exports.py, search_date_range.py, search_multi.py)

from PySide6.QtCore import QDate, QSettings, QSize, Qt, QThread, QTimer, Signal, Slot  # noqa: F401 # hub re-export (calendar.py)
from PySide6.QtGui import (  # noqa: F401 # hub re-export (favorites.py)
    QAction,
    QColor,
    QFont,
    QIcon,
    QKeySequence,
    QPalette,
    QShortcut,
    QTextCharFormat,
)
from PySide6.QtWidgets import (  # noqa: F401 # hub re-export (main_window.py, exports.py)
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QCalendarWidget,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

os.environ["QT_LOGGING_RULES"] = "qt.qpa.css.warning=false"

import config  # noqa: F401 # hub re-export (main_window.py, filtering.py, search_date_range.py, search_multi.py)
import scraper_config  # noqa: F401 # hub re-export (filtering.py, search_single.py, ui_bootstrap.py)
from database import FlightDatabase  # noqa: F401 # hub re-export (main_window.py)
from scraper_v2 import FlightResult, FlightSearcher  # noqa: F401 # hub re-export (main_window.py)
from ui.components import (  # noqa: F401 # hub re-export (ui_bootstrap_sections.py)
    FilterPanel,
    LogViewer,
    NoWheelComboBox,
    NoWheelDateEdit,
    NoWheelSpinBox,
    NoWheelTabWidget,
    ResultTable,
    SearchPanel,
)
from ui.dialogs import (  # noqa: F401 # hub re-export (calendar.py)
    CalendarViewDialog,
    CombinationSelectorDialog,
    DateRangeDialog,
    DateRangeResultDialog,
    MultiDestDialog,
    MultiDestResultDialog,
    PriceAlertDialog,
    SettingsDialog,
    ShortcutsDialog,
)
from ui.styles import DARK_THEME, LIGHT_THEME  # noqa: F401 # hub re-export (main_window.py, app_lifecycle.py)
from ui.workers import (  # noqa: F401 # hub re-export (main_window.py, search_single.py)
    AlertAutoCheckWorker,
    DateRangeWorker,
    MultiSearchWorker,
    SearchWorker,
)

logger = logging.getLogger(__name__)
MODERN_THEME = DARK_THEME
MAX_PRICE_FILTER = 99_990_000
