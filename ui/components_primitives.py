"""
Custom UI Components for Flight Bot
"""

import logging

from PySide6.QtCore import QEvent, QLocale, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QValidator
from PySide6.QtWidgets import (
    QComboBox,
    QCompleter,
    QDateEdit,
    QProgressBar,
    QSpinBox,
    QTabWidget,
)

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


class AirportComboBox(NoWheelComboBox):
    """코드나 한글 이름의 일부만 입력해도 목록에서 찾을 수 있는 공항 콤보."""

    def __init__(self) -> None:
        super().__init__()
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.setMinimumContentsLength(8)
        self.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        completer = self.completer()
        if completer is not None:
            completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
            completer.setFilterMode(Qt.MatchFlag.MatchContains)
            completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            popup = completer.popup()
            if popup is not None:
                popup.setObjectName("airport_popup")
        edit = self.lineEdit()
        if edit is not None:
            edit.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        # 클릭하면 기존 값 전체를 선택해 바로 새 이름을 입력할 수 있게 한다
        if event.type() == QEvent.Type.FocusIn:
            edit = self.lineEdit()
            if edit is not None and watched is edit:
                QTimer.singleShot(0, edit, edit.selectAll)
        return super().eventFilter(watched, event)


class DateField(NoWheelDateEdit):
    """요일까지 보여주는 달력 팝업 날짜 입력."""

    def __init__(self) -> None:
        super().__init__()
        self.setLocale(QLocale(QLocale.Language.Korean, QLocale.Country.SouthKorea))
        self.setCalendarPopup(True)
        self.setDisplayFormat("yyyy-MM-dd (ddd)")


class MaxPriceSpinBox(NoWheelSpinBox):
    """최댓값이면 '제한 없음'으로 읽히는 만원 단위 상한 입력."""

    UNLIMITED_TEXT = "제한 없음"

    def __init__(self, unlimited: int) -> None:
        super().__init__()
        self.setRange(0, unlimited)
        self.setSuffix("만")
        self.valueChanged.connect(self._sync_suffix)
        self.setValue(unlimited)
        self._sync_suffix(self.value())

    def _sync_suffix(self, value: int) -> None:
        suffix = "" if value >= self.maximum() else "만"
        if self.suffix() != suffix:
            self.setSuffix(suffix)

    def textFromValue(self, val: int) -> str:
        if val >= self.maximum():
            return self.UNLIMITED_TEXT
        return super().textFromValue(val)

    def valueFromText(self, text: str) -> int:
        if text.strip() == self.UNLIMITED_TEXT:
            return self.maximum()
        return super().valueFromText(text)

    def validate(self, input: str, pos: int) -> tuple[QValidator.State, str, int]:
        if input.strip() == self.UNLIMITED_TEXT:
            return (QValidator.State.Acceptable, input, pos)
        return super().validate(input, pos)


class StatusProgressBar(QProgressBar):
    """상태 문구를 신호로 내보내는 진행 막대.

    Qt는 범위가 (0, 0)인 '진행 중' 막대에 글자를 그리지 않아, 정작 검색 중에
    문구가 보이지 않는다. 문구는 옆 라벨이 받아 표시한다.
    """

    message_changed = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setTextVisible(False)

    def setFormat(self, format: str) -> None:
        super().setFormat(format)
        self.message_changed.emit(format)
