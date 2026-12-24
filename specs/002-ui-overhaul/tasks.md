# Tasks: UI/UX 전면 개선

**Input**: [spec.md](spec.md), [plan.md](plan.md)

## Phase 1: 테마 기반

- [x] T001 `ui/theme_tokens.py`, `ui/theme_qss.py` 추가, `styles_dark`/`styles_light` facade화
- [x] T002 `ui/icons.py`, `ui/assets`, `scripts/build_ui_glyphs.py` 추가
- [x] T003 세 `.spec`에 모듈·QtSvg·이미지 등록

## Phase 2: US1 결과 조회 (P1)

- [x] T004 헤더·검색 패널·필터 압축, 작은 창 자동 접기
- [x] T005 결과 표 열 폭·색·행 높이·선택 처리
- [x] T006 행 동작 버튼과 Enter / Ctrl+D / Ctrl+C
- [x] T007 열기 URL에 소아·유아 인원 전달

## Phase 3: US2 입력과 진행 (P1)

- [x] T008 공항 한글 검색, 휠 변경 방지, 요일·"제한 없음" 표시
- [x] T009 진행 문구 분리, 수동 모드 안내 위치 이동

## Phase 4: US3 고급 검색 (P2)

- [x] T010 다중 목적지 비교가 순위, 선택 수 안내, 인원 표시
- [x] T011 캘린더 가격 표시와 검색 조건 전체 복원
- [x] T012 `\n` 문구 수정, 불필요한 확인 창 제거

## Phase 5: US4 테마와 마무리 (P2)

- [x] T013 모든 다이얼로그 테마 상속과 배치 정리
- [x] T014 회귀 테스트 `tests/test_ui_theme_and_layout.py`, QSettings 격리
- [x] T015 README, CLAUDE.md, gemini.md, UI_UX_AUDIT.md 갱신
- [x] T016 pytest, pyright, ruff, LF 검사, PyInstaller 빌드

## 후속 (이 기능 범위 밖)

UI_UX_AUDIT.md 5절 "남은 과제" 참고.
