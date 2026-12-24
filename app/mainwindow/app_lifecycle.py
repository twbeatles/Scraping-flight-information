"""AppLifecycleMixin methods extracted from MainWindow."""

import time
from typing import Any

from PySide6.QtGui import QCloseEvent

from app.mainwindow.shared import (
    DARK_THEME,
    LIGHT_THEME,
    PriceAlertDialog,
    QMessageBox,
    SettingsDialog,
    ShortcutsDialog,
    logger,
)
from app.mainwindow.ui_bootstrap_sections import update_theme_button
from ui.icons import refresh_icons


class AppLifecycleMixin:
    def _open_main_settings(self: Any):
        dlg = SettingsDialog(self, self.prefs, self.db)
        dlg.exec()
        self.search_panel._refresh_combos()
        self.search_panel._refresh_profiles()
        self._configure_alert_auto_timer()

    def _show_shortcuts(self: Any):
        """키보드 단축키 다이얼로그 표시"""
        dlg = ShortcutsDialog(self)
        dlg.exec()

    def _open_price_alert_dialog(self: Any):
        """가격 알림 관리 다이얼로그 열기"""
        dlg = PriceAlertDialog(self, self.db, self.prefs)
        dlg.exec()

    def _toggle_theme(self: Any):
        """라이트/다크 테마 전환 및 저장"""
        if self.is_dark_theme:
            # 다크 -> 라이트
            self.setStyleSheet(LIGHT_THEME)
            self.is_dark_theme = False
            self.prefs.set_theme("light")
        else:
            # 라이트 -> 다크
            self.setStyleSheet(DARK_THEME)
            self.is_dark_theme = True
            self.prefs.set_theme("dark")
        update_theme_button(self)
        refresh_icons(self)
        self.table.refresh_theme()
        self._refresh_favorites()

    def closeEvent(self: Any, event: QCloseEvent, /) -> None:
        """창 닫기 시 워커 스레드 및 리소스 정리"""
        self._alert_auto_timer.stop()
        # Worker threads 정리: 전부 중단 요청 후 병렬 라운드로 대기한다.
        # 순차 wait(5s+2s)은 워커 수만큼 UI를 얼리므로 전역 데드라인으로 묶는다.
        workers = [self.worker, self.multi_worker, self.date_worker, self.alert_worker]
        for worker in workers:
            if worker and worker.isRunning():
                if hasattr(worker, "cancel"):
                    worker.cancel()
                worker.requestInterruption()  # 안전한 중단 요청
        pending = [w for w in workers if w and w.isRunning()]
        deadline = time.monotonic() + 7.0
        while pending and time.monotonic() < deadline:
            for worker in list(pending):
                try:
                    finished = worker.wait(500)
                except Exception:
                    finished = True
                if finished:
                    pending.remove(worker)
        if pending:
            logger.warning(
                "Worker 스레드가 여전히 종료되지 않았습니다: %d개", len(pending)
            )
            QMessageBox.warning(
                self,
                "종료 지연",
                "일부 백그라운드 작업이 아직 종료되지 않았습니다.\n"
                "잠시 후 다시 종료를 시도해주세요.",
            )
            event.ignore()
            return

        # Active searcher 브라우저 종료
        if self.active_searcher:
            try:
                self.active_searcher.close()
            except Exception as e:
                logger.debug(f"Failed to close searcher: {e}")

        # 설정 저장
        try:
            if hasattr(self, "search_panel"):
                self.search_panel.save_settings()
            self.prefs.save()
            self.db.close_all_connections()
        except Exception as e:
            logger.warning(f"Failed to save settings on exit: {e}")

        event.accept()
