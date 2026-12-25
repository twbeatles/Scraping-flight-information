# Project Audit — 기능 구현 및 런타임 안정성

- 감사일: 2026-12-25
- 대상: `Scraping-flight-information` (Flight Bot v2.5, UI/UX 전면 개선 이후)
- 방식: 읽기 전용 감사. 제품 코드는 수정하지 않았고 보고서(`PROJECT_AUDIT.md`)만 작성했다.
- 직전 감사(`PROJECT_AUDIT.md` 2026-11-29)의 remediation 4건과 개선 백로그 라운드가 현재 코드에 반영돼 있음을 확인하고, 본 문서는 현재 코드 기준의 판정만 기록한다.

## 1. Executive Summary

- 프로젝트 전체 상태: 핵심 검색 흐름(API-first → DOM fallback → 수동 모드)이 동작하고, 직전 감사의 4개 이슈(테스트 teardown 크래시, 국제선 키 재시도, 알림 인원 스키마, README 열 수)는 모두 코드에서 수정 확인됐다.
- 전체 위험도: **Low-Medium**. 데이터 손상·유실 경로는 확인되지 않았다. 남은 문제는 특정 조건에서 발동하는 복구 가능 수준이다.
- 이번 감사에서 새로 확인한 실제 범위의 문제 2건:
  1. 국내선 페이지네이션 중간(2페이지 이후) search-key 만료에는 재시도가 없고 즉시 중단된다. 국제선은 첫·중간 페이지 모두 1회 갱신을 지원하므로 비대칭이다 (Likely, Medium).
  2. 마지막 검색 스냅샷이 1000건으로 고정 잘리며, 설정 상한(2000건) 이하의 검색 결과도 재실행 시 일부만 복원된다. 조용한 잘림이며 라이브 재검색으로 복구된다 (Confirmed, Low).
- 데이터 손상 가능성: **낮음**. DB 쓰기는 파라미터 바인딩·명시적 commit·스레드-로컬 커넥션·WAL을 사용하고, 손상 DB는 백업 후 재생성된다. 설정·세션 저장은 atomic write다.
- 가장 먼저 수정할 문제: 국내선 중간 페이지 키 재시도 대칭화, 스냅샷 상한 정합화이다. 둘 다 기존 테스트 패턴을 미러링하면 된다.

## 2. Project Understanding

- 목적: 인터파크 항공(NOL 표면)의 국내선·국제선 실시간 가격을 Playwright로 수집해 PySide6 데스크톱 앱에서 비교·필터·캘린더·알림·내보내기를 제공하는 도구.
- 주요 진입점: [gui_v2.py](gui_v2.py) → [app/main_window.py](app/main_window.py) → [app/mainwindow](app/mainwindow) 믹스인. 스크래핑 공개 진입점은 [scraper_v2.py](scraper_v2.py) (`FlightSearcher`, `ParallelSearcher`, `PlaywrightScraper`).
- 핵심 모듈: `scraping/search_flow/*`(재시도·API-first·수동모드), `scraping/interpark/*`(어댑터·URL·셀렉터·JS), `scraping/domestic/*`·`scraping/international/*`(추출), `scraping/playwright_api/*`(fetch·키·캐시), `core/*`(공항·파라미터·설정), `storage/*`(SQLite), `ui/workers_parallel/*`(병렬 워커), `ui/*`(테이블·다이얼로그·내보내기).
- 데이터 저장: SQLite(`flight_data.db`, 스레드-로컬 커넥션 + WAL) + `user_preferences.json`/세션 JSON(atomic write) + 인메모리 검색 캐시(TTL·용량 상한·lock 보호) + 텔레메트리 JSONL(회전 상한).
- 외부 의존성: NOL/인터파크 실사이트(검색 페이지·결과 API), Playwright 관리 브라우저(Chrome/Edge/Chromium), PySide6, openpyxl, PyInstaller 빌드.
- 핵심 실행 흐름:

```text
SearchPanel 입력 → 검증 → FlightSearcher.search → 캐시 조회
  → InterparkAirSource.search → run_search(브라우저 기동·탐색·API-first)
  → 국내왕복은 가는편/오는편 조합, 그 외 API 페이지네이션
  → 실패 시 DOM fallback → 그래도 실패 시 수동 모드
  → FlightResult 리스트 → 테이블·요약·DB(가격 히스토리·최근검색)·캐시 저장
```

- 사이트 연동 흐름:

```text
InterparkAdapterConfig(canonical tour.yanolja.com + legacy travel.interpark.com fallback)
  → build_interpark_search_url(국내 a:CODE / 국제 c:CITY 매핑)
  → navigate_to_search → attach_interpark_response_listener(네트워크에서 search key 캡처)
  → resolve_search_key / wait_for_search_key / 국내선 bootstrap GET
  → API-first POST 페이지네이션(국내 cap 30 / 국제 cap 50, 빈 페이지 1회 재시도)
  → INVALID_CACHE_SEARCH_KEY → 키 갱신 후 1회 재시도(국제선은 전 구간, 국내선은 1페이지만)
  → 실패 시 DOM 대기(_wait_for_results, 셀렉터 라운드로빈 + GENERIC_RESULTS_READY_JS)
  → 그래도 실패 시 수동 모드(visible 브라우저 + [추출] 버튼)
```

- 백그라운드 흐름: `AlertAutoCheckWorker`·`DateRangeWorker`·`MultiWorker`(QThread + ThreadPoolExecutor, 최대 2 병렬)가 스레드별 `FlightSearcher` 인스턴스로 호출하고 시그널로 UI에 반영한다.
- 직전 감사 remediation 확인: pytest teardown 크래시 수정, 국제선 invalid-key 재시도 추가, 알림 child/infant 스키마·다이얼로그·워커 전달, README 13열 수정이 모두 현재 코드에 존재한다.

## 3. Audit Coverage & Limitations

- git: 작업 시작 시 `git status --short --branch` → `main...origin/main`, 미커밋 변경은 `.gitignore`(`.fast/` 추가)와 `.vscode/settings.json`(로컬 mypy 경로) 2건뿐이며 제품 코드 변경이 아니다. `git diff --check` clean.
- CodeGraph (`.codegraph/` 존재, 인덱스 사용 가능): `codegraph_explore` 8회(진입 흐름, 저장소·마이그레이션, 설정·검증·export, 알림·병렬 워커·취소, 국내/국제 키 재시도·수동모드·텔레메트리, 캐시·취소·effective price, file_io·브라우저·export, 국제 status 폴링). `FlightSearcher` 호출자 24곳, `FlightDatabase` 호출자 27곳, `FlightResult` 참조 81곳의 blast radius를 확인했다.
- 직접 열람한 모듈: `scraping/searcher.py`(캐시 잠금·역직렬화), `scraping/search_flow/orchestration/*`(context/browser/extraction/failures), `scraping/interpark/{adapter,urls,selectors,runtime,network_listener}`, `scraping/domestic/api/service.py`·`key_refresh.py`, `scraping/international/api.py`, `scraping/playwright_api/{cache,keys,fetch}`, `scraping/playwright_browser.py`(프로필 락), `storage/{flight_database,schema,db_alerts,db_last_search,db_telemetry}`, `core/{search_params,file_io,preferences}`, `ui/{export_helpers,dialogs_tools_price_alert,dialogs_search_multi,dialogs_search_date_range,dialogs_base,search_panel_actions,workers_alerts,workers_search,workers_parallel/*}`, `app/{main_window,session_manager,mainwindow/*}`.
- 실행한 읽기 전용 검증:
  - `python -m pytest -q` → **256 passed, 2 skipped** (10.49초, exit 0). 직전 감사의 종료 크래시(`0xC0000005`)는 재현되지 않았다.
  - `pyright --warnings` → **0 errors, 0 warnings, 0 informations**.
  - `ruff check .` → **All checks passed!**
  - `python scripts/check_tracked_text.py --check-lf` → **271 tracked text files: OK**.
  - `git diff --check` → clean.
- 확인하지 못한 영역: 실사이트 라이브 프로브(네트워크 변동 영역 — `scripts/live_smoke_search.py`, `live_selector_probe.py` 등은 존재만 확인하고 실행하지 않음), Windows 이외 OS, PyInstaller 동결 EXE, 장시간 알림 루프 실측. 운영 데이터를 건드리는 테스트와 패키지 설치는 수행하지 않았다.

## 4. Findings

### [ISSUE-001] 국내선 중간 페이지 search-key 만료에 재시도가 없음 (국제선과 비대칭)

- 위치: [scraping/domestic/api/service.py](scraping/domestic/api/service.py) 123~142행 (`_fetch_page_with_single_retry` 이후 invalid-key 분기). 대조군: [scraping/international/api.py](scraping/international/api.py) 272~353행 (`_refresh_key_once`, 첫 페이지 299행·중간 페이지 348행).
- 심각도 및 우선순위: **Medium / P1 (먼저 수정)**.
- 신뢰도: **Likely**.
- 문제 및 발생 조건: 국내선은 `page_number == 1 and not key_retry_used`일 때만 `_refresh_domestic_search_key`로 1회 갱신하고, 2페이지 이후에 `INVALID_CACHE_SEARCH_KEY`가 오면 갱신 없이 `domestic_api_key_expired`를 기록하고 루프를 break한다. 국제선은 첫 페이지와 중간 페이지 모두 `_refresh_key_once`로 1회 갱신한다. 국내선 cap이 30페이지라 수 분에 걸친 페이지네이션 도중 키 TTL 만료가 발생하면 국내선만 저속 DOM 폴백이나 수동 모드로 떨어진다.
- 실제 영향: 데이터 손상 없음. 느린 복구(DOM 전체 스크롤)와 거짓 수동모드 전환 가능성. 사용자에게는 "검색 결과 없음/수동 모드"로 보인다.
- 코드·테스트 근거: 국내선 분기는 1페이지 조건을 명시하고, 141행은 갱신 시도 없이 즉시 기록·break한다. 국제선은 `_refresh_key_once`가 `key_retry_used` 플래그 하나로 첫·중간 페이지를 모두 커버한다. 기존 회귀 테스트 `test_domestic_api.py`는 1페이지 재시도만 커버하고 중간 페이지는 커버하지 않는다.
- 반증 검토 및 보호 장치: 빈 페이지 1회 재시도(`_fetch_page_with_single_retry`)는 falsy payload에만 걸리고, 만료 키의 에러 payload는 truthy dict라 이 경로를 타지 못한다. `wait_for_search_key`(최대 12초)는 검색 시작 시점 키에만 유효하고 페이지네이션 중 만료를 커버하지 않는다. `_wait_for_domestic_status`는 결과 POST 전 대기라 중간 만료와 무관하다. 따라서 막아주는 장치가 없다.
- 호출 관계 및 영향 범위: `extract_domestic_api_flights_data` ← `PlaywrightScraper._extract_domestic_prices` ← API-first/DOM 경로 전부. 요약 라벨의 truncated 경고와는 별개라 "키 만료" 힌트가 노출되지 않는다.
- 권장 수정 방향: 국제선과 대칭으로 국내선도 페이지 번호와 무관하게 1회 갱신을 허용한다 (예: `if not key_retry_used` 조건으로 완화하고 갱신 후 `continue`). 재시도 소진 시 기존 `domestic_api_key_expired` 기록을 유지한다.
- 회귀 테스트: 1페이지 정상 + N페이지(`N>=2`)에 `INVALID_CACHE_SEARCH_KEY` 에러 payload를 반환하는 fake `page_fetch_json`으로 (a) 키 갱신 후 전체 건수가 맞고 (b) 갱신 실패 시 `api_failure_reason`이 `domestic_api_key_expired`이며 (c) DOM 폴백으로 이어짐을 단언한다. 기존 국제선 테스트(`international_api_key_expired` 계열)를 국내선용으로 미러링한다.

### [ISSUE-002] 마지막 검색 스냅샷이 1000건으로 고정 잘림 (설정 상한 2000건과 불일치)

- 위치: [storage/db_last_search.py](storage/db_last_search.py) 49~55행 (`limit = 1000`). 대조군: [core/preferences/normalize.py](core/preferences/normalize.py) 112행 (`max_results` 상한 2000), [ui/dialogs_tools_settings/general_tab.py](ui/dialogs_tools_settings/general_tab.py) 47행 (`spin_limit.setRange(50, 2000)`).
- 심각도 및 우선순위: **Low / P2 (안정성 개선)**.
- 신뢰도: **Confirmed**.
- 문제 및 발생 조건: 사용자가 검색 결과 제한을 1000 초과(최대 2000)로 설정하고 1000건을 초과하는 결과를 얻은 뒤 앱을 재실행하면, DB 스냅샷은 상위 1000건(가격순이 아니라 수집 순서 상위)만 복원한다. 잘림은 `logger.info`로만 남고 UI 경고가 없다.
- 실제 영향: 즐겨찾기·알림·히스토리 같은 사용자 데이터 손실이 아니라 스냅샷 완전성 문제다. 라이브 재검색으로 완전히 복구된다. 다만 "어제 1500건을 봤는데 재실행하니 1000건"으로 보여 혼선을 준다.
- 코드·테스트 근거: `save_last_search_results`는 `limit = 1000` 하드코딩 후 `results[:limit]`만 `executemany`한다. `normalize.py`와 설정 다이얼로그는 2000까지 허용한다. 복원 경로(`get_last_search_results`, [app/mainwindow/session.py](app/mainwindow/session.py) 98~159행)는 잘림 여부를 표시하지 않고 건수만 로그에 남긴다.
- 반증 검토 및 보호 장치: 세션 JSON 저장(`SessionManager.save_session`)에는 상한이 없어 파일 저장은 전체를 보존한다. DB 스냅샷 잘림이 검색 결과 자체를 바꾸지 않으며, 재검색이 가능하므로 영구 손실이 아니다. 캐시·DB 오염 방지 로직(`FlightResult.__post_init__` 강제, 캐시 역직렬화 스킵 로그)과도 무관하다.
- 호출 관계 및 영향 범위: `MainWindow._search_finished` → `save_last_search_results` → 재실행 시 `_restore_last_search` → `_apply_filter`. 테이블·필터·export에는 영향 없고 복원 직후의 표시 건수에만 영향 준다.
- 권장 수정 방향: (a) 스냅샷 상한을 `max_results` 설정값과 같은 출처(2000 또는 설정값)로 올리거나, (b) 상한을 유지하되 복원 시 "상위 N건만 복원됨 — 새로 조회 권장" 문구를 progress/status에 표시한다. (a)와 (b) 중 하나만 해도 혼선이 해소된다.
- 회귀 테스트: `max_results=2000`에 해당하는 fake 결과 1500건을 `save_last_search_results`에 저장한 뒤 `get_last_search_results` 복원 건수가 1500(또는 정책 상한)이고, 상한 유지 시 잘림 안내 플래그가 남음을 단언한다.

### 직전 감사 이슈의 현재 상태 (재보고 아님)

- pytest 종료 크래시: 이번 실행에서 **재현되지 않음** (`256 passed, 2 skipped`, exit 0). `tests/conftest.py` teardown 픽스처 유지 확인.
- 국제선 invalid-key 재시도: [scraping/international/api.py](scraping/international/api.py) 29~99행·272~353행에 판정·갱신·실패 기록·generic 덮기 방지가 존재한다. 해결 유지.
- 가격 알림 child/infant 누락: [storage/models.py](storage/models.py) 60~61행, [storage/schema.py](storage/schema.py) 87~88행·마이그레이션 202~203행, [storage/db_alerts.py](storage/db_alerts.py) 26~27행·47행, [ui/dialogs_tools_price_alert.py](ui/dialogs_tools_price_alert.py) 133~145행·258행, [ui/workers_alerts.py](ui/workers_alerts.py) 85~86행·122~123행에 전 구간 전달이 존재한다. 해결 유지.
- README 13열: [README.md](README.md) 405행이 "13열 결과 테이블"로 표기된다. 해결 유지.

## 5. Potential Functional Gaps

- **확인된 공백 — 없음.** 직전 감사의 확인된 공백(국제선 키 재시도, 알림 인원, 총원 검증, 프로필 락 문구)은 모두 코드에 반영됐다. 승객 검증은 `passenger_validation_error` 단일 출처로 패널·알림이 공유하고, 다중 목적지(2~5곳)·날짜 범위(최대 30일) 상한은 다이얼로그와 워커 양쪽에서 강제된다.
- **가능성 높은 공백 — 실사이트 드리프트의 자동 감지 부재.** NOL 리뉴얼 대응 어댑터·셀렉터·프로브 스크립트(`live_selector_probe`, `live_smoke_search`, `live_api_payload_dump`, `live_dom_api_audit`)는 갖췄지만 CI·스케줄에서 돌지 않고 릴리스 전 수동 실행이 원칙이다. 사이트 변경은 조용히 오므로 API 컨트랙트·셀렉터가 깨지면 첫 신호가 사용자 제보가 된다. 완화 요소는 GENERIC 폴백 셀렉터·수동 모드다.
- **검증 필요 가설 — 장시간 자동 알림 루프의 누적 상태.** `AlertAutoCheckWorker`는 취소·브라우저 정리가 갖춰져 있으나, 수 시간 이상 반복 점검 시 스레드별 `FlightSearcher` 생성·종료 반복과 캐시 TTL(alert 45초) 상호작용을 실측하지 않았다. 제품 코드상 누수 경로는 보이지 않으나 장시간 실측이 필요하다.
- **검증 필요 가설 — 이중 실행 시 두 번째 인스턴스의 UX.** 프로필 락 감지(`_looks_like_profile_lock`)와 안내 문구는 추가됐으나, 실제 이중 실행의 에러 문구 육안은 이번 감사에서 수행하지 않았다.

## 6. Documentation Mismatches

- [README.md](README.md) 341행 "250+ 테스트 케이스"는 현재 스위트(`256 passed, 2 skipped`)와 정합한다. 수치 불일치가 아니다.
- [README.md](README.md) 403~416행 프로젝트 구조도는 facade 시절 파일명(`components_search_panel.py`, `workers_*.py`) 중심으로 서술하고, 현재의 `search_panel_*`·`dialogs_search_*`·`workers_search`·`workers_parallel/*`·`dialogs_tools_settings/*` 분리를 일부만 반영한다. 실제 파일은 존재하므로 빌드·실행 오류가 아니라 탐색성 문제다. 구조도에 분리 패키지를 한 줄씩 추가하면 해소된다.
- [README.md](README.md)의 기능 설명(API-first, 수동 모드, 캐시·DB·export 정책, 단축키, 설정 범위)은 코드와 일치한다. `claude.md`의 릴리스 프로브 체크리스트와 `gemini.md`의 facade·패키지 맵도 현재 구조와 일치한다.
- `FlightBot_v2.5.spec` hiddenimports는 `ui.workers_parallel.{base,multi,dates}`, `ui.export_helpers`, `ui.theme_tokens`, `scraping.playwright_api.*`, `ui.search_panel_*`, `ui.dialogs_tools_*`를 포함해 현재 분리를 커버한다. `ui.components_search_panel` 항목은 기존 파일이 남아 있어 무해하다.
- `AGENTS.md`는 루트에 존재하며 본 감사 절차와 일치한다. 직전 감사에서 "루트에 없다"고 기록된 것과 달리 현재는 존재한다.

## 7. Recommended Fix Plan

### Phase 1 — 즉시 수정

- ISSUE-001: 국내선 중간 페이지 키 갱신을 국제선과 대칭으로 완화 (`page_number == 1` 조건 제거, 1회 플래그 유지). 난이도 낮음. 기존 국제선 테스트 미러링.
- ISSUE-002: 스냅샷 상한 정합화 또는 잘림 안내 표시. 난이도 낮음. DB 마이그레이션 없이 상수·문구 수준이다.

### Phase 2 — 안정성 개선

- 라이브 셀렉터·API 프로브의 주기 실행 문서화(릴리스 체크리스트 고정) 또는 네트워크 가능 환경에서만 도는 별도 워크플로 분리.
- 이중 실행 시 두 번째 인스턴스의 에러 문구 육안 확인.
- 장시간 알림 루프의 메모리·핸들 실측(수 시간 soak, 운영 데이터가 아닌 격리 DB 사용).

### Phase 3 — 구조 개선

- `FlightSearcher` 캐시 역직렬화의 미지 키 스킵 로깅 유지(현재 양호 — 스키마 진화 시 silent drop 추적 가능).
- `ParallelSearcher` facade 유지 방침 유지(삭제가 아니라 방향 확정 — 현재 docstring에 유지 방침이 명시돼 있다).
- 실제 코드는 수정하지 않는다.

## 8. Test Recommendations

- **Unit:** (a) 국내선 중간 페이지 invalid-key 재시도 — fake `page_fetch_json`이 N페이지에 에러 payload를 반환할 때 갱신 후 전체 건수·`api_failure_reason` 단언. (b) 스냅샷 상한 — 1500건 저장 후 복원 건수·잘림 안내 단언. (c) 세션·캐시 오염 행 — 문자열/`None`/음수 가격 행이 스킵·강제되는지 단언 (기존 `test_audit_improvements` 확장).
- **Integration:** API-first 성공 시 DOM fallback 미실행, 국내 왕복 조합 경로 사용, `api_pages_truncated` 경고 문구 노출을 fake page fetch로 검증 (기존 `test_site_resilience` 패턴 확장).
- **End-to-End:** `live_smoke_search --max-results 5` 릴리스 전 실행을 체크리스트에 고정. 이중 실행 시 두 번째 인스턴스의 에러 메시지 육안 확인.
- **Concurrency:** 기존 캐시 격리·DB 동시 쓰기 테스트 유지 + 병렬 워커 취소(`cancel()` 후 브라우저 정리·스레드 종료) 타이밍 테스트 추가.
- **Regression:** ISSUE-001·002 수정 후 해당 파일 단독 실행과 전체 스위트 exit code 0 단언을 게이트에 유지. README 수치 같은 문서 수치는 테스트 대상에서 제외.
- **Platform-specific:** Windows 프로필 락·한글 경로 저장·HiDPI 레이아웃은 현행대로 통과. macOS/Linux 실행은 미지원 범위임을 README가 명시하므로 테스트 의무 없음.

## 9. Final Assessment

- **기능 정확성: Good.** 핵심 검색·필터·알림·export가 동작하고, 직전 감사의 알림 인원 스큐와 국제선 키 재시도 부재가 해소됐다. 남은 국내선 중간 페이지 비대칭은 특정 조건(장시간 페이지네이션 중 만료)에서만 발동한다.
- **런타임 안정성: Good.** 브라우저 실패·취소·종료 경로에 정리가 있고, 수동 모드가 최후 복구선으로 살아 있다. `closeEvent`는 전역 7초 데드라인의 병렬 대기로 개선됐고, 워커 취소는 lock·searcher 추적으로 보호된다. pytest 종료 크래시는 이번 실행에서 재현되지 않았다.
- **데이터 무결성: Good.** 파라미터 바인딩·WAL·atomic write·손상 DB 백업-재생성이 갖춰져 있고, 오염 입력도 강제·스킵된다. 스냅샷 1000건 잘림은 완전성 안내 수준이지 사용자 데이터 손실이 아니다.
- **오류 복구: Good.** API→DOM→수동 3단 폴백과 재시도·truncation 표시가 있으나, 국내선 중간 페이지 키 만료 경로만 비대칭이다.
- **호환성: Acceptable.** Windows 10/11 타깃에 한정하면 경로·인코딩·프로필 처리가 일관된다. 타 OS는 지원 범위 밖이다.
- **테스트 신뢰도: Good.** `pytest` 256 passed 자체가 녹색이고 exit code도 0이며, `pyright`·`ruff`·LF 게이트도 독립적으로 녹색이다. 라이브 프로브는 수동이라는 한계가 남는다.

**가장 먼저 수정할 문제 3개:**

1. 국내선 중간 페이지 search-key 만료 재시도 대칭화 (ISSUE-001, Medium/Likely).
2. 마지막 검색 스냅샷 상한 정합화 또는 잘림 안내 (ISSUE-002, Low/Confirmed).
3. 라이브 셀렉터 및 API 프로브의 릴리스 체크리스트 고정 (프로세스 개선, 문서 수준).

## 10. Remediation Status (2026-12-25 적용)

본 감사에서 제안한 항목 중 코드·문서로 반영한 내역이다. 제품 동작 변경은 아래 두 건이며, 나머지는 검증 후 유지·잔여로 구분했다.

- ISSUE-001 완료: `scraping/domestic/api/service.py`의 invalid-key 분기에서 `page_number == 1` 조건을 제거해 중간 페이지 만료도 1회 갱신한다. 로그에 페이지 번호를 포함했다. 회귀 테스트 2건 추가(`tests/test_domestic_api.py` — 중간 페이지 갱신 성공, 갱신 실패 시 `domestic_api_key_expired` 기록).
- ISSUE-002 완료: `storage/db_last_search.py`에 `LAST_SEARCH_SNAPSHOT_LIMIT = 2000` 상수를 두고 스냅샷 상한을 검색 상한 정책(50~2000)과 일치시켰다. 기존 상한 고정 테스트를 정책 정합 테스트로 갱신했다(`test_last_search_cache_limit_matches_result_policy`, 2205건 저장 → 2000건 복원).
- 테스트 권고 (c) 반영: 캐시 역직렬화 오염 행 고정 테스트 2건 추가(`tests/test_audit_improvements.py` — 비-dict·미지 키 행 스킵, 오기 가격 강제).
- README 구조도 수정: `README.md` 프로젝트 구조도의 `ui/` 항목을 현재 분리(`search_panel_*`, `dialogs_*`, `workers_search`·`workers_alerts`·`workers_parallel/*`, `styles.py` 등 facade 포함)로 갱신했다.
- Phase 2 중 "별도 워크플로 분리"는 이미 충족 확인: `live-smoke.yml`이 수동 실행 전용 워크플로로 분리돼 있고 `quality.yml`은 pyright·LF 게이트만 수행한다. 이중 실행 문구 육안 확인과 장시간 알림 soak 실측은 잔여 수동 항목으로 남긴다.
