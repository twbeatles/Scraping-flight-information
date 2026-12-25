# Flight Bot v2.5 - Claude 개발 가이드

이 문서는 현재 코드베이스 기준만 기록한다. 오래된 감사 결과나 이미 수정된 이슈 목록보다 이 파일의 현재 구조와 검증 기준을 우선한다.

## Current Baseline

- 기준일: 2026-12-24
- 실행 진입점: `python gui_v2.py`
- 주요 기술: Python 3.10+, PySide6, Playwright, SQLite, PyInstaller
- 공개 facade 유지: `config.py`, `scraper_config.py`, `scraper_v2.py`, `database.py`, `gui_v2.py`, `ui.components`, `ui.dialogs`, `ui.styles`, `ui.workers`, `scraping.playwright_*`
- 실제 구현 위치: `core/*`, `scraping/interpark/*`, `scraping/domestic/*`, `scraping/international/*`, `scraping/search_flow/*`

검증 기준:

```powershell
python -m pytest -q
pyright --warnings
python scripts\check_tracked_text.py --check-lf
python scripts\live_smoke_search.py --max-results 5 --fail-on-cap --max-domestic-pages 30 --max-international-pages 50
python -m PyInstaller --clean --noconfirm FlightBot_v2.5.spec
```

최근 확인 결과:

- `python -m pytest -q` -> `260 passed, 2 skipped` (openpyxl 설치 환경. 없으면 일부 skip)
- `pyright --warnings` -> `0 errors, 0 warnings`
- live smoke / selector probe -> 릴리스 전 권장 (사이트 변경은 조용히 오므로 UI·계약 변경 시 필수)
- live smoke (2026-12-24): 편도/왕복/국제선 전부 성공, `manual_reason` empty. selector probe 통과. 국내 편도의 `domestic_api_key_expired` 폴백은 status 대기 누락이 원인이었고 수정 후 `source=domestic_api`로 수집
- `requirements.txt`의 PySide6 고정 버전을 바꾸면 `constraints.txt`도 함께 바꾼다 (어긋나면 설치가 실패한다)

### 릴리스 전 사이트 프로브 체크리스트 (수동 실행)

CI에서는 돌지 않으므로 UI·셀렉터·API 계약 변경 시 릴리스 전에 직접 실행한다.

```powershell
python scripts\live_selector_probe.py --require-search-key --check-api-shape
python scripts\live_smoke_search.py --max-results 5 --fail-on-cap --max-domestic-pages 30 --max-international-pages 50
```

- probe 실패(셀렉터 무효·payload shape 변경)는 기능 배포보다 먼저 `scraping/interpark/*` 계약을 갱신한다.
- 네트워크 격리 환경에서는 스킵하고, 스킵 사실을 릴리스 메모에 남긴다.

## Architecture

```text
gui_v2.py
└─ app/main_window.py
   └─ app/mainwindow/*              # MainWindow feature mixins

scraper_v2.py
└─ scraping/playwright_scraper.py
   ├─ scraping/search_flow/*        # retry, API-first, manual-mode orchestration
   ├─ scraping/domestic/*           # domestic API/DOM extraction
   ├─ scraping/international/*      # international API/DOM extraction
   └─ scraping/interpark/*          # URLs, selectors, runtime constants, JS builders

config.py
└─ core/*
   ├─ airports.py
   ├─ file_io.py
   ├─ search_params.py
   └─ preferences/  (defaults/normalize/store + presets/history/profiles/settings mixins + manager)

database.py
└─ storage/*
```

## Module Responsibilities

| 모듈 | 책임 |
| --- | --- |
| `core.airports` | 공항/도시/항공사 상수, 공항 코드 검증, 항공사 분류 |
| `core.file_io` | preferences/session JSON atomic write |
| `core.search_params` | 검색 파라미터 스키마, 날짜 정규화, 국내선 추론 |
| `core.preferences` | `PreferenceManager`, 설정 import/export, 히스토리/프로필 (mixin 패키지, facade 유지) |
| `scraping.interpark.runtime` | timeout, retry, cache, scroll 튜닝 상수 |
| `scraping.interpark.urls` | Interpark URL/date/location builder |
| `scraping.interpark.selectors` | wait selector와 regex pattern |
| `scraping.interpark.scripts` | 기존 `ScraperScripts` static method 호환 class |
| `scraping.playwright_api` | fetch/meta/cache/keys/resources 패키지 (lazy facade, import 경로 유지) |
| `scraping.domestic` | 국내선 API-first 추출, DOM fallback, 왕복 조합 (`domestic.api` 하위 패키지) |
| `scraping.international` | 국제선 API-first 추출, DOM fallback, fare/benefit 정규화 |
| `scraping.search_flow` | 수동 모드, API-first 시도, 재시도 orchestration (`orchestration` 하위 패키지) |
| `app.mainwindow.*` | MainWindow 기능별 mixin |
| `ui.search_panel_*` | SearchPanel build/action/state 분리 |
| `ui.components_result_table` | table/formatting/context_menu/export_view 패키지 (facade 유지) |
| `ui.components_filter_panel` | panel/state 패키지 (facade 유지) |
| `ui.dialogs_tools_settings` | dialog/탭 3종/status_texts 패키지 (facade 유지) |
| `ui.workers_parallel` | base/multi/dates 패키지 (facade 유지) |
| `ui.theme_tokens` | 다크/라이트 색 토큰. 색상 값(`#rrggbb`)의 단일 출처 |
| `ui.theme_qss` | 두 테마 공용 QSS 템플릿 (`build_sections`) |
| `ui.icons` / `ui/assets` | 선 아이콘(QtSvg), QSS용 화살표·체크 PNG (`scripts/build_ui_glyphs.py`로 생성) |
| `ui.styles_dark` / `ui.styles_light` | 섹션 상수 import 경로를 지키는 facade (`__init__.py`만) |
| `storage.*` | SQLite schema, migration, persistence |

## Compatibility Contracts

아래 계약은 리팩터링 중 깨면 안 된다.

- `FlightResult` shape와 `to_dict()` 결과
- `PreferenceManager` public method와 `user_preferences.json` schema
- `FlightDatabase` public API와 SQLite schema migration
- `ScraperScripts` static method 이름
- `build_interpark_search_url()`
- `normalize_search_params()`
- `from scraper_v2 import FlightSearcher, PlaywrightScraper, ParallelSearcher`
- `from database import FlightDatabase`
- `from gui_v2 import MainWindow`

## Scraping Rules

- 국제선과 국내선 모두 Interpark 동일 출처 API를 먼저 시도한다.
- API 성공 시 DOM fallback을 실행하지 않는다.
- **국내 왕복**은 API-first에서 편도 목록으로 early-return 하지 않고, 가는편/오는편 조합 경로(`domestic_flow`)를 사용한다.
- 국내 검색 URL은 공항 단위(`a:GMP`)를 유지하고, 국제선만 city map(`c:SEL`)을 쓴다.
- API 실패 또는 key 미확인 시에만 DOM fallback과 수동 모드로 내려간다.
- 국내선 결과 POST는 `status`가 `COMPLETE`가 된 뒤에 보낸다 (키를 네트워크에서 잡았어도 같다). 먼저 보내면 서버가 `INVALID_CACHE_SEARCH_KEY`를 돌려줘 만료로 오인한다.
- `INVALID_CACHE_SEARCH_KEY` 시 키 exclude 대기 후 soft reload로 1회 재시도한다 (국내선·국제선 대칭).
- 국제선 갱신 실패 시 `api_failure_reason`은 `international_api_key_expired`로 남기고, generic 폴백 사유가 이를 덮지 않는다.
- `manual_reason`, `api_total_count`, `fetched_pages`, `api_item_count`, `dom_seen_indices`, `dom_gap_detected`를 telemetry에 남긴다.
- API pagination은 domestic/international page cap을 넘기지 않고, cap으로 잘린 경우 `api_pages_truncated`, `api_page_cap`, `api_total_pages_estimated`를 telemetry에 남긴다.
- API 성공 이후 남아 있는 pre-wait 실패 사유는 최종 `api_failure_reason`으로 유지하지 않는다. 국내선 왕복 조합 성공 시에도 동일하게 정리한다.
- 국내선 canonical `price`는 기본가이고, 혜택가는 `benefit_price`/`benefit_label`에 보존한다.
- 비교·알림·테이블 정렬·가격 필터·최저가 하이라이트·결과 요약은 `effective_flight_price`를 우선한다.
- 국내선 왕복 dedup key는 시간, 편명, API key, 혜택가/혜택 라벨을 포함해야 한다.
- 공항/수하물/잔여석 등 확장 필드는 정규화·조합·export·결과 테이블에 일관 전파한다.

## UI And Data Rules

- 검색 파라미터 공용 schema: `origin`, `dest`, `dep`, `ret`, `adults`, `cabin_class`, `is_domestic`
- `is_domestic`가 없는 구 payload는 국내선 공항 코드 기준으로 추론한다.
- `user_preferences.json`과 세션 JSON root는 `schema_version = 2`를 유지한다.
- `user_preferences.json`과 세션 JSON 저장은 `core.file_io.write_text_atomic()`을 사용한다.
- 검색 패널 복원은 국내선/국제선 모드를 먼저 맞춘 뒤 공항 코드를 적용한다.
- 검색 패널 날짜는 오늘 이전을 허용하지 않고, 승객은 유아 ≤ 성인·합계 ≤ 9를 검색 전에 검증한다.
- 결과 테이블의 숫자 컬럼(가격/경유/잔여석/소요시간)은 `formatting.SortableItem`의 `SORT_ROLE` 키로 정렬한다. 컬럼 위치는 `table_config.COL_*` 상수를 쓴다.
- 경유 필터는 `FilterPanel.cb_stops` 하나이며 필터 dict 키(`direct_only`, `include_layover`, `max_stops`)는 유지한다. 전체는 `UNLIMITED_STOPS`.
- 결과 표에서 색은 최저가 행과 경유편에만 쓴다. 가격 구간별 색칠을 다시 넣지 않는다.
- 결과 표 위 요약(`result_summary_label`)은 `app.mainwindow.filtering.build_result_summary()`가 만들고, 빈 표 문구는 `ResultTable.set_empty_message()`로 검색 0건과 필터 0건을 구분한다.
- 검색 시작과 검색 0건 시 `all_results`를 비운다 (이전 검색 결과가 새 조건 아래 다시 표시되지 않게).
- 검색 중에는 결과 탭을 유지하고 표에 로딩 안내(`LOADING_EMPTY_TEXT`)를 보인다. 결과 0건은 모달 없이 표 안내로, 오류·취소도 표에 상태 문구를 남긴다.
- 진행 행(`search_status_row`)은 검색 중에만 보인다. 범위가 0,0인 `QProgressBar`는 글자를 그리지 않으므로 진행 문구는 `progress_label`에 표시한다.
- 창 높이가 `AUTO_COLLAPSE_HEIGHT`보다 낮으면 결과가 나온 뒤 검색 조건을 접는다. 1366×768에서 결과가 10행 이상 보여야 한다 (`tests/test_ui_theme_and_layout.py`).
- 행 동작(열기·즐겨찾기)은 버튼·단축키·우클릭으로 모두 제공하고, 결과 탭에서 항공편을 골랐을 때만 켠다.
- `검색 취소` 버튼(`btn_cancel_search`)은 `worker_lifecycle.set_cancel_available()`로 검색 중에만 보인다. 버튼은 확인 없이, Esc는 확인 후 취소한다.
- 헤더는 다중 목적지·날짜 범위·가격알림·설정 + `더보기` 메뉴(캘린더, 결과 파일 저장/불러오기, 테마, 단축키)로 유지한다. 설정 버튼은 헤더 하나만 둔다.
- 색은 `ui.theme_tokens`에만 정의한다. 위젯 코드에 색상 값이나 인라인 색 QSS를 넣지 않고 objectName과 `tokens_for(widget)`를 쓴다. 본문 글자 대비 4.5:1은 테스트가 검사한다.
- 다이얼로그는 `theme_for(self)`로 부모 창 테마를 따른다. 주 동작 버튼은 화면당 하나만 강조한다.
- QSS에서 CSS 삼각형·data URI·`::after`는 동작하지 않는다. 화살표·체크는 `fbassets:` 이미지, 버튼 아이콘은 `ui.icons.set_button_icon()`을 쓰고 이모지를 아이콘으로 쓰지 않는다 (최저가 `🏆` 배지만 예외).
- 테스트에서 `QSettings`는 `tests/conftest.py`가 임시 ini로 격리한다. 실제 레지스트리를 쓰거나 지우지 않는다.
- 단축키를 추가·변경하면 `ui.dialogs_tools_shortcuts.SHORTCUT_ROWS`와 README 표를 함께 갱신한다 (`tests/test_ui_flow.py`가 대조).
- UI/UX 점검 결과와 남은 과제는 `UI_UX_AUDIT.md`에 기록한다.
- 자동 가격 알림 실패는 모달 대신 `last_error`, 로그, 목록 상태로 노출한다.
- 자동 가격 알림 발동 모달은 `alert_hit_modal_enabled` 설정으로 on/off 한다 (기본 on).
- 자동 가격 알림 DB 조회 실패는 worker 실행으로 이어지지 않게 중단하고 telemetry/log에 남긴다.
- CSV/Excel export는 `ui.export_helpers`의 공통 컬럼 정책을 따르고 formula-like 셀을 중립화한다.
- 다중/날짜범위 검색도 child/infant 인원을 단일 검색과 동일하게 전달한다.
- 검색 성공 후 DB 저장, 검색 로그, last-result 저장, 알림 점검 실패는 결과 렌더링을 막지 않는다.

## Packaging Rules

세 spec 파일은 새 패키지와 facade를 모두 hiddenimports에 유지해야 한다.

- `FlightBot_v2.5.spec`
- `FlightBot_Simple.spec`
- `flight_bot.spec`

필수 범위:

- `core.airports`, `core.file_io`, `core.search_params`, `core.preferences` (+ `preferences.*` 하위 모듈)
- `scraping.interpark.*` (`contract`, `adapter`, `urls`, `selectors`, `scripts`, `network_listener`)
- `scraping.domestic.*` (+ `domestic.api.*` 하위 모듈)
- `scraping.international.*`
- `scraping.search_flow.*` (+ `search_flow.orchestration.*` 하위 모듈)
- 기존 `scraping.playwright_*`, `scraping.playwright_api` (+ `playwright_api.*` 하위 모듈), `scraping.search_sources`, `scraping.manual_reasons`
- `ui.search_panel_params`, `ui.airport_options`, `ui.export_helpers`
- `ui.components_result_table.*`, `ui.components_filter_panel.*`, `ui.dialogs_tools_settings.*`, `ui.workers_parallel.*`, `ui.styles_dark`, `ui.styles_light`
- `ui.theme_tokens`, `ui.theme_qss`, `ui.icons`, `PySide6.QtSvg`, datas의 `ui/assets/*.png`
- `storage.schema`, `storage.flight_database`, `storage.db_favorites`

## Editing Checklist

1. 기존 facade import 경로를 유지한다.
2. 동작 변경이 있으면 테스트를 추가하거나 기존 테스트를 갱신한다.
3. 새 모듈을 추가하면 PyInstaller hiddenimports와 문서를 함께 확인한다.
4. 로컬 산출물은 `.gitignore`에만 반영하고 커밋하지 않는다.
5. 커밋 전 `pytest`, `pyright`, text LF check, `git diff --check`를 실행한다.

<!-- SPECKIT-AGENT-GUIDE:START -->

## Spec Kit / Spec-Driven Development (AI 에이전트 필독)

> 이 블록은 GitHub Spec Kit 활성화 및 기능 명세 작업 결과를 AI 에이전트가 바로 쓰도록 정리한 안내입니다.
> 수정 시 마커 주석을 유지하세요. 스크립트/후속 세션이 이 구간을 갱신합니다.

### 이 저장소 상태

- **프로젝트**: `Scraping-flight-information`
- **Spec Kit 초기화**: `.specify/ 있음`
- **에이전트 스킬**: Grok=True, Claude=True, Codex/Agy(.agents)=True
- **활성 기능**: `specs/002-ui-overhaul` (UI/UX 전면 점검, 구현 태스크 완료). 이전: `specs/001-search-result-ux` (완료)

### 에이전트가 먼저 읽을 파일

1. `.specify/` 및 `.grok/skills` / `.claude/skills` / `.agents/skills` 의 `speckit-*`
2. 기능 작업 시작 시 `/speckit-specify` 로 `specs/00N-...` 생성

### 권장 워크플로 (스킬 / 슬래시 커맨드)

| 단계 | 커맨드 (Grok/Claude 등) | 산출 |
|------|-------------------------|------|
| 원칙 | `/speckit-constitution` | `.specify/memory/constitution.md` |
| 명세 | `/speckit-specify` | `specs/<id>/spec.md` |
| 계획 | `/speckit-plan` | `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md` |
| 작업 | `/speckit-tasks` | `tasks.md` |
| 구현 | `/speckit-implement` | 코드 (tasks 순서) |
| 갭점검 | `/speckit-converge` | `tasks.md` 에 Phase Convergence **append-only** |

- Codex skills 모드: `$speckit-specify` 형태일 수 있음
- 스킬 파일: `.grok/skills/speckit-*/SKILL.md`, `.claude/skills/speckit-*/SKILL.md`

### 작업 규칙 (에이전트)

1. **새 기능/큰 변경 전** 활성 `spec.md`·`tasks.md` 를 읽고, 없으면 specify→plan→tasks 순으로 만든다.
2. **구현은 tasks.md 체크리스트**를 따른다. 완료 시 `- [ ]` → `- [x]`.
3. **`/speckit-converge` 는 tasks.md 를 rewrite 하지 않는다** — 잔여 갭만 하단 Phase 로 append.
4. brownfield 프로젝트는 상당 기능이 이미 있을 수 있다. 중복 구현 전에 코드·`[x]` 태스크를 확인한다.
5. 웹/데스크톱 패리티 등 **out-of-scope Assumptions** 는 새 feature 로 분리하는 것을 선호한다.
6. 기본 integration 은 **grok** 이며, 동일 레포에 claude / codex / agy 스킬도 multi-install 되어 있을 수 있다.

### 관련 링크

- Spec Kit: https://github.com/github/spec-kit
- 로컬 CLI: `specify` (uv tool, 버전은 `specify version`)

<!-- SPECKIT-AGENT-GUIDE:END -->
