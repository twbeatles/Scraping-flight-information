"""Facade exports for background workers."""

import logging
import threading
import traceback
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timedelta

from PySide6.QtCore import QThread, Signal

from scraper_v2 import (
    BrowserInitError,
    FlightSearcher,
    ManualModeActivationError,
    NetworkError,
)
from ui.workers_alerts import AlertAutoCheckWorker
from ui.workers_parallel import (
    MAX_DATE_RANGE_SEARCHES,
    MAX_PARALLEL_WORKERS,
    DateRangeWorker,
    MultiSearchWorker,
)
from ui.workers_search import SearchWorker

logger = logging.getLogger(__name__)

__all__ = [
    "logging",
    "threading",
    "traceback",
    "FIRST_COMPLETED",
    "ThreadPoolExecutor",
    "wait",
    "datetime",
    "timedelta",
    "QThread",
    "Signal",
    "FlightSearcher",
    "BrowserInitError",
    "ManualModeActivationError",
    "NetworkError",
    "logger",
    "MAX_DATE_RANGE_SEARCHES",
    "MAX_PARALLEL_WORKERS",
    "SearchWorker",
    "MultiSearchWorker",
    "DateRangeWorker",
    "AlertAutoCheckWorker",
]
