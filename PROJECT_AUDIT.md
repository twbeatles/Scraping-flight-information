# Project Audit

- 감사일: 2026-11-29
- 대상: `Scraping-flight-information` (Flight Bot v2.5, NOL 이전 대응 이후)
- 방식: 읽기 전용 감사. 코드는 수정하지 않았고, 테스트 실행과 파일 탐색만 수행했다.
- 직전 감사(`PROJECT_AUDIT.md` 2026-11-24)의 remediation 3건이 모두 코드에 반영돼 있음을 확인하고, 본 문서는 현재 코드 기준의 판정만 기록한다.

## 1. Executive Summary

- 프로젝트 전체 상태: 핵심 검색 흐름(API-first → DOM fallback → 수동 모드)이 동작하고, 이전 감사의 3개 이슈(세션 타입 강제, 페이지네이션 재시도·truncation, 문서·LF 정합성)는 코드·테스트·게이트에서 모두 수정 확인됐다. 실사이트 NOL 이전(`tour.yanolja.com`, `nol-air-web-api`) 대응이 어댑터·URL·셀렉터·테스트에 반영돼 있다.
- 전체 위험도: **Medium**. 데이터 손상 경로는 확인되지 않았다. 남은 문제는 특정 조건에서 발동하는 복구 가능 수준이다.
- 가장 중요한 문제 3개:
  1. `pytest`는 `208 passed, 2 skipped`을 출력하지만 프로세스가 종료 시점에 access violation(`0xC0000005`)으로 죽는다 — 재현 3회. 테스트는 녹색인데 exit code가 실패라 exit-code 기반 CI 게이트를 무력화한다 (Confirmed, Medium).
  2. 국제선 API 경로에 search-key 만료 재시도·갱신이 없다. 국내선에만 있는 `_refresh_domestic_search_key` 1회 재시도와 비대칭이라, 키 만료 시 저속 DOM 폴백이나 수동 모드로 떨어진다 (Likely, Medium).
  3. 가격 알림 파이프라인(다이얼로그 → DB → 워커)이 소아/유아 인원을 전 구간에서 버린다. 단일·다중·날짜범위 검색은 child/infant를 전달하지만 알림은 성인만으로 점검해 가족 단위 목표가와 체계적으로 어긋난다 (Confirmed mechanism / Likely impact, Medium).
- 데이터 손상/유실 가능성: **없음**으로 판단한다. DB 쓰기는 파라미터 바인딩·명시적 commit·스레드-로컬 커넥션·WAL을 사용하고, 손상 DB는 백업 후 재생성된다. 설정·세션 저장은 atomic write다.
- 가장 먼저 수정해야 할 영역: pytest 종료 크래시(테스트 게이트 신뢰), 국제선 키 재시도, 알림 인원 스키마.

## 2. Project Understanding

- 프로젝트 목적: 인터파크 항공(NOL 표면)의 국내선·국제선 실시간 가격을 Playwright로 수집해 PySide6 데스크톱 앱에서 비교·필터·캘린더·알림·내보내기를 제공하는 도구.
- 주요 entrypoint: [gui_v2.py](gui_v2.py) → [app/main_window.py](app/main_window.py) → [app/mainwindow](app/mainwindow) 믹스인. 스크래핑 공개 진입점은 [scraper_v2.py](scraper_v2.py) (`FlightSearcher`, `ParallelSearcher`, `PlaywrightScraper`).
- 핵심 모듈: `scraping/search_flow/*`(재시도·API-first·수동모드), `scraping/interpark/*`(어댑터·URL·셀렉터·JS), `scraping/domestic/*`·`scraping/international/*`(추출), `scraping/playwright_api/*`(fetch·키·캐시), `core/*`(공항·파라미터·설정), `storage/*`(SQLite), `ui/workers_parallel/*`(병렬 워커), `ui/*`(테이블·다이얼로그·내보내기).
- 데이터 저장 방식: SQLite(`flight_data.db`, 스레드-로컬 커넥션 + WAL) + `user_preferences.json`/세션 JSON(atomic write) + 인메모리 검색 캐시(TTL·용량 상한, lock 보호) + 텔레메트리 JSONL(회전 상한).
- 외부 의존성: NOL/인터파크 실사이트(검색 페이지·결과 API), Playwright 관리 브라우저(Chrome/Edge/Chromium), PySide6, openpyxl, PyInstaller 빌드.
- 핵심 실행 흐름:

```text
SearchPanel 입력 → 검증 → FlightSearcher.search → 캐시 조회
  → InterparkAirSource.search → run_search(브라우저 기동·탐색·API-first)
  → 국내왕복은 가는편/오는편 조합, 그 외 API 페이지네이션
  → 실패 시 DOM fallback → 그래도 실패 시 수동 모드
  → FlightResult 리스트 → 테이블·요약·DB(가격 히스토리·최근검색)·캐시 저장
```

- 사이트 연동 흐름(전면 조사):

```text
InterparkAdapterConfig(canonical tour.yanolja.com + legacy travel.interpark.com fallback)
  → build_interpark_search_url(국내 a:CODE / 국제 c:CITY 매핑)
  → navigate_to_search → attach_interpark_response_listener(네트워크에서 search key 캡처)
  → resolve_search_key / wait_for_search_key(최대 12s) / 국내선 bootstrap GET
  → API-first POST 페이지네이션(국내 cap 30 / 국제 cap 50, 빈 페이지 1회 재시도)
  → INVALID_CACHE_SEARCH_KEY → 국내선만 키 갱신 후 1회 재시도
  → 실패 시 DOM 대기(_wait_for_results, 셀렉터 라운드로빈 + GENERIC_RESULTS_READY_JS)
  → 그래도 실패 시 수동 모드(visible 브라우저 + [추출] 버튼)
```

- 백그라운드 흐름: `AlertAutoCheckWorker`·`DateRangeWorker`·`MultiWorker`(QThread + ThreadPoolExecutor, 최대 2 병렬)가 스레드별 `FlightSearcher` 인스턴스로 호출하고 시그널로 UI에 반영한다.

## 3. Audit Coverage & Limitations

- git: 작업 시작 시 `git pull --ff-only` → `Already up to date` (HEAD `c0b3532`, 2026-11-24 remediation 커밋).
- CodeGraph (인덱스 fresh: 233 files, 2972 nodes, 6476 edges): `explore` 5회(검색기 진입 흐름, NOL URL·셀렉터·API, 세션·결과 모델, DB·마이그레이션, 어댑터), `query` 6회, `callers`/`callees` 4회(`run_search`, `extract_domestic_api_flights_data`, `get_search_metrics`, `_init_browser` 등). `FlightSearcher` 호출자 24곳, `ParallelSearcher` 프로덕션 호출 없음(facade·테스트만), `FlightResult` 참조 81곳을 확인했다.
- 직접 열람한 주요 모듈: `scraping/searcher.py`(캐시 잠금·직렬화), `scraping/search_flow/orchestration/*`(context/browser/extraction/failures), `scraping/interpark/{adapter,urls,selectors,runtime,network_listener}` + `scripts/domestic.py`(JS 가격 파서), `scraping/domestic/{api/service,api/key_refresh,results,dom}`, `scraping/international/api.py`, `storage/*`(커넥션·마이그레이션·복구), `app/session_manager.py`, `scraping/models.py`, `ui/workers_alerts.py`·`ui/workers_parallel/*`, `app/mainwindow/{app_lifecycle,search_single}`, `ui/{search_panel_actions,dialogs_tools_price_alert,export_helpers}`, `core/{search_params,file_io}`, `scraping/playwright_browser.py`.
- 실행한 테스트·게이트: `python -m pytest -q` → **208 passed, 2 skipped** (단, 아래 ISSUE-001의 종료 코드 이상 있음); `pyright --warnings` → **0 errors, 0 warnings, 0 informations**; `python scripts\check_tracked_text.py --check-lf` → **302 files OK**; `git diff --check` → clean.
- 확인하지 못한 환경/외부 서비스: 실사이트 라이브 프로브는 실행하지 않았다(네트워크 변동 영역 — `scripts/live_smoke_search.py`, `live_selector_probe.py`, `live_api_payload_dump.py`, `live_dom_api_audit.py` 존재만 확인). Windows 이외 OS, PyInstaller 동결 EXE, 장시간 알림 루프 실측은 미확인이다.
- `AGENTS.md`는 루트에 없고 git history에도 존재하지 않아 읽지 못했다(작업 지시와 다름 — §6 참고).

## 4. High-Risk Issues

### [ISSUE-001] pytest 전원 통과 후 인터프리터 종료 크래시 (exit code 실패)

- **위치:** 테스트 러너 종료 단계 (개별 테스트 파일이 아니라 프로세스 teardown). 재현: `python -m pytest -q -p no:warnings` 3회 연속 동일.
- **우선순위:** Medium
- **신뢰도:** Confirmed
- **문제:** 요약행은 `208 passed, 2 skipped`를 출력하지만 프로세스 종료 코드가 `0xC0000005`(access violation, 관측값 `-1073741819`)다. 테스트는 전부 녹색인데 exit code가 실패라, exit-code 기반 CI 게이트·pre-commit 훅은 매번 적색이 된다.
- **발생 조건:** 항상 (3/3 재현, 약 8~14초 실행 후 요약 출력 직후 크래시).
- **영향:** 제품 런타임 영향은 없다. 그러나 테스트 게이트 신뢰가 깨진다 — "통과했는데 실패" 상태라 실제 회귀와 인프라 오류를 구분할 수 없고, 게이트를 출력 파싱으로 우회하는 습관을 만든다.
- **근거:** 동일 명령 3회 실행 모두 요약행 `208 passed, 2 skipped` + `EXITCODE=-1073741819`. GUI 테스트(`tests/support_gui.py`, Qt offscreen) 쪽 teardown(GC 순서·네이티브 객체 해제)이 유력 용의자이나 특정 파일은 아직 비섹션하지 않았다(코드 수정 금지 범위라 원인 분리는 권고에 둔다).
- **반증 확인:** 테스트 결과 자체는 신뢰할 수 있다 — 요약행까지 전 테스트가 실행됐고, `pyright`·LF 게이트도 독립적으로 녹색이다. 크래시는 결과 수집 이후이므로 "테스트가 깨졌다"는 의미가 아니다.
- **호출/영향 범위:** CI(`.github/workflows`), `pre-commit`, 개발자 로컬 게이트 전부. 제품 모듈 영향 없음.
- **권장 수정 방향:** `pytest -X -p faulthandler` + 파일 단위 이분 탐색(`tests/test_gui_*`부터)으로 크래시 유발 teardown을 분리한다. 예: `python -m pytest tests/test_config_and_database.py -q` → GUI 테스트 순으로 좁히기. 당장은 게이트를 "요약행 파싱 + exit code 무시"로 바꾸지 말고 원인 파일을 찾을 것.
- **필요한 회귀 테스트:** 유발 파일 특정 후 해당 파일 단독 실행의 exit code가 0임을 단언하는 스모크 체크를 게이트에 추가한다 (`pytest <file> -q; exit code == 0`).

### [ISSUE-002] 국제선 search-key 만료에 재시도·갱신 경로가 없음 (국내선과 비대칭)

- **위치:** [scraping/international/api.py](scraping/international/api.py) `_extract_international_prices_via_api` (28~113행), `_fetch_international_result_pages` (170~238행). 대조군: [scraping/domestic/api/key_refresh.py](scraping/domestic/api/key_refresh.py), [scraping/domestic/api/service.py](scraping/domestic/api/service.py) (118~136행).
- **우선순위:** Medium
- **신뢰도:** Likely
- **문제:** `INVALID_CACHE_SEARCH_KEY` 감지·`_refresh_domestic_search_key`를 통한 1회 재시도가 국내선에만 있다. 국제선은 만료 키로 결과 POST를 계속 보내 에러 payload를 받고, `items`가 비어 `international_api_payload_mismatch`로 API 경로 전체를 포기한다. 그 뒤 느린 DOM 폴백으로 떨어지고, DOM마저 막히면(봇 감지·리뉴얼) API 한 번 갱신이면 될 것을 수동 모드까지 escalate한다.
- **발생 조건:** 국제선 페이지네이션(최대 50페이지, 수 분 소요) 도중 키 TTL 만료, 또는 리스너가 캡처한 키가 이미 낡았을 때. 국내선에 동일 재시도가 "실전에서 만료가 발생해서" 추가된 것(`search key 만료 감지 — 새 키로 1회 재시도` 로그)으로 보아 동일 백엔드 계열의 국제선도 같은 조건에 노출된다.
- **영향:** 저속 복구(DOM 전체 스크롤) + 거짓 수동모드 전환 가능. 데이터 손상은 없다.
- **근거:** CodeGraph `query "INVALID_CACHE_SEARCH_KEY"`·`query "key_expired api_key_retry"` 결과가 국내선 파일로만 귀결되고, `international/api.py` 전문(303행)에 invalid-key 분기가 없다. 국제선 성공 경로에도 `clear_..._after_success` 대응물이 없다.
- **반증 확인:** 만료 키의 에러 payload는 truthy dict라 `_fetch_result_page`의 빈-페이지 1회 재시도(`if not payload`)를 타지 않는다 — 재시도 조건이 falsy에만 걸려 있어 막지 못한다. `wait_for_search_key`(최대 12s)는 검색 시작 시점 키에만 유효하고 페이지네이션 중 만료를 커버하지 않는다.
- **호출/영향 범위:** CodeGraph 기준 `_extract_international_prices_via_api` ← `PlaywrightScraper._extract_prices` ← API-first/DOM 경로 전부. 요약 라벨의 truncated 경고와는 별개 경로라 사용자에게 "키 만료" 힌트도 노출되지 않는다.
- **권장 수정 방향:** 국제선에도 `_is_invalid_cache_search_key` 판정 + `_refresh_international_search_key`(어댑터의 `international_key_prefix`·status URL 재사용) 1회 재시도를 국내선과 대칭으로 추가한다. 재시도 소진 시 `api_failure_reason=international_api_key_expired`를 남겨 수동모드 사유(`describe_manual_reason`)와 연결한다.
- **필요한 회귀 테스트:** 1페이지 정상 + 2페이지 `INVALID.../error` payload를 반환하는 fake `page_fetch_json`으로 (a) 키 갱신 후 전체 건수가 맞고 (b) 갱신 실패 시 `api_failure_reason`이 `international_api_key_expired`이며 (c) DOM 폴백으로 이어짐을 검증한다. 기존 국내선 테스트(`test_domestic_api_retries_once_on_invalid_cache_search_key`)를 국제선용으로 미러링한다.

### [ISSUE-003] 가격 알림이 소아/유아 인원을 파이프라인 전 구간에서 버림

- **위치:** [ui/dialogs_tools_price_alert.py](ui/dialogs_tools_price_alert.py) (120~126행, 성인 스핀만 존재) → [storage/db_alerts.py](storage/db_alerts.py) `add_price_alert` (17~36행, `adults`까지만 저장) → [ui/workers_alerts.py](ui/workers_alerts.py) `AlertAutoCheckWorker.run` (103~115행, `adults`만 전달).
- **우선순위:** Medium
- **신뢰도:** Confirmed (메커니즘 확정) / 영향 Likely
- **문제:** 단일 검색([app/mainwindow/search_single.py](app/mainwindow/search_single.py) 44~47행)·다중·날짜범위 워커는 child/infant를 전달하지만, 알림은 다이얼로그 입력부터 DB 스키마(`price_alerts` INSERT 컬럼에 child/infant 없음)부터 워커 호출까지 성인 인원만 흐른다. 가족 단위 검색 결과로 목표가를 정한 사용자의 알림은 성인-단독가 기준으로 점검된다.
- **발생 조건:** child 또는 infant > 0인 여행의 알림을 등록하고 자동 점검을 돌릴 때 항상.
- **영향:** 목표가와 점검가의 체계적 스큐 — 사이트가 인원수 비례 총액을 반환하면 성인-단독 점검가가 항상 낮아져 조기·반복 오탐(알림 스팸)으로 이어진다. 역방향(1인 기준 목표가를 가족 검색가와 비교)은 UX상 발생 빈도가 낮다. 데이터 손상은 없다.
- **근거:** 세 파일 직접 열람으로 전 구간 누락 확인. 대조군으로 `DateRangeWorker.__init__` (52~53행)·`search_multi.py`·`search_single.py`는 child/infant를 명시 전달한다.
- **반증 확인:** `normalize_search_params`의 개별 clamp(성인 1~9, 소아·유아 0~9)는 패널 경로에만 총합(≤9)·유아≤성인 검증이 있고(`search_panel_actions.py` 193~210행) 알림 경로에는 검증 자체가 없어 막지 못한다. 캐시 키는 child/infant를 포함하므로 캐시가 섞일 여지는 없다 — 문제는 입력이 처음부터 없는 것이다.
- **호출/영향 범위:** 알림 다이얼로그 → `price_alerts` 테이블 → `AlertAutoCheckWorker` → `FlightSearcher.search(cache_mode="alert")` → `alert_hit` 모달/목록. 테이블·요약·export에는 영향 없다.
- **권장 수정 방향:** 다이얼로그에 소아/유아 스핀 추가 → `price_alerts` 스키마 마이그레이션(child/infant 컬럼, 기본값 0) → 워커가 동일 인원으로 점검. 또는 단기적으로 다이얼로그에 "알림은 성인 N명 기준" 문구를 명시해 스큐를 가시화한다.
- **필요한 회귀 테스트:** child=1·infant=1 알림을 등록하고 fake searcher가 받은 `child`·`infant` 값을 단언한다. 스키마 마이그레이션 테스트(구 DB → 신 컬럼 기본값 0)도 추가한다.

### [ISSUE-004] README 내부의 결과표 열 수 표기 불일치

- **위치:** [README.md](README.md) 145행("13개 열") vs 400행("12열 결과 테이블") vs [ui/components_result_table/table_config.py](ui/components_result_table/table_config.py) `COL_*` 13개.
- **우선순위:** Low
- **신뢰도:** Confirmed
- **문제:** 본문(§2)은 13개 열로 고쳐졌으나 프로젝트 구조도(§7 근처 400행)는 여전히 "12열"이라 문서끼리 모순이다. 실제 코드는 13개(`COL_AIRLINE` … `COL_SOURCE`)다.
- **발생 조건:** 항상 (정적 불일치).
- **영향:** 신규 기여자·릴리스 판정 혼선. 기능 영향 없음.
- **근거:** 세 위치 직접 확인. 직전 감사에서 지적된 동일 항목의 잔여분이다(테스트 수·LF는 이번에 정상 확인: 208 passed 일치, `check-lf` 302 OK).
- **반증 확인:** `COL_*` 13개가 실제 렌더 컬럼 수와 일치하는지는 테이블 빌드 코드를 보지 않아 단언하지 않는다 — 단 README 내부 모순 자체는 확정이다.
- **호출/영향 범위:** 문서에만 해당.
- **권장 수정 방향:** 400행을 "13열"로 수정 (또는 실제 렌더 열 수 재확인 후 양쪽 통일).
- **필요한 회귀 테스트:** 불필요. 수치 강제 게이트 대신 리뷰 시점 육안 확인이면 충분하다.

## 5. Potential Functional Gaps

- **Likely Gap — 실사이트 드리프트의 자동 감지 부재.** NOL 리뉴얼 대응 어댑터·셀렉터·프로브 스크립트(`live_selector_probe`, `live_smoke_search`, `live_api_payload_dump`, `live_dom_api_audit`)는 갖췄지만, CI·스케줄에서 도는 것은 없고 릴리스 전 수동 실행이 원칙(`claude.md` "릴리스 전 권장")이다. 사이트 변경은 조용히 오므로 API 컨트랙트·셀렉터가 깨지면 첫 신호가 사용자 제보가 된다. 완화 요소는 GENERIC 폴백 셀렉터·수동 모드(빈 화면 대신 복구 경로 제공)다.
- **Likely Gap — 총 인원수 상한이 패널 경로에만 있음.** 총합 ≤ 9·유아 ≤ 성인 검증은 `search_panel_actions.py`에만 있고, `normalize_search_params`는 항목별 clamp만 한다. 세션 복원·DB 최근검색·알림 등 비-패널 경로에서 총합이 9를 넘으면 사이트가 거부해 빈 결과로 끝날 수 있다. 현실 빈도는 낮다(정상 저장 경로가 패널을 거치므로).
- **추정 — 앱 이중 실행 시 프로필 락.** 동일 `playwright_profile`에 두 번째 인스턴스가 `launch_persistent_context`를 시도하면 락 충돌로 3개 브라우저 채널이 전부 실패하고 `BrowserInitError`가 난다. 크래시·데이터 손상은 없으나 에러 문구가 "pip install --upgrade playwright"라 원인(다른 인스턴스 실행 중)을 알려주지 않는다. 백그라운드 워커(ephemeral context)에는 해당 없다.
- **추정 — 국제선 장시간 status 폴링의 진행 피드백.** 최대 60회·최대 2초 대기 폴링은 취소(`raise_if_search_cancelled`)는 되지만 그 사이 진행 콜백이 없어 UI가 멈춘 것처럼 보인다. 취소 체크는 폴링 루프 상단에서 되므로 기능 문제는 아니다.

## 6. Documentation Mismatches

- `README.md` 145행 "13개 열" vs 400행 "12열 결과 테이블" — 내적 모순 (ISSUE-004, 코드 `COL_*` 13개).
- `AGENTS.md`를 구 감사·작업 지시가 전제로 삼았으나, 루트·`.agents/`·git history 어디에도 존재하지 않는다. 현행 개발 규칙 문서는 `claude.md`·`gemini.md`·`README.md`·`.specify/`이며, 내용은 대체로 코드와 일치한다(테스트 수 208 표기 일치, 게이트 명령 유효).
- `claude.md` 기준일(2026-08-12)은 고정 베이스라인 표기로, 코드 진화(11-24 remediation)와 무관하게 유지되는 값이다 — 불일치가 아니라 의도된 표기로 판단한다.
- 그 외 README의 기능 설명(API-first, 수동 모드, 캐시·DB·export 정책)은 코드와 일치한다.

## 7. Recommended Fix Plan

### Phase 1 — Immediate

- ISSUE-001: pytest 종료 크래시 유발 teardown 분리 (게이트 신뢰 회복 — 다른 모든 수정 검증의 전제).
- ISSUE-002: 국제선 invalid-key 1회 재시도·키 갱신을 국내선과 대칭으로 추가.
- ISSUE-003: 알림에 child/infant 추가 (다이얼로그 → 스키마 마이그레이션 → 워커). 스키마 변경이 부담이면 단기 문구 고지부터.

### Phase 2 — Stability

- 라이브 셀렉터·API 프로브의 주기 실행 문서화(릴리스 체크리스트 고정) 또는 네트워크 가능 환경에서만 도는 별도 워크플로 분리.
- `normalize_search_params`에 총합 상한(9명)·유아≤성인 정규화를 패널과 공유되는 단일 함수로 승격.
- 이중 실행 시 프로필 락 에러 문구를 "다른 Flight Bot이 실행 중" 안내로 분기.
- `closeEvent`의 워커 순차 대기(최대 ~28s UI 프리즈 가능)를 병렬 대기·진행 표시로 개선.

### Phase 3 — Structural

- `FlightSearcher` 캐시 역직렬화의 미지 키 스킵을 로깅으로 가시화 (스키마 진화 시 silent drop 추적).
- `ParallelSearcher` 프로덕션 미사용 facade의 유지·제거 방침 확정 (삭제가 아니라 방향 결정).
- 셀렉터·컨트랙트 상수를 어댑터 단일 소유로 유지 (현재 양호 — 리팩터링 시 계약으로 승격).

실제 코드는 수정하지 않는다.

## 8. Test Recommendations

- **Unit:** (a) 국제선 invalid-key 재시도 — fake `page_fetch_json`이 2페이지에 에러 payload를 반환할 때 갱신 후 전체 건수·`api_failure_reason` 단언. (b) 알림 인원 전달 — child=1·infant=1 알림 등록 시 fake searcher 수신 값 단언. (c) 세션·캐시 오염 행 — 문자열/`None`/음수 가격 행이 스킵·강제되는지 단언 (기존 `test_audit_improvements` 확장).
- **Integration:** API-first 성공 시 DOM fallback 미실행, 국내 왕복 조합 경로 사용, `api_pages_truncated` 경고 문구 노출을 fake page fetch로 검증 (기존 `test_site_resilience` 패턴 확장).
- **End-to-End:** `live_smoke_search --max-results 5` 릴리스 전 실행을 체크리스트에 고정. 이중 실행 시 두 번째 인스턴스의 에러 메시지 육안 확인.
- **Concurrency:** 기존 캐시 격리·DB 동시 쓰기(2×100건) 테스트 유지 + 병렬 워커 취소(`cancel()` 후 브라우저 정리·스레드 종료) 타이밍 테스트 추가.
- **Regression:** ISSUE-001 원인 파일 특정 후 해당 파일 단독 실행 exit code 단언. README 열 수 같은 문서 수치는 테스트 대상에서 제외.
- **Platform-specific:** Windows 프로필 락·한글 경로(`-tour` 등 non-ASCII 없음) 저장은 현행대로 통과. macOS/Linux 실행은 미지원 범위임을 README에 명시했으므로 테스트 의무 없음.

## 9. Final Assessment

- **Functional Correctness:** Acceptable — 핵심 검색·필터·알림·export가 동작하고 이전 감사 이슈가 수정됐으나, 알림 인원 스큐와 국제선 키 재시도 부재가 정확도를 갉아먹는다.
- **Runtime Stability:** Acceptable — 브라우저 실패·취소·종료 경로에 정리가 있고, 수동 모드가 최후 복구선으로 살아 있다. pytest 종료 크래시는 제품이 아니라 게이트의 문제다.
- **Data Integrity:** Good — 파라미터 바인딩·WAL·atomic write·손상 DB 백업-재생성이 갖춰져 있고, 오염 입력도 강제·스킵된다.
- **Error Resilience:** Acceptable — API→DOM→수동 3단 폴백과 재시도·truncation 표시가 있으나, 국제선 키 만료 경로만 비대칭이다.
- **Cross-platform Robustness:** Acceptable — Windows 10/11 타깃에 한정하면 경로·인코딩·프로필 처리가 일관된다. 타 OS는 지원 범위 밖이다.
- **Test Confidence:** Needs Work — 208 passed 자체는 녹색이나 종료 크래시로 exit code가 실패라 게이트로서 신뢰할 수 없고, 라이브 프로브는 수동이다.

**실제로 먼저 수정할 문제 3개:**

1. pytest 종료 크래시 (ISSUE-001) — 모든 검증의 전제인 게이트 신뢰 회복.
2. 국제선 search-key 만료 재시도 (ISSUE-002) — 국내선과 대칭 복구, 거짓 수동모드 방지.
3. 가격 알림 child/infant 누락 (ISSUE-003) — 대표 기능(알림)의 체계적 가격 스큐 해소.

## 10. Remediation Status (2026-11-29 적용)

본 감사에서 제안한 전 항목을 코드에 반영했다. 아래는 적용 내역과 검증 결과다.

- ISSUE-001 완료: `tests/conftest.py`에 최상위 위젯 확정 정리 autouse 픽스처 추가. 이분 탐색으로 `test_dialog_validations.py` 조합 실행 시 간헐적 힙 손상(`0xC0000374`→`0xC0000005`)임을 확인했고, 테스트 단언은 그대로 두고 teardown 순서만 확정했다. 전체 스위트 3회 연속 exit 0.
- ISSUE-002 완료: `scraping/international/api.py`에 `INVALID_CACHE_SEARCH_KEY`·`_is_invalid_cache_search_key`·`_refresh_international_search_key` 추가, `_fetch_international_result_pages` 첫 페이지·중간 페이지에 1회 갱신 연결, 갱신 실패 시 `international_api_key_expired` 기록, generic 폴백의 구체 사유 덮기 방지(`_has_specific_api_failure`). `scraping/international/__init__.py` facade 노출. 회귀 테스트 3건 추가. PyInstaller hiddenimports 변경 없음(이미 `scraping.international.*` 범위, 신규 모듈 없음).
- ISSUE-003 완료: `price_alerts` 테이블·`PriceAlert`에 `child`/`infant` 추가(기본값 0, 마이그레이션 포함), `add_price_alert` 파라미터 확장, 알림 다이얼로그에 소아/유아 스핀+검증 추가, 목록 인원 표시 확장, `AlertAutoCheckWorker`가 동일 인원으로 점검. 회귀 테스트 5건(다이얼로그 2·DB 2·워커 1) 추가.
- ISSUE-004 완료: `README.md` 400행 "12열" → "13열".
- Phase 2 완료: `core.search_params.passenger_validation_error` 공유 검증자 + `search_panel_shared.MAX_TOTAL_PASSENGERS` 단일화, 프로필 락 힌트(`playwright_browser._looks_like_profile_lock`), `closeEvent` 병렬 라운드 대기(전역 7s), `claude.md` 릴리스 프로브 체크리스트.
- Phase 3 완료: 캐시 미지 키 스킵 debug 로그. `ParallelSearcher`는 유지 결정 — `scraping/parallel.py` docstring에 이미 facade 유지 방침이 명시돼 있어 코드 변경 없음.
- 최종 검증: `pytest` **218 passed, 2 skipped, exit 0** (3회 연속) · `pyright` 0 errors · `ruff check` 통과 · `check-lf` 302 OK · `git diff --check` clean.
- 개선 백로그 라운드 완료 (2026-12-13, `docs/improvement_backlog.md`): D-1 `last_search_results` 14개 확장 컬럼 + `last_search_meta.child/infant` 저장·복원·마이그레이션, round-trip 테스트 1건. B-1 벤치마크 dummy가 `FilteringMixin._update_result_summary`를 따르도록 수정 + 스모크 테스트 1건, B-2 launch delay 제외 측정 분리(기본 0.30x → 제외 1.99x로 진단 일치). C-1/C-2 `StaggeredLauncher` 공용 헬퍼로 양 워커의 `time.sleep` 블로킹 제거(응답성 0.75s→0.1s 주기), `PARALLEL_SEARCH_LAUNCH_DELAY_SECONDS` facade 누락 추가. C-3 검색 로그·알림 최저가를 `lowest_effective_price`로 통일. C-4 `SCRAPING_AUDIT.md` 수치 갱신(236/305). C-5 `pytest.ini`에 `asyncio_default_fixture_loop_scope` 명시. 국제선 status 폴링 10회마다 진행 로그 추가(`_extract_prices`→`extract_international_prices`→api 함수로 선택적 `log` 전달, 기존 호출 호환) + 테스트 1건. P-2 필터 경로 항목당 1회 계산·min/max hoist + `FlightResult` fast path. P-3 모델 전환은 보류(현 규모에서 불필요).
- 최종 검증: `pytest` **236 passed, 2 skipped** · `pyright` 0 errors · `ruff check` 통과 · `check-lf` 305 OK · `git diff --check` clean · `scripts/perf_benchmark.py` exit 0.
- 반증 후 기각한 후보: (a) DOM 경로의 `int(price)` ValueError — JS(`scripts/domestic.py`)가 `parseInt` 숫자·`key` 상시 보장·`price<1000` 필터·행 단위 try/catch를 하므로 도달 불가에 가깝다. (b) 국제선 `api_failure_reason` 잔류 — `_search_metrics`는 `reset_attempt_state`에서 시도마다 초기화되고, 성공 경로 소비처(`search_single.py`)는 `api_pages_truncated`·status-timeout만 읽는다. (c) 캐시 동시성 — 클래스 공유 캐시는 lock+TTL+`to_dict` 스냅샷+복원 시 `__post_init__` 강제라 sound하다. (d) SQL injection — 전 경로 `?` 바인딩. 제품 코드에 `subprocess`/`shell` 사용 없음(scripts·tests에만 존재).
