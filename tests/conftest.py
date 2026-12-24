import os
import sys
import tempfile
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

_PYSIDE_TEST_FILES = {
    "test_dialog_validations.py",
    "test_facade_imports.py",
    "test_gui_guards.py",
    "test_gui_search_panel.py",
    "test_gui_results.py",
    "test_gui_alerts_export.py",
    "test_result_ux.py",
    "test_parallel_workers.py",
    "test_domestic_api.py",
    "test_international_api.py",
    "test_searcher_core.py",
    "test_search_urls.py",
    "test_ui_flow.py",
}

try:
    from PySide6.QtWidgets import QApplication as _QApplication
except ImportError as exc:
    _QApplication = None
    _PYSIDE_IMPORT_ERROR = exc
else:
    _PYSIDE_IMPORT_ERROR = None


def _isolate_qsettings() -> None:
    """검색 패널의 QSettings를 임시 ini로 돌린다.

    격리하지 않으면 테스트(창 닫기 포함)가 실제 앱의 마지막 검색 입력값
    (Windows 레지스트리 HKCU/Software/FlightBot)을 덮어쓴다.
    """
    from PySide6.QtCore import QSettings

    import ui.search_panel_state as state

    directory = tempfile.mkdtemp(prefix="flightbot-tests-")
    ini_path = str(Path(directory) / "settings.ini")
    state.__dict__["QSettings"] = lambda *_args: QSettings(
        ini_path, QSettings.Format.IniFormat
    )


if _PYSIDE_IMPORT_ERROR is None:
    _isolate_qsettings()


def pytest_ignore_collect(collection_path, config):
    del config
    if _PYSIDE_IMPORT_ERROR is None:
        return False
    return collection_path.name in _PYSIDE_TEST_FILES


def pytest_report_header(config):
    del config
    if _PYSIDE_IMPORT_ERROR is None:
        return None
    return f"PySide unavailable, skipping GUI-dependent tests: {_PYSIDE_IMPORT_ERROR}"


@pytest.fixture(scope="session")
def qapp():
    if _PYSIDE_IMPORT_ERROR is not None or _QApplication is None:
        pytest.skip(f"PySide unavailable: {_PYSIDE_IMPORT_ERROR}")
    app = _QApplication.instance()
    if app is None:
        app = _QApplication([])
    return app


@pytest.fixture(autouse=True)
def _qt_top_level_cleanup():
    """Destroy top-level widgets deterministically after each test.

    Dialogs left open rely on interpreter-shutdown GC ordering, which
    intermittently corrupts the heap (exit 0xC0000005) on Windows teardown.
    Explicit close + deleteLater + event processing keeps destruction order
    deterministic. No-op when no QApplication exists.
    """
    yield
    if _QApplication is None:
        return
    app = _QApplication.instance()
    if not isinstance(app, _QApplication):
        return
    for widget in app.topLevelWidgets():
        try:
            widget.close()
        except RuntimeError:
            pass
    for widget in app.topLevelWidgets():
        try:
            widget.deleteLater()
        except RuntimeError:
            pass
    try:
        app.processEvents()
    except RuntimeError:
        pass
