# Interpark Air Site Contract

- 기준일: 2026-11-24 (NOL 이전 반영; 이전 기준일 2026-08-12)
- 소스: 코드 계약(`scraping/interpark/adapter.py`, `scraping/interpark/contract/*`) + live probe 실측
- 라이브 probe (2026-11-24 로컬):
  - 구 `travel.interpark.com` 검색 URL은 `tour.yanolja.com`으로 리다이렉트 (`channel_from=interpark`付)
  - GMP→CJU 국내: page loaded, search_key=yes (`network_json`), selectors 2/2, API shape OK
    (`items`/`page`/`filter`/`sort`/`airlines`/`locations`/`bestItems`)
  - ICN→NRT 국제: page loaded, search_key=yes (`network_json`), API shape OK
    (`status=COMPLETE`, `bestFares`/`contents`); DOM `data-index`는 8s wait에서 MISS였으나
    12s wait에서 10개 확인 — 국제선 렌더가 느리므로 wait은 any-of + 여유 budget 사용
  - 네트워크/사이트 상태 변동이 있으므로 릴리스 전 `live_selector_probe` / `live_smoke_search`를 재실행한다.

## Surface (검색 페이지)

| 항목 | 계약 |
| --- | --- |
| Origin (canonical) | `https://tour.yanolja.com` (NOL; 2026-11 실측) |
| Origin (legacy) | `https://travel.interpark.com` (리다이렉트 유지, `channel_from=interpark`付) |
| Search URL base | `https://tour.yanolja.com/air/search` (legacy base 폴백 지원) |
| Location prefix | **국내:** 공항 `a:GMP`/`a:ICN` (도시 접기 안 함, `SEL`만 `c:SEL`). **국제:** `CITY_CODES_MAP` (`ICN→SEL`) |
| Date (path) | `YYYYMMDD` |
| Query | `cabin`, `adult`, `child`, `infant` |

예:

```text
https://tour.yanolja.com/air/search/a:GMP-a:CJU-20261224?cabin=ECONOMY&infant=0&child=0&adult=1
https://tour.yanolja.com/air/search/c:SEL-c:TYO-20261224?cabin=ECONOMY&infant=0&child=0&adult=1
```

코드: `build_interpark_search_url()` (`scraping/interpark/urls.py`)

## API base

```text
https://tour.yanolja.com/air/air-api/nol-air-web-api      (canonical, NOL)
https://travel.interpark.com/air/air-api/inpark-air-web-api  (legacy, 폴백)
```

호출 방식: Playwright page context `fetch(..., credentials: 'include')` (same-origin session).
어댑터는 기본 NOL base를 사용하고, 페이지 origin에 따라 base를 유도(`api_base_for_page_url`)
하므로 향후 origin 이전에도 same-origin이 유지된다. 환경변수
`FLIGHTBOT_SITE_ORIGIN` / `FLIGHTBOT_SEARCH_URL_BASE` / `FLIGHTBOT_AIR_API_BASE` /
`FLIGHTBOT_INTERNATIONAL_API_VERSION` 으로 오버라이드 가능.

## Endpoints

| 용도 | Method | Path |
| --- | --- | --- |
| 국제 초기 검색(키 발급) | GET | `/flights/search/{CITY\|AIRPORT:...}/{YYYY-MM-DD}/...` |
| 국제 status | GET | `/international/flights/search/v2/{INTERNATIONAL::key}/status` |
| 국제 결과 | POST | `/international/flights/search/v2/{INTERNATIONAL::key}` |
| 국내 결과 | POST | `/domestic/flights/search/{DOMESTIC::key}` |

버전 상수: `INTERPARK_INTERNATIONAL_API_VERSION = "v2"` (`runtime.py`)

### Search key

| Trip | Prefix | Payload fields |
| --- | --- | --- |
| domestic | `DOMESTIC::` | `key`, `searchKey`, `search_key`, `searchId` |
| international | `INTERNATIONAL::` | 동일 |

키 획득 순서:

1. network listener (URL 또는 JSON; 신/구 base 모두 인식)
2. performance resource timing (`flights/search` fragment 매칭 — origin/version 무관)
3. initial GET bootstrap (국제선 + 국내선; NOL 표면에서 국내선도 initial GET + `/status` 폴링 실측)

국내선 bootstrap: `build_interpark_domestic_api_search_url()` (`AIRPORT:GMP-AIRPORT:CJU/...`,
`cabins=ECONOMY&cabins=BUSINESS`) + `build_domestic_status_url()` 폴링
(`DOMESTIC_STATUS_MAX_POLLS`, 기본 30).

### Request body

국내 결과 POST:

```json
{
  "pageNumber": 1,
  "pageSize": 20,
  "filter": { "byCabins": ["ECONOMY"] }
}
```

국제 결과 POST:

```json
{
  "pageNumber": 1,
  "pageSize": 20,
  "filter": {}
}
```

### Response shape (앱이 읽는 필드)

공통 page meta:

- `page.totalCount` (대체: `totalElements`, `total`)
- `page.pageSize` (대체: `size`, `limit`)
- `page.currentPage` (국제) / `page.pageNumber` (요청 필드명; 대체: `page`)
- 어댑터 헬퍼 `page_total_count_of` / `page_size_of` / `page_number_of` 가 대체 필드를 자동 순회

국내 items:

- buckets: `items[]` (대체: `bestItems`, `contents`, `flights` — 2026-11 실측에 `bestItems` 존재)
- `schedule.departureAt`, `schedule.arrivalAt`, `schedule.marketingCarrier`, `schedule.flightNumber`
- `fares[].totalPrice`, `fares[].benefits[].discountedPrice` / `cardCashback`

국제 items:

- buckets: `bestFares[]`, `contents[]` (대체: `items`, `flights`)
- `schedules[]` + fare 필드 다형 매핑 (`adultPrice`/`totalPrice`/…)
- status payload: `status == "COMPLETE"` (대체 승인값: `DONE`, `SUCCESS`; `state` 필드도 확인), 오류 시 `code` (`errorCode`, `error_code`도 확인)

## DOM wait selectors

대기 방식: round-robin any-of (`SELECTOR_POLL_ROUND_MS`, 기본 500ms) +
일반 신호 폴백 (`GENERIC_RESULTS_READY_JS`: 가격 3+ · 시간 2+ · 카드 1+).
하나의 셀렉터가 stale해도 전체 budget을 소모하지 않는다.

국내:

- `button:has-text("원")`
- `text=/\d{1,3}(,\d{3})+\s*원/`

국제:

- `li[data-index]`, `div[data-index]` (NOL에서도 유효 — 단 렌더까지 10~12s 소요)
- 가격 regex
- 일반 폴백: `[class*="swiper-slide"]`, `section li`, `article` + 가격/시간 텍스트

## Runtime caps

| 상수 | 기본값 |
| --- | --- |
| `DOMESTIC_API_MAX_PAGES` | 30 |
| `INTERNATIONAL_API_MAX_PAGES` | 50 |
| `INTERNATIONAL_STATUS_MAX_POLLS` | 60 |
| `DOMESTIC_STATUS_MAX_POLLS` | 30 (NOL 신규) |
| `SELECTOR_POLL_ROUND_MS` | 500 (신규) |

## 코드에서 수정할 위치 (우선순위)

사이트 변경 시 아래 순서:

1. `scraping/interpark/adapter.py` — base/path/version + schema fields
2. `scraping/interpark/contract/schemas.py` — 필드명/버킷
3. `scraping/interpark/contract/carriers.py` — 항공사 맵
4. `scraping/interpark/urls.py` — URL builder
5. `scraping/interpark/selectors.py` / `scripts/*` — DOM
6. `scraping/domestic/*`, `scraping/international/*` — 정규화 로직만

## 키 대기 / 왕복

| 항목 | 계약 |
| --- | --- |
| Search key wait | `SEARCH_KEY_WAIT_TIMEOUT_SECONDS` (기본 12s), poll `SEARCH_KEY_WAIT_POLL_MS` |
| Return key wait | `SEARCH_KEY_RETURN_WAIT_TIMEOUT_SECONDS` (기본 10s), outbound key exclude |
| Round-trip click candidates | `DOMESTIC_ROUND_TRIP_CLICK_CANDIDATES` (기본 5) |

실패 reason:

- `domestic_api_key_missing` / `domestic_api_key_timeout`
- `domestic_api_key_expired` (`INVALID_CACHE_SEARCH_KEY` — 1회 키 재확보 후 재시도)
- `domestic_return_key_missing` (DOM fallback 가능)

DOM wait (2026-11 NOL live):

- 국내 우선: `button:has-text("원")`, 가격 regex (`직항` 버튼 wait 제거 유지)
- 국제 우선: `li[data-index]` + 가격 regex + 일반 신호 폴백 (8s 단일 pass로는 MISS 가능, 12s+any-of 권장)

## 검증

```powershell
python -m pytest -q
python scripts\live_selector_probe.py --require-search-key --check-api-shape
python scripts\live_smoke_search.py --max-results 5 --fail-on-cap --max-domestic-pages 30 --max-international-pages 50
```
