"""HistoryMixin methods extracted from MainWindow."""

from typing import Any

from app.mainwindow.shared import (
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    Qt,
    QVBoxLayout,
    QWidget,
)
from ui.search_panel_params import apply_search_params_to_panel


class HistoryMixin:
    def create_history_tab(self: Any):
        widget = QWidget()
        layout = QVBoxLayout(widget)

        layout.setContentsMargins(0, 8, 0, 0)
        hint = QLabel("기록을 더블클릭하면 검색 조건을 불러옵니다.")
        hint.setObjectName("subtitle")
        layout.addWidget(hint)
        self.list_history = QListWidget()
        self.list_history.itemDoubleClicked.connect(self.restore_search_from_history)
        layout.addWidget(self.list_history)

        btn_refresh = QPushButton("기록 새로고침")
        btn_refresh.clicked.connect(self._refresh_history_tab)
        layout.addWidget(btn_refresh, 0, Qt.AlignmentFlag.AlignLeft)

        self._refresh_history_tab()
        return widget

    def _refresh_history_tab(self: Any):
        if not hasattr(self, "list_history"):
            return
        self.list_history.clear()
        history = self.prefs.get_history()
        for item in history:
            display = f"[{item.get('timestamp')}] {item.get('origin')} ➝ {item.get('dest')} ({item.get('dep')})"
            list_item = QListWidgetItem(display)
            list_item.setData(Qt.ItemDataRole.UserRole, item)
            self.list_history.addItem(list_item)
        advanced_history = []
        if hasattr(self.prefs, "get_advanced_history"):
            advanced_history = self.prefs.get_advanced_history()
        for item in advanced_history:
            params = item.get("params", {})
            display = (
                f"[{item.get('timestamp')}] {item.get('title')} "
                f"({params.get('origin')} ➝ {params.get('dest')}, {params.get('dep')})"
            )
            list_item = QListWidgetItem(display)
            list_item.setData(
                Qt.ItemDataRole.UserRole,
                {"__advanced_history__": True, "payload": item},
            )
            self.list_history.addItem(list_item)

    def _restore_search_panel_from_params(self: Any, params: dict):
        """검색 파라미터를 검색 패널 UI에 복원"""
        if not params:
            return {}
        return apply_search_params_to_panel(self.search_panel, params)

    def restore_search_from_history(self: Any, item):
        data = item.data(Qt.ItemDataRole.UserRole)
        if not data:
            return

        try:
            if isinstance(data, dict) and data.get("__advanced_history__"):
                self._show_advanced_history_summary(data.get("payload", {}))
                return
            self._restore_search_panel_from_params(data)
            # 접힌 상태로 복원하면 무엇이 바뀌었는지 보이지 않는다
            if hasattr(self, "_set_search_panel_visible"):
                self._set_search_panel_visible(True)
            status_bar = self.statusBar() if hasattr(self, "statusBar") else None
            if status_bar is not None:
                status_bar.showMessage(
                    "검색 조건을 불러왔습니다. Ctrl+Enter로 바로 검색할 수 있습니다."
                )

        except Exception as e:
            QMessageBox.warning(self, "오류", f"복원 중 오류: {e}")

    def _show_advanced_history_summary(self: Any, item: dict):
        summary = item.get("summary", []) if isinstance(item, dict) else []
        lines = [str(item.get("title", "고급 검색 요약"))]
        for row in summary[:10]:
            if not isinstance(row, dict):
                continue
            label = row.get("dest") or row.get("date") or "-"
            price = int(row.get("min_price", 0) or 0)
            airline = row.get("airline", "") or "-"
            price_text = f"{price:,}원" if price > 0 else "N/A"
            lines.append(f"{label}: {price_text} ({airline})")
        if len(summary) > 10:
            lines.append(f"... 외 {len(summary) - 10}건")
        QMessageBox.information(self, "고급 검색 요약", "\n".join(lines))

    # --- Session Management Methods ---
