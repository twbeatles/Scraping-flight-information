"""CalendarMixin methods extracted from MainWindow."""

from typing import Any

from app.mainwindow.shared import (
    CalendarViewDialog,
    QDate,
    QMessageBox,
    logger,
)


class CalendarMixin:
    def _show_calendar_view(self: Any):
        """날짜별 가격 캘린더 뷰 표시"""
        # 저장된 날짜별 가격 데이터가 있는지 확인
        if not hasattr(self, "date_range_results") or not self.date_range_results:
            QMessageBox.information(
                self,
                "캘린더 뷰",
                "날짜별 가격 데이터가 없습니다.\n\n[날짜 범위] 버튼을 눌러 먼저 날짜별 최저가를 검색해주세요.",
            )
            return

        # 캘린더 다이얼로그 표시
        dlg = CalendarViewDialog(self.date_range_results, self)
        dlg.date_selected.connect(self._on_calendar_date_selected)
        dlg.exec()

    def _on_calendar_date_selected(self: Any, date_str):
        """캘린더에서 날짜 선택 시 해당 날짜로 검색 조건 설정"""
        try:
            qdate = QDate.fromString(date_str, "yyyyMMdd")
            if qdate.isValid():
                # 날짜만 바꾸면 다른 노선의 검색 조건과 섞이므로 노선·기간도 맞춘다
                worker = getattr(self, "date_worker", None)
                if worker is not None:
                    offset = int(worker.return_offset or 0)
                    ret = qdate.addDays(offset).toString("yyyyMMdd") if offset else None
                    self._restore_search_panel_from_params(
                        {
                            "origin": worker.origin,
                            "dest": worker.dest,
                            "dep": date_str,
                            "ret": ret,
                            "adults": worker.adults,
                            "child": getattr(worker, "child", 0),
                            "infant": getattr(worker, "infant", 0),
                            "cabin_class": worker.cabin_class,
                        }
                    )
                else:
                    self.search_panel.date_dep.setDate(qdate)
                self._set_search_panel_visible(True)
                self.log_viewer.append_log(
                    f"📅 출발일 변경: {qdate.toString('yyyy-MM-dd')}"
                )
        except Exception as e:
            logger.debug(f"Calendar date selection error: {e}")
