"""
Custom UI Components for Flight Bot
"""

import logging

from PySide6.QtWidgets import QComboBox, QDateEdit, QSpinBox, QTabWidget

logger = logging.getLogger(__name__)


class NoWheelSpinBox(QSpinBox):
    """스크롤 휠에 반응하지 않는 SpinBox"""

    def wheelEvent(self, e):
        if e is not None:
            e.ignore()


class NoWheelComboBox(QComboBox):
    """스크롤 휠에 반응하지 않는 ComboBox"""

    def wheelEvent(self, e):
        if e is not None:
            e.ignore()


class NoWheelDateEdit(QDateEdit):
    """스크롤 휠에 반응하지 않는 DateEdit"""

    def wheelEvent(self, e):
        if e is not None:
            e.ignore()


class NoWheelTabWidget(QTabWidget):
    """스크롤 휠에 반응하지 않는 TabWidget"""

    def wheelEvent(self, a0):
        if a0 is not None:
            a0.ignore()
