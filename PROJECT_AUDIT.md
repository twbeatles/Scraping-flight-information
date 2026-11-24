# Project Audit

- 감사일: 2026-11-24
- 대상: `Scraping-flight-information` (Flight Bot v2.5, NOL 이전 대응 이후 상태)
- 방식: 읽기 전용 감사. 코드는 수정하지 않았고, 테스트 실행·재현 스크립트는 `$env:TEMP`에서만 수행했다.
- 이전 감사 메모(`IMPLEMENTATION_SITE_AUDIT_2026-05-11.md`, 기존 `SCRAPING_AUDIT.md`)는 이력으로 남기고, 본 문서는 현재 코드 기준의 판정만 기록한다.

## Remediation Status (2026-11-24 적용)

감사 제안은 모두 반영됐다. 코드 변경은 리뷰용으로 미커밋 상태다.

- ISSUE-001 완료: `FlightResult.__post_init__`에서 숫자/불리언 강제, `effective_flight_price` 내성 강화, `load_session` 행 검증·스킵·스키마 경고, `_load_session` 복원. 회귀 테스트 3건 추가.
- ISSUE-002 완료: 국내/국제 페이지네이션에 페이지 단건 1회 재시도 + 중단 시 `api_pages_truncated=True` 전파, 경고 문구 일반화. 회귀 테스트 4건 추가.
- ISSUE-003 완료: README 13열, `AGENTS.md`·`claude.md`·`gemini.md` 수치 갱신, CRLF 10건 → LF (게이트 `Checked 301 tracked text files: OK`).
- Phase 2·3: 세션 스키마 경고, `ParallelSearcher` 호환 shim 명시, 릴리스 전 프로브 주기 문서화(`AGENTS.md`·`claude.md`). `check-lf`는 `quality.yml`에 이미 강제되어 있어 추가 작업 없음.
- 추가 회귀 테스트: 캐시 격리, DB 동시 쓰기(2×100건).
- 최종 검증: `pytest` 208 passed·2 skipped, `pyright` 0 errors, `ruff` 통과, `check-lf` 통과.

## 1. Executive Summary

- 프로젝트 전체 상태: 핵심 검색 흐름(API-first → DOM fallback → 수동 모드)은 동작하고, 캐시·DB·워커의 동시성 기본기가 갖춰져 있다. 실사이트 NOL 이전(`tour.yanolja.com`, `nol-air-web-api`) 대응이 코드·문서·테스트에 반영된 상태다.
- 전체 위험도: **중간(Medium)**. 데이터 손상 경로는 확인되지 않았고, 남은 문제는 특정 조건에서만 발동하는 복구 가능 수준이다.
- 가장 중요한 문제 3개:
  1. 세션 파일의 오염된 타입이 로드 경로에서 무방비로 `FlightResult`에 들어가 렌더 단계에서 예외를 일으킨다 (Confirmed, Medium).
  2. 페이지네이션 중간에 빈 페이지가 오면 경고 없이 부분 결과로 끝나 최저가 비교가 조용히 틀어질 수 있다 (Likely, Medium).
  3. 문서·게이트 수치의 정합성이 깨져 있다 (테스트 수 표기, 결과표 열 수, LF 게이트 적색) (Confirmed, Low).
- 데이터 손상/유실 가능성: **없음**으로 판단한다. DB 쓰기는 파라미터 바인딩·명시적 commit·스레드별 커넥션·WAL을 사용하고, 손상 DB는 백업 후 재생성된다. 설정·세션 저장은 atomic write다.
- 가장 먼저 수정해야 할 영역: `SessionManager.load_session`의 결과 타입 검증(또는 `FlightResult` 생성 시점 강제), 페이지네이션 중단 시 `api_pages_truncated` 표시.

## 2. Project Understanding

- 프로젝트 목적: 인터파크 항공(NOL 표면)의 국내선·국제선 실시간 가격을 Playwright로 수집해 PySide6 데스크톱 앱에서 비교·필터·캘린더·알림·내보내기를 제공하는 도구.
- 주요 entrypoint: [gui_v2.py](gui_v2.py) → [app/main_window.py](app/main_window.py) → [app/mainwindow/*](app/mainwindow) 믹스인. 스크래핑 공개 진입점은 [scraper_v2.py](scraper_v2.py) (`FlightSearcher`, `ParallelSearcher`, `PlaywrightScraper`).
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

백그라운드 흐름: `AlertAutoCheckWorker`·`DateRangeWorker`·`MultiWorker`(QThread + ThreadPoolExecutor, 최대 2 병렬)가 `FlightSearcher`를 스레드별 인스턴스로 호출하고, 시그널로 UI에 반영한다.

## 3. Audit Coverage & Limitations

- 실제 확인한 주요 모듈: `scraping/searcher.py`(캐시 잠금·직렬화), `storage/flight_database.py`·`db_history_logs.py`·`db_alerts.py`·`db_last_search.py`(커넥션·트랜잭션·마이그레이션), `app/session_manager.py`·`app/mainwindow/session.py`·`filtering.py`(세션 복원·렌더), `ui/workers_alerts.py`·`workers_parallel/*`(취소·정리), `scraping/parallel.py`(호출 관계), `scraping/domestic/api/service.py`·`scraping/international/api.py`(페이지네이션 중단), `ui/export_helpers.py`(수식 주입), `core/*`(검증·원자 저장), 종료 경로(`app_lifecycle.py`), `.gitignore`(민감 산출물 제외).
- CodeGraph로 분석한 호출 관계: `FlightSearcher` 호출자 24곳, 캐시 키 읽기/쓰기 경로, `ParallelSearcher` 호출자(프로덕션 호출 없음 — facade·테스트만), `_apply_filter` 호출자 12곳, `AlertAutoCheckWorker` 정의·호출, DB 믹스인 호출 관계. `explore`·`callers`·`query`를 사용했고, `codegraph status`로 인덱스 상태(232 files, 2880 nodes)를 확인했다.
- 실행한 테스트: `python -m pytest -q` → **199 passed, 2 skipped**; `python -m pyright` → **0 errors, 0 warnings**; `python scripts\check_tracked_text.py --check-lf` → **실패(4개 파일 CRLF)**. 세션 타입 결함은 `$env:TEMP` 재현 스크립트로 실증했다(아래 ISSUE-001 근거).
- 확인하지 못한 환경/외부 서비스: 실사이트 라이브 재프로브는 이번 감사에서 실행하지 않았다(네트워크 변동 영역). Windows 이외 OS에서의 실행, PyInstaller 동결 EXE에서의 동작, 장시간 알림 루프의 실측은 미확인이다.
- CodeGraph 또는 분석상의 한계: 로컬 `.codegraph` 인덱스가 2026-11-24 변경분을 포함하지 않았다(`test_site_resilience` 미인덱싱 확인). 해당 범위는 `Select-String` 직접 검색과 파일 열람으로 보완했으므로 본 보고서의 모든 파일 인용은 디스크 원본 기준이다.

## 4. High-Risk Issues

### [ISSUE-001] 세션 파일 타입 미검증 → 로드 후 렌더 단계에서 무방비 예외

- **위치:** [app/session_manager.py](app/session_manager.py) `SessionManager.load_session` (74~110행), [app/mainwindow/session.py](app/mainwindow/session.py) `_load_session` (56~68행)
- **우선순위:** Medium
- **신뢰도:** Confirmed
- **문제:** `load_session`이 결과 행을 타입 강제 없이 `FlightResult(...)`에 그대로 넣어 반환한다. `price`/`stops` 등에 문자열이 들어 있으면 이후 `effective_flight_price`의 `int(...)`와 `f"{price:,}원"` 포맷에서 `ValueError`가 발생한다. `_load_session`은 `_apply_filter()` 호출부를 `try`로 감싸지 않아 예외가 Qt 슬롯에서 그대로 전파되고, `all_results`는 교체됐는데 테이블은 갱신되지 않은 불일치 상태가 남는다.
- **발생 조건:** 사용자가 오염·변조된 세션 JSON을 파일 다이얼로그로 여는 경우. (정상 저장은 항상 숫자를 쓰므로 정상 경로에서는 발동하지 않는다.)
- **영향:** 세션 불러오기 동작 중단 + 결과 상태 불일치. DB·파일 손상은 없다.
- **근거:** `$env:TEMP` 재현 스크립트 실행 결과 — `"price": "not-a-number"` 행 1건 로드 성공 후 `effective_flight_price`에서 `ValueError: invalid literal for int()`, `f"{price:,}"`에서 `ValueError: Cannot specify ',' with 's'` 발생을 확인했다.
- **반증 확인:** 외곽 `try/except`는 `load_session` 내부에만 있고 타입 오류를 걸러내지 못한다. DB 복원 경로(`_restore_last_search`)는 전체가 `try/except`로 감싸져 있어 같은 결함이 있어도 시작 화면이 죽지 않는다 — 파일 경로에만 containment가 없다는 점이 대비된다. `normalize_search_params`는 파라미터만 정규화하고 결과 행은 손대지 않는다.
- **호출/영향 범위:** CodeGraph 기준 `_apply_filter` 호출자 12곳 중 세션 복원 1곳이 무방비. `lowest_effective_price` 호출자(`filtering.py`, `session.py`, `search_single.py`) 전체가 같은 `int(...)` 가정을 공유하므로, 오염된 `FlightResult`가 어떤 경로로든 `all_results`에 들어가면 동일하게 깨진다.
- **권장 수정 방향:** `load_session`에서 행 단위로 `int()`/`float()`/`bool()` 강제 후 실패 행은 스킵하거나, `FlightResult` 생성 직후 `__post_init__`에서 숫자 필드를 강제한다. `_load_session`의 `_apply_filter()` 호출도 `try`로 감싸 현재 table 상태를 보존한다.
- **필요한 회귀 테스트:** `price`·`stops`에 문자열/`None`/음수가 섞인 세션 JSON을 `load_session`에 넣고 (a) 예외 없이 로드되며 (b) 오염 행이 스킵되거나 숫자로 정규화되고 (c) `_load_session` 경로가 테이블 불일치 없이 완료됨을 검증한다.

### [ISSUE-002] 페이지네이션 중간 빈 페이지 → 경고 없는 부분 결과

- **위치:** [scraping/domestic/api/service.py](scraping/domestic/api/service.py) `extract_domestic_api_flights_data` (100~150행), [scraping/international/api.py](scraping/international/api.py) `_fetch_international_result_pages`·결과 집계부
- **우선순위:** Medium
- **신뢰도:** Likely
- **문제:** 결과 페이지 루프가 빈 페이로드를 만나면 `break`로 종료하고, 지금까지 모은 부분 결과만 반환한다. 이때 `api_pages_truncated`는 `False` 그대로라 UI의 "조회 상한" 경고(`⚠️ ... 일부 결과가 빠졌을 수 있습니다`)가 표시되지 않는다. 사용자는 완전한 최저가 비교인 줄 알고 부분 목록을 본다.
- **발생 조건:** 2페이지 이후에 일시적 빈 응답(`items: []` + 유효 `page` 메타)이 오는 경우. 첫 페이지가 비면 빈 결과로 끝나 DOM fallback으로 이어지므로, 문제는 중간 페이지에서만 발생한다.
- **영향:** 저가 항공편 누락 가능. 데이터 손상은 없다.
- **근거:** 양 경로 모두 `if not payload / if not items: ... break` 구조이며, `break` 분기에서 `pages_truncated`·`total_pages_estimated`를 갱신하지 않는다. 국내선 `service.py`는 초기값을 그대로 반환하고, 국제선 `_fetch_international_result_pages`는 모은 페이지만 돌려준다.
- **반증 확인:** 전체 검색 재시도(`MAX_RETRY_COUNT=3`)는 *검색 실패*에만 동작하고 부분 성공에는 동작하지 않으므로 막지 못한다. `api_failure_reason`은 기록되지만(국내 `domestic_api_payload_mismatch`/국제 `international_api_payload_mismatch`), UI 경고 문구는 `api_pages_truncated`에만 연결되어 사용자에게 노출되지 않는다.
- **호출/영향 범위:** `extract_domestic_api_flights_data` 호출자는 왕복 조합·편도 추출 전부, 국제선은 `_extract_international_prices_via_api` 경유. 요약 라벨(`build_result_summary`)의 `truncated` 플래그가 영향을 받는다.
- **권장 수정 방향:** 빈 페이지 1회는 다음 페이지 1회 재시도 후 그래도 비면 중단하되, 전체 페이지 수 대비 수집 페이지가 부족하면 `api_pages_truncated=True` + 사유를 남긴다. 또는 `fetched_pages < total_pages_estimated`일 때 경고를 표시한다.
- **필요한 회귀 테스트:** 1·2페이지는 정상, 3페이지가 빈 `items`를 반환하는 fake `page_fetch_json`으로 (a) 재시도 후 복구되면 전체 건수가 맞고 (b) 복구 실패 시 `api_pages_truncated`가 `True`이며 (c) 요약 문구에 경고가 포함됨을 검증한다.

### [ISSUE-003] 문서·게이트 수치 정합성 붕괴

- **위치:** [README.md](README.md) 145행, [AGENTS.md](AGENTS.md) 25행·[claude.md](claude.md)·`gemini.md`, `scripts/check_tracked_text.py` 게이트
- **우선순위:** Low
- **신뢰도:** Confirmed
- **문제:** (a) README는 결과표를 "12개 열"이라 설명하지만 [table_config.py](ui/components_result_table/table_config.py)의 `COL_*`는 0~12번 13개다. (b) `AGENTS.md`·`claude.md`의 "최근 확인 결과 `186 passed`"는 현재 `199 passed, 2 skipped`와 다르다. (c) 문서화된 게이트 `check_tracked_text.py --check-lf`를 실행하면 `.specify/*.json` 2건 + `claude.md` + `gemini.md`의 CRLF로 현재도 실패한다.
- **발생 조건:** 항상 (정적 불일치).
- **영향:** 릴리스 판정·신규 기여자 안내 오류. 기능 영향 없음.
- **근거:** 위 파일 직접 확인 + 이번 감사 실행 결과(`199 passed, 2 skipped`, LF 4건 실패 출력).
- **반증 확인:** `pyright --warnings` 플래그는 유효함을 확인했다(`--help`에 존재, 실행 시 `0 errors`). 즉 게이트 명령 자체가 아니라 수치·개행만 틀렸다.
- **호출/영향 범위:** 문서에만 해당. `.github` 워크플로가 LF 게이트를 강제하면 CI 적색 요인이 된다.
- **권장 수정 방향:** 수치 갱신(13열 또는 열 정의 재확인, 199 passed), 개행은 `check-lf` 제외 목록에 의도 포함이 아니라면 LF로 통일.
- **필요한 회귀 테스트:** 문서 수치 테스트는 과하다. 대신 `check-lf`를 CI에 고정하고 실패 시 머지 차단으로 대체한다.

## 5. Potential Functional Gaps

- **결과 페이지 단건 재시도 부재 (Likely Gap).** 페이지네이션 루프는 페이지 단위 재시도를 하지 않고, 실패하면 루프를 끊거나 전체 검색(최대 3회)을 처음부터 다시 한다. 일시적 장애에 과도하게 비싼 복구다. ISSUE-002의 권장 수정과 함께 처리하는 것이 자연스럽다.
- **세션 스키마 버전 검증 부재 (추정).** `load_session`은 `schema_version`을 읽지만 값 검증을 하지 않는다. 현재 스키마가 하나뿐이라 실해는 없으나, 향후 v3 도입 시 구형 파일이 조용히 잘못 해석될 수 있다.
- **강제 종료 시 고아 브라우저 (추정).** 정상 종료(`closeEvent`)는 searcher 정리·DB close를 수행하지만, 프로세스 강제 종료 시 Playwright 자식 프로세스가 남을 수 있다. 앱 코드로 완전히 막을 수 있는 영역은 아니라서 환경 제약으로 기록한다.
- **`ParallelSearcher`의 프로덕션 미사용 (Confirmed Gap이 아닌 구조 관찰).** CodeGraph 호출자 분석 결과 실제 호출은 facade export와 smoke 테스트뿐이고, 실제 병렬 팬아웃은 `ui/workers_parallel/*`가 담당한다. 삭제가 아니라 공개 API 호환 유지 차원으로 보이며, 위험으로 보지 않는다.

## 6. Documentation Mismatches

- README "12개 열" ↔ 실제 13개 컬럼 상수: ISSUE-003(a)에 기록. 없음이 아니라 있음.
- `AGENTS.md`·`claude.md`의 테스트 수·게이트 결과 표기: ISSUE-003(b)에 기록.
- LF 게이트와 실제 개행: ISSUE-003(c)에 기록.
- 그 외 아키텍처 설명(`AGENTS.md` 구조도, facade 목록, 스크래핑 규칙 13항)은 현재 코드와 일치함을 확인했다. `InterparkAirSource.base_url`은 어댑터를 경유하므로 NOL 이전 후에도 하드코딩된 구 URL이 남지 않았고, `InterparkTicketSource`의 `nol.interpark.com` 표기는 미구현 placeholder의 선행 표기로 기능 영향이 없다.

## 7. Recommended Fix Plan

### Phase 1 — Immediate

1. ISSUE-001: 세션 로드 결과 타입 강제 + `_load_session` containment. (데이터 무결성은 아니지만 사용자 대면 실패이며 수정이 작다.)
2. ISSUE-002: 페이지네이션 중단 시 `api_pages_truncated` 전파 + 1회 재시도. (조용한 최저가 누락 방지.)

### Phase 2 — Stability

3. 결과 페이지 단건 재시도·백오프 적용 (Phase 1의 2번과 동시).
4. `check-lf` 게이트 복구(CRLF 4건 정리) 후 CI 고정, 문서 수치(13열·199 passed) 갱신.
5. 세션 `schema_version` 검증 추가 (향후 호환성).

### Phase 3 — Structural

6. `ParallelSearcher`를 공개 API 호환 shim으로 명시하거나 실제 워커와 구현을 공유하도록 정리 (기능 변경 없이 구조만).
7. 라이브 프로브(`live_selector_probe`·`live_smoke_search`) 정기 실행 문서화 — 사이트 변경은 조용히 오므로 릴리스 전 수동 실행을 프로세스로 고정.

실제 코드는 수정하지 않는다.

## 8. Test Recommendations

- **ISSUE-001 회귀 (Unit):** `price`에 `"abc"`·`None`, `stops`에 `"many"`, `is_round_trip`에 `"yes"`를 넣은 세션 JSON → `load_session`이 예외 없이 반환하고, 오염 행이 스킵/정규화되며, `effective_flight_price`·`,` 포맷이 모두 동작해야 한다.
- **ISSUE-002 회귀 (Integration, fake page):** 3페이지 중 2페이지만 반환하는 `page_fetch_json` fake → `api_pages_truncated is True` + 요약 문구에 `⚠️` 포함. 복구 fake(재시도 시 정상) → 전체 건수 일치 + 경고 없음.
- **세션 복원 E2E (GUI, `qapp`):** 오염 세션 파일을 `_load_session`에 투입 → 예외 없이 경고 다이얼로그 + 기존 테이블 보존. 정상 세션 → 행 수·최저가·요약 문구 일치.
- **취소 동시성 (Integration):** `DateRangeWorker`·`AlertAutoCheckWorker` 실행 중 `cancel()` → 5초 내 스레드 종료 + `searcher.close()` 호출 + 고아 `page` 없음. 기존 `test_parallel_workers.py` 패턴을 따른다.
- **DB 동시성 (Concurrency):** 2개 스레드에서 같은 DB 파일에 `add_price_history`·`update_alert_check`를 200회씩 병행 → `database is locked` 예외 없음 + 행 수 정확. (현재 WAL+5s timeout·스레드 로컬 커넥션의 실증을 고정한다.)
- **캐시 격리 (Unit):** 캐시 적중 결과 객체를 호출자가 변형해도 다음 조회 결과가 오염되지 않음 (`to_dict` 직렬화 덕분 — 현재 통과하므로 회귀 고정용).
- **내보내기 (Unit):** `=`, `+`, `-`, `@` 및 선행 공백으로 시작하는 항공사/혜택 라벨 → CSV·XLSX 셀에 `'` prefix로 저장됨. (현재 `sanitize_export_cell` 동작 고정용.)
- **플랫폼 (Platform-specific):** Windows cp949 콘솔에서도 한글 로그·CSV(`utf-8-sig` BOM) 깨짐 없음. 동결 EXE(`sys.frozen`)에서 DB·프로필 경로가 `%LOCALAPPDATA%\FlightBot`으로 잡힘.

## 9. Final Assessment

| 영역 | 평가 | 근거 |
| --- | --- | --- |
| Functional Correctness | Acceptable | 핵심 검색·비교·알림·내보내기 동작. 단 세션 오염 입력과 부분 페이지네이션에서 실패/침묵이 있다. |
| Runtime Stability | Acceptable | 워커 취소·DB close·재시도·수동모드 폴백이 갖춰짐. 강제 종료 시 고아 프로세스는 환경 한계. |
| Data Integrity | Good | 파라미터 바인딩, 명시 commit, 스레드-로컬 커넥션+WAL, 손상 DB 백업-재생성, atomic 파일 저장. 손상 경로 미발견. |
| Error Resilience | Needs Work | 파일 복원 경로의 containment 공백(ISSUE-001)과 부분 결과 침묵(ISSUE-002)이 확정/유력하다. |
| Cross-platform Robustness | Acceptable | Windows 기준 개발·검증. UTF-8 경로·개행 게이트가 있으나 LF 4건 적색이 방치 중. macOS/Linux 실측 없음. |
| Test Confidence | Good | 199 passed·pyright clean. 단 라이브 사이트·장시간 루프는 테스트 밖에 있어 사이트 변경에 취약하다. |

**먼저 수정할 문제 3개:**

1. 세션 로드 결과 타입 강제 + `_load_session` containment (ISSUE-001).
2. 페이지네이션 중단 시 잘림 경고 전파 + 단건 재시도 (ISSUE-002).
3. LF 게이트 복구와 문서 수치 정합화 (ISSUE-003) — 릴리스 판정의 신뢰 기반이다.
