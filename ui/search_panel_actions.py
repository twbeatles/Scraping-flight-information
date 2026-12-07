"""Search panel action/validation mixin."""

from typing import Any, cast

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QComboBox,
    QGraphicsOpacityEffect,
    QInputDialog,
    QMenu,
    QMessageBox,
)

import config
from core.search_params import passenger_validation_error
from ui.airport_options import populate_airport_combo
from ui.search_panel_params import (
    _combo_airport_code,
    get_panel_search_params,
    set_combo_airport_code,
)
from ui.search_panel_shared import (
    SEARCH_BUTTON_TEXT,
    SEARCHING_BUTTON_TEXT,
    SearchPanelMixinBase,
)


class SearchPanelActionsMixin(SearchPanelMixinBase):
    def _manage_preset(self, combo_widget: QComboBox | None = None) -> None:
        if not combo_widget:
            combo_widget = self.cb_dest

        current_text = combo_widget.currentText()

        menu = QMenu(self)
        add_action = menu.addAction("새로운 공항 추가 (Custom)")
        del_action = menu.addAction("선택된 공항 삭제 (Custom)")

        action = menu.exec(combo_widget.mapToGlobal(combo_widget.rect().bottomRight()))

        if action == add_action:
            # Default text: extract code if possible
            code = combo_widget.currentData() or ""
            if not code and " " in current_text:
                code = current_text.split(" ")[0]

            code, ok = QInputDialog.getText(
                self, "공항 추가", "공항/도시 코드 (예: JFK):", text=code
            )
            if ok and code:
                code = code.upper().strip()
                if not config.validate_airport_code(code):
                    QMessageBox.warning(
                        self, "입력 오류", "공항/도시 코드는 3자리 영문이어야 합니다."
                    )
                    return
                name, ok2 = QInputDialog.getText(
                    self, "공항 추가", f"{code}의 한글 명칭:"
                )
                if ok2:
                    self.prefs.add_preset(code, name)
                    self._refresh_combos()
                    QMessageBox.information(
                        self, "추가 완료", f"{code} ({name}) 공항이 추가되었습니다."
                    )

        elif action == del_action:
            code = combo_widget.currentData()
            if not code:
                QMessageBox.warning(self, "선택 없음", "삭제할 공항을 선택하세요.")
                return

            if code in config.AIRPORTS:
                QMessageBox.warning(
                    self,
                    "삭제 불가",
                    "기본 제공 공항은 삭제할 수 없습니다.\n사용자가 추가한 공항만 삭제 가능합니다.",
                )
            else:
                ret = QMessageBox.question(
                    self,
                    "삭제 확인",
                    f"정말 {code} 공항을 목록에서 삭제하시겠습니까?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                )
                if ret == QMessageBox.StandardButton.Yes:
                    self.prefs.remove_preset(code)
                    self._refresh_combos()

    def _refresh_combos(self) -> None:
        """출발/도착 콤보박스 모두 갱신"""
        is_domestic = bool(
            getattr(self, "rb_domestic", None) and self.rb_domestic.isChecked()
        )
        origin_default = "GMP" if is_domestic else "ICN"
        dest_default = "CJU" if is_domestic else "NRT"
        populate_airport_combo(
            self.cb_origin,
            self.prefs,
            is_domestic=is_domestic,
            include_presets=True,
            default_code=origin_default,
        )
        populate_airport_combo(
            self.cb_dest,
            self.prefs,
            is_domestic=is_domestic,
            include_presets=True,
            default_code=dest_default,
        )

    def _toggle_return_date(self) -> None:
        is_round = self.rb_round.isChecked()
        self.date_ret.setEnabled(is_round)
        # 색을 직접 지정하면 라이트 테마에서 깨지므로 투명도로만 비활성을 표현한다
        if is_round:
            # None clears the effect at runtime; cast keeps the
            # PySide6 non-optional stub (QGraphicsEffect) satisfied.
            self.date_ret.setGraphicsEffect(cast(Any, None))
            self.date_ret.setToolTip("")
        else:
            effect = QGraphicsOpacityEffect(self.date_ret)
            effect.setOpacity(0.4)
            self.date_ret.setGraphicsEffect(effect)
            self.date_ret.setToolTip("편도 검색에서는 오는 날을 사용하지 않습니다")

    def _on_dep_date_changed(self, date: QDate) -> None:
        if self.date_ret.date() < date:
            self.date_ret.setDate(date)

    def _swap_airports(self) -> None:
        origin_code = _combo_airport_code(self.cb_origin)
        dest_code = _combo_airport_code(self.cb_dest)
        set_combo_airport_code(self.cb_origin, dest_code)
        set_combo_airport_code(self.cb_dest, origin_code)

    def _on_search(self) -> None:
        params = get_panel_search_params(self)
        origin_code = params["origin"]
        dest_code = params["dest"]
        dep_date = self.date_dep.date()
        ret_date = self.date_ret.date() if self.rb_round.isChecked() else None
        dep = params["dep"]
        ret = params["ret"]
        adults = params["adults"]
        cabin_class = params["cabin_class"]

        # 입력 유효성 검사
        if not origin_code or not dest_code:
            QMessageBox.warning(self, "입력 오류", "출발지와 도착지를 선택하세요.")
            self._focus_field(self.cb_dest if origin_code else self.cb_origin)
            return

        if not config.validate_airport_code(origin_code):
            QMessageBox.warning(
                self, "입력 오류", "출발지 코드가 올바르지 않습니다.\n예: ICN, GMP, SEL"
            )
            self._focus_field(self.cb_origin)
            return

        if not config.validate_airport_code(dest_code):
            QMessageBox.warning(
                self, "입력 오류", "도착지 코드가 올바르지 않습니다.\n예: NRT, HND, TYO"
            )
            self._focus_field(self.cb_dest)
            return

        if self.rb_domestic.isChecked():
            if (
                origin_code not in config.DOMESTIC_AIRPORT_CODES
                or dest_code not in config.DOMESTIC_AIRPORT_CODES
            ):
                QMessageBox.warning(
                    self,
                    "입력 오류",
                    "국내선 모드에서는 국내 공항/도시 코드만 사용할 수 있습니다.\n"
                    "예: GMP, CJU, PUS, TAE, ICN, SEL",
                )
                self._focus_field(
                    self.cb_origin
                    if origin_code not in config.DOMESTIC_AIRPORT_CODES
                    else self.cb_dest
                )
                return

        if origin_code == dest_code:
            QMessageBox.warning(self, "입력 오류", "출발지와 도착지가 같습니다.")
            self._focus_field(self.cb_dest)
            return

        # 날짜 유효성 검사
        today = QDate.currentDate()
        if dep_date < today:
            QMessageBox.warning(self, "날짜 오류", "출발일이 오늘보다 이전입니다.")
            self._focus_field(self.date_dep)
            return

        if ret_date is not None and ret_date < dep_date:
            QMessageBox.warning(self, "날짜 오류", "오는 날이 가는 날보다 이전입니다.")
            self._focus_field(self.date_ret)
            return

        # 승객 수 유효성 검사
        child = int(params.get("child", 0) or 0)
        infant = int(params.get("infant", 0) or 0)
        passenger_error = passenger_validation_error(adults, child, infant)
        if passenger_error:
            QMessageBox.warning(self, "승객 오류", passenger_error)
            self._focus_field(self.spin_infant if infant > adults else self.spin_adults)
            return

        self.search_requested.emit(
            origin_code, dest_code, dep, ret, adults, cabin_class
        )

    def _focus_field(self, widget: Any) -> None:
        """검증 실패한 입력란으로 포커스를 옮긴다 (테스트 더블에는 없을 수 있다)."""
        try:
            if widget is not None and hasattr(widget, "setFocus"):
                widget.setFocus()
        except Exception:
            pass

    def _on_force_refresh_search(self) -> None:
        self._force_refresh_requested = True
        self._on_search()
        if self._force_refresh_requested:
            self._force_refresh_requested = False

    def consume_force_refresh(self) -> bool:
        requested = bool(getattr(self, "_force_refresh_requested", False))
        self._force_refresh_requested = False
        return requested

    def set_searching(self, searching: bool) -> None:
        self.btn_search.setText(
            SEARCHING_BUTTON_TEXT if searching else SEARCH_BUTTON_TEXT
        )
        self.btn_search.setEnabled(not searching)
        if hasattr(self, "btn_force_refresh"):
            self.btn_force_refresh.setEnabled(not searching)
        self.cb_origin.setEnabled(not searching)
        self.cb_dest.setEnabled(not searching)
        if hasattr(self, "btn_swap"):
            self.btn_swap.setEnabled(not searching)

    def _on_flight_type_changed(self) -> None:
        """국내선/국제선 전환시 공항 목록 업데이트"""
        is_domestic = self.rb_domestic.isChecked()

        # 현재 선택 기억
        current_origin = self.cb_origin.currentData()
        current_dest = self.cb_dest.currentData()
        populate_airport_combo(
            self.cb_origin,
            self.prefs,
            is_domestic=is_domestic,
            include_presets=True,
            current_code=str(current_origin or ""),
            default_code="GMP" if is_domestic else "ICN",
        )
        populate_airport_combo(
            self.cb_dest,
            self.prefs,
            is_domestic=is_domestic,
            include_presets=True,
            current_code=str(current_dest or ""),
            default_code="CJU" if is_domestic else "NRT",
        )
