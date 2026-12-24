# Implementation Plan: UI/UX 전면 개선

**Date**: 2026-12-24 | **Spec**: [spec.md](spec.md)

## Summary

기존 정체성(다크 청록 / 라이트 파랑, 단일 창 + 탭)은 유지하고 표시 계층만 고친다. 결과 표에 화면을 돌려주는 것이 첫째, 테마를 한 곳에서 관리하는 것이 둘째다.

## Design Decisions

| 항목 | 결정 | 이유 |
| --- | --- | --- |
| 색 관리 | `ui/theme_tokens.py`(값) + `ui/theme_qss.py`(공용 템플릿) | 두 테마를 따로 관리하면서 라이트에 규칙이 빠졌다 |
| 기존 경로 | `ui/styles_dark`, `ui/styles_light`는 `__init__.py` facade로 유지 | `ui.styles` import 계약 |
| 아이콘 | 자체 SVG를 QtSvg로 그림(`ui/icons.py`) | 외부 의존성·라이선스 없이 테마 색을 따른다 |
| 화살표·체크 | `ui/assets/*.png`, 생성기 `scripts/build_ui_glyphs.py` | Qt QSS는 CSS 삼각형과 data URI를 지원하지 않는다 |
| 작은 창 | 높이 900px 미만이면 결과 후 검색 조건 접기 | 결과 비교가 우선이고, 버튼 한 번으로 다시 펼 수 있다 |
| 진행 문구 | 막대 밖 `progress_label` | 범위 0,0 막대는 글자를 그리지 않는다 |
| 표 색상 | 최저가와 경유만 | 색이 많으면 최저가를 찾기 어렵다 |

## Constraints

- CLAUDE.md의 Compatibility Contracts 유지
- 새 모듈·이미지는 세 `.spec`에 모두 포함

## Verification

```powershell
python -m pytest -q
pyright --warnings
python scripts\check_tracked_text.py --check-lf
git diff --check
python -m PyInstaller --clean --noconfirm FlightBot_v2.5.spec
```
