"""Dialogs for Flight Bot"""

import logging

from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

try:
    import openpyxl

    HAS_OPENPYXL = True
except ImportError:
    openpyxl = None
    HAS_OPENPYXL = False

from ui.styles import MODERN_THEME

logger = logging.getLogger(__name__)

# 실제 등록된 단축키(app.mainwindow.ui_bootstrap._setup_shortcuts)와 맞춰 둔다
SHORTCUT_ROWS = [
    ("Ctrl + Enter", "검색 시작"),
    ("Ctrl + Shift + Enter", "저장된 결과를 쓰지 않고 새로 조회"),
    ("Esc", "진행 중인 검색 취소 / 수동 모드 브라우저 닫기"),
    ("Ctrl + 1 ~ 4", "결과 / 즐겨찾기 / 로그 / 검색 기록 탭으로 이동"),
    ("Ctrl + F", "필터(항공사 구분)로 이동"),
    ("Ctrl + Shift + F", "검색 조건 영역 접기 / 펼치기"),
    ("F5", "현재 필터를 결과에 다시 적용"),
    ("더블클릭", "결과 행: 브라우저에서 같은 조건 검색 열기"),
    ("우클릭", "결과 행: 즐겨찾기·복사 등 메뉴"),
]


class ShortcutsDialog(QDialog):
    """키보드 단축키 도움말 다이얼로그"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("⌨️ 키보드 단축키")
        self.setMinimumSize(400, 300)
        self.setStyleSheet(MODERN_THEME)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(15)

        title = QLabel("키보드 단축키 목록")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #4cc9f0;")
        layout.addWidget(title)

        shortcuts = SHORTCUT_ROWS

        for key, desc in shortcuts:
            row = QHBoxLayout()
            key_label = QLabel(key)
            key_label.setStyleSheet("""
                background-color: #0f3460;
                color: #4cc9f0;
                padding: 5px 10px;
                border-radius: 4px;
                font-family: 'Consolas', monospace;
                font-weight: bold;
            """)
            key_label.setFixedWidth(170)
            row.addWidget(key_label)

            desc_label = QLabel(desc)
            desc_label.setStyleSheet("color: #e6e6e6;")
            row.addWidget(desc_label)
            row.addStretch()

            layout.addLayout(row)

        layout.addStretch()

        btn_close = QPushButton("닫기")
        btn_close.clicked.connect(self.accept)
        layout.addWidget(btn_close)
