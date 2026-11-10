"""
Custom UI Components for Flight Bot
"""
import logging
from datetime import datetime
from PySide6.QtWidgets import (
    QTextEdit
)
from PySide6.QtCore import Slot


logger = logging.getLogger(__name__)

class LogViewer(QTextEdit):
    """실시간 로그 뷰어"""
    def __init__(self):
        super().__init__()
        self.setObjectName("log_view")
        self.setReadOnly(True)
        self.setUndoRedoEnabled(False)
        document = self.document()
        if document is not None:
            document.setMaximumBlockCount(1000)
        self.setPlaceholderText("검색 로그가 여기에 표시됩니다...")
    
    @Slot(str)
    def append_log(self, msg):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.append(f"[{timestamp}] {msg}")
        self.moveCursor(self.textCursor().MoveOperation.End)
