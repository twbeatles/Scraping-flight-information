"""Dialogs for Flight Bot"""

import logging

from PySide6.QtCore import QDate, QRect, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QTextCharFormat
from PySide6.QtWidgets import (
    QCalendarWidget,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from ui.styles import theme_for
from ui.theme_tokens import tokens_for

logger = logging.getLogger(__name__)


def short_price(price: int) -> str:
    """달력 칸에 들어가는 짧은 가격. 199,000 -> '19.9만'"""

    return f"{price / 10000:.1f}".removesuffix(".0") + "만"


class PriceCalendar(QCalendarWidget):
    """날짜 칸 안에 그날의 최저가를 함께 그리는 달력."""

    def __init__(self, price_data: dict, tokens: dict[str, str]) -> None:
        super().__init__()
        self._prices = price_data
        self._tokens = tokens
        known = [price for price, _ in price_data.values() if price > 0]
        self._best = min(known) if known else 0
        self.setVerticalHeaderFormat(
            QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader
        )
        header = QTextCharFormat()
        header.setForeground(QColor(tokens["muted"]))
        header.setBackground(QColor(tokens["surface"]))
        self.setHeaderTextFormat(header)
        for day in (Qt.DayOfWeek.Saturday, Qt.DayOfWeek.Sunday):
            self.setWeekdayTextFormat(day, header)

    def paintCell(self, painter: QPainter, rect: QRect, date: QDate) -> None:  # type: ignore[override]
        t = self._tokens
        price = self._prices.get(date.toString("yyyyMMdd"), (0, ""))[0]
        in_month = date.month() == self.monthShown()
        best = price > 0 and price == self._best
        painter.save()
        cell = rect.adjusted(2, 2, -2, -2)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if date == self.selectedDate():
            painter.setPen(QColor(t["accent"]))
        else:
            painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(t["success_soft"] if best else t["surface"]))
        painter.drawRoundedRect(cell, 4, 4)

        font = QFont(self.font())
        font.setPixelSize(13)
        painter.setFont(font)
        usable = in_month and date >= self.minimumDate()
        painter.setPen(QColor(t["text"] if usable else t["disabled"]))
        half = cell.height() // 2
        top = QRect(cell.x(), cell.y(), cell.width(), half if price > 0 else 2 * half)
        painter.drawText(top, Qt.AlignmentFlag.AlignCenter, str(date.day()))
        if price > 0:
            font.setBold(best)
            painter.setFont(font)
            painter.setPen(QColor(t["success"] if best else t["muted"]))
            bottom = QRect(cell.x(), cell.y() + half, cell.width(), half)
            painter.drawText(bottom, Qt.AlignmentFlag.AlignCenter, short_price(price))
        painter.restore()


class CalendarViewDialog(QDialog):
    """월별 최저가 캘린더 뷰"""

    date_selected = Signal(str)  # 선택된 날짜 (yyyyMMdd)

    def __init__(self, price_data: dict, parent=None):
        """
        Args:
            price_data: {date_str: (min_price, airline)} 형식
        """
        super().__init__(parent)
        self.price_data = price_data
        self.setWindowTitle("날짜별 최저가 캘린더")
        self.setMinimumSize(700, 550)
        self.setStyleSheet(theme_for(self))
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(15)

        # 범례
        legend = QLabel(
            "날짜 아래 숫자는 그날의 최저가입니다. 가장 싼 날은 초록색으로 표시합니다."
        )
        legend.setObjectName("subtitle")
        layout.addWidget(legend)

        # 캘린더 위젯
        self.calendar = PriceCalendar(self.price_data, tokens_for(self))
        self.calendar.setMinimumDate(QDate.currentDate())
        first_dates = sorted(
            d for d, (price, _) in self.price_data.items() if price > 0
        )
        if first_dates:
            # 가격이 있는 달부터 연다 (이번 달에 데이터가 없으면 빈 달력만 보인다)
            first = QDate.fromString(first_dates[0], "yyyyMMdd")
            self.calendar.setCurrentPage(first.year(), first.month())
        self.calendar.clicked.connect(self._on_date_clicked)
        layout.addWidget(self.calendar)

        # 선택된 날짜 정보
        self.lbl_info = QLabel("날짜를 누르면 검색 조건이 그 날짜로 바뀝니다.")
        self.lbl_info.setObjectName("section_title")
        layout.addWidget(self.lbl_info)

        # 버튼
        btn_layout = QHBoxLayout()
        btn_close = QPushButton("닫기")
        btn_close.clicked.connect(self.close)
        btn_layout.addStretch()
        btn_layout.addWidget(btn_close)
        layout.addLayout(btn_layout)

    def _on_date_clicked(self, qdate):
        date_str = qdate.toString("yyyyMMdd")
        if date_str in self.price_data:
            price, airline = self.price_data[date_str]
            self.lbl_info.setText(
                f"{qdate.toString('yyyy-MM-dd')}: {price:,}원 ({airline}). "
                "창을 닫고 검색하면 전체 항공편을 볼 수 있습니다."
            )
        else:
            self.lbl_info.setText(f"{qdate.toString('yyyy-MM-dd')}: 데이터 없음")

        # 시그널 발생
        self.date_selected.emit(date_str)


# --- Combination Selector Dialog ---
