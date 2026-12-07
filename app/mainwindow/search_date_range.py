"""SearchDateRangeMixin methods extracted from MainWindow."""

from typing import Any

from app.mainwindow.shared import (
    DateRangeDialog,
    DateRangeResultDialog,
    DateRangeWorker,
    config,
    datetime,
    logger,
    timedelta,
)
from app.mainwindow.worker_lifecycle import set_cancel_available


class SearchDateRangeMixin:
    def _open_date_range_search(self: Any):
        dialog = DateRangeDialog(self, self.prefs)
        dialog.search_requested.connect(self._start_date_search)
        dialog.exec()

    def _start_date_search(
        self: Any, origin, dest, dates, duration, adults, cabin_class
    ):
        self._stop_alert_worker_if_running()
        if not self._ensure_no_running_search():
            return

        if not self._guard_manual_browser_for_new_search("날짜 범위 검색"):
            return

        self.log_viewer.clear()
        self.log_viewer.append_log(
            f"📅 날짜 범위 검색 시작: {dates[0]} ~ {dates[-1]} [{cabin_class}]"
        )

        self.progress_bar.setRange(0, 0)
        self.progress_bar.setFormat("날짜별 검색 중...")
        set_cancel_available(self, True)
        self.tabs.setCurrentIndex(2)  # Logs tab

        max_results = self.prefs.get_max_results()
        child = 0
        infant = 0
        if hasattr(self, "search_panel"):
            if hasattr(self.search_panel, "spin_child"):
                child = int(self.search_panel.spin_child.value())
            if hasattr(self.search_panel, "spin_infant"):
                infant = int(self.search_panel.spin_infant.value())
        self.date_worker = DateRangeWorker(
            origin,
            dest,
            dates,
            duration,
            adults,
            cabin_class,
            max_results,
            telemetry_callback=self._emit_telemetry_event,
            child=child,
            infant=infant,
        )
        self.date_worker.progress.connect(self._update_progress)
        self.date_worker.date_result.connect(self._on_date_range_result)
        self.date_worker.all_finished.connect(self._date_search_finished)
        self.date_worker.start()

    def _on_date_range_result(self: Any, date, min_price, airline):
        self.log_viewer.append_log(
            f"📌 [{date}] 중간 결과: {min_price:,}원 ({airline})"
        )

    def _date_search_finished(self: Any, results):
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)
        self.progress_bar.setFormat("날짜 검색 완료")
        set_cancel_available(self, False)

        # 캘린더 뷰용 데이터 저장
        self.date_range_results = results
        worker = getattr(self, "date_worker", None)
        if worker is not None:
            summary = []
            for date, (price, airline) in results.items():
                summary.append(
                    {
                        "date": date,
                        "min_price": price,
                        "airline": airline,
                        "result_count": 1 if price > 0 else 0,
                    }
                )
                ret_date = None
                if worker.return_offset:
                    try:
                        ret_date = (
                            datetime.strptime(date, "%Y%m%d")
                            + timedelta(days=worker.return_offset)
                        ).strftime("%Y%m%d")
                    except Exception:
                        ret_date = None
                try:
                    self.db.log_search(
                        worker.origin,
                        worker.dest,
                        date,
                        ret_date,
                        worker.adults,
                        1 if price > 0 else 0,
                        price if price > 0 else None,
                    )
                except Exception as e:
                    logger.debug(f"Failed to log date-range search summary: {e}")
            try:
                first_date = worker.dates[0] if worker.dates else ""
                self.prefs.add_advanced_history(
                    {
                        "type": "date_range",
                        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
                        "title": f"날짜 범위 {worker.origin} -> {worker.dest}",
                        "params": {
                            "origin": worker.origin,
                            "dest": worker.dest,
                            "dep": first_date,
                            "ret": None,
                            "adults": worker.adults,
                            "cabin_class": worker.cabin_class,
                            "is_domestic": config.infer_is_domestic_route(
                                worker.origin, worker.dest
                            ),
                        },
                        "summary": summary,
                    }
                )
                if hasattr(self, "list_history"):
                    self._refresh_history_tab()
            except Exception as e:
                logger.debug(f"Failed to save date-range advanced history: {e}")

        # Show results dialog
        dialog = DateRangeResultDialog(results, self)
        dialog.exec()

        self.log_viewer.append_log(
            f"✅ 날짜 범위 검색 완료: {len(results)}일 (캘린더뷰 사용 가능)"
        )

    # --- Standard Search ---
