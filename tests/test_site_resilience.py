"""Site-migration resilience: NOL (tour.yanolja.com) + legacy fallbacks."""

from typing import Any, cast

import pytest

import config
from scraper_v2 import PlaywrightScraper
from scraping.interpark import (
    CANONICAL_AIR_API_BASE,
    CANONICAL_SITE_ORIGIN,
    LEGACY_AIR_API_BASE,
    get_interpark_adapter,
)
from scraping.interpark.contract.carriers import (
    DOMESTIC_AIRLINE_NAMES,
    DOMESTIC_CARRIER_CODE_TO_NAME,
)
from scraping.interpark.urls import (
    build_interpark_domestic_api_search_url,
    normalize_interpark_date,
)
from scraping.playwright_api import extract_search_key_from_url


def test_adapter_defaults_to_nol_surface_with_legacy_fallback():
    adapter = get_interpark_adapter()
    assert adapter.site_origin == CANONICAL_SITE_ORIGIN
    assert adapter.air_api_base == CANONICAL_AIR_API_BASE
    assert adapter.legacy_air_api_base == LEGACY_AIR_API_BASE
    assert CANONICAL_AIR_API_BASE in adapter.api_base_candidates
    assert LEGACY_AIR_API_BASE in adapter.api_base_candidates


def test_adapter_derives_api_base_from_page_origin():
    adapter = get_interpark_adapter()
    assert (
        adapter.api_base_for_page_url("https://tour.yanolja.com/air/search/x")
        == CANONICAL_AIR_API_BASE
    )
    assert (
        adapter.api_base_for_page_url("https://travel.interpark.com/air/search/x")
        == LEGACY_AIR_API_BASE
    )


def test_search_key_extraction_accepts_nol_and_legacy_urls():
    adapter = get_interpark_adapter()
    nol_domestic = (
        "https://tour.yanolja.com/air/air-api/nol-air-web-api"
        "/domestic/flights/search/DOMESTIC::abc123/status"
    )
    legacy_intl = (
        "https://travel.interpark.com/air/air-api/inpark-air-web-api"
        "/international/flights/search/v2/INTERNATIONAL::xyz789"
    )
    assert extract_search_key_from_url(nol_domestic, adapter=adapter) == (
        "domestic",
        "DOMESTIC::abc123",
    )
    assert extract_search_key_from_url(legacy_intl, adapter=adapter) == (
        "international",
        "INTERNATIONAL::xyz789",
    )


def test_adapter_recognises_nol_and_legacy_search_api_urls():
    adapter = get_interpark_adapter()
    assert adapter.is_search_api_url(
        "https://tour.yanolja.com/air/air-api/nol-air-web-api"
        "/domestic/flights/search/DOMESTIC::k/status"
    )
    assert adapter.is_search_api_url(
        "https://travel.interpark.com/air/air-api/inpark-air-web-api"
        "/international/flights/search/v2/INTERNATIONAL::k"
    )
    assert not adapter.is_search_api_url("https://example.test/static/app.js")


def test_adapter_page_meta_helpers_tolerate_schema_drift():
    adapter = get_interpark_adapter()
    assert adapter.page_total_count_of({"totalCount": 42}) == 42
    assert adapter.page_total_count_of({"totalElements": 43}) == 43
    assert adapter.page_size_of({"size": 50}, 20) == 50
    assert adapter.page_number_of({"page": 3}) == 3
    assert adapter.page_number_of({"currentPage": 4}) == 4


def test_adapter_status_complete_accepts_future_values():
    adapter = get_interpark_adapter()
    assert adapter.is_status_complete({"status": "COMPLETE"})
    assert adapter.is_status_complete({"status": "complete"})
    assert adapter.is_status_complete({"status": "DONE"})
    assert not adapter.is_status_complete({"status": "PENDING"})


def test_domestic_bootstrap_url_uses_airport_tokens_and_cabins():
    url = build_interpark_domestic_api_search_url("GMP", "CJU", "2026-12-24")
    assert "/flights/search/AIRPORT:GMP-AIRPORT:CJU/2026-12-24" in url
    assert "cabins=ECONOMY" in url


def test_domestic_bootstrap_used_when_key_missing():
    from scraping.domestic.api import service as domestic_service

    scraper = PlaywrightScraper()
    cast(Any, scraper).page = object()
    cast(Any, scraper)._last_search_context = {
        "origin": "GMP",
        "destination": "CJU",
        "departure_date": "20261224",
        "adults": 1,
        "cabin_class": "ECONOMY",
        "child": 0,
        "infant": 0,
    }

    seen: dict[str, list] = {"urls": []}

    class _Api:
        @staticmethod
        def resolve_search_key(*args: Any, **kwargs: Any) -> str:
            return ""

        @staticmethod
        def wait_for_search_key(*args: Any, **kwargs: Any) -> str:
            return ""

        @staticmethod
        def cache_search_key(*args: Any, **kwargs: Any) -> None:
            return None

        @staticmethod
        def page_fetch_json(scraper_obj: Any, url: str, **kwargs: Any) -> dict:
            seen["urls"].append(url)
            if url.endswith("/status"):
                return {"status": "COMPLETE"}
            return {"key": "DOMESTIC::booted"}

        @staticmethod
        def _fetch_domestic_search_page(*args: Any, **kwargs: Any) -> dict:
            return {"page": {"totalCount": 0, "pageSize": 20}, "items": []}

    original_package = domestic_service._api_package
    domestic_service._api_package = lambda: _Api  # type: ignore[assignment]
    try:
        domestic_service.extract_domestic_api_flights_data(scraper, search_key=None)
    finally:
        domestic_service._api_package = original_package

    fetched = " ".join(seen["urls"])
    assert "AIRPORT:GMP-AIRPORT:CJU" in fetched
    assert "/domestic/flights/search/DOMESTIC::booted/status" in fetched


def test_new_carriers_are_mapped_and_categorized():
    assert DOMESTIC_CARRIER_CODE_TO_NAME["RF"] == "에어로케이"
    assert DOMESTIC_CARRIER_CODE_TO_NAME["WE"] == "파라타항공"
    assert "에어로케이" in DOMESTIC_AIRLINE_NAMES
    assert "파라타항공" in DOMESTIC_AIRLINE_NAMES
    assert config.get_airline_category("에어로케이") == "LCC"
    assert config.get_airline_category("파라타항공") == "LCC"


def test_new_international_airports_are_offered():
    assert config.AIRPORTS["CTS"] == "삿포로"
    assert config.AIRPORTS["TPE"] == "타이베이"
    # Unmapped airport codes still build valid airport-token URLs.
    url = config.normalize_search_params(
        {"origin": "ICN", "dest": "CTS", "dep": "2026-12-24"}
    )
    assert url["dest"] == "CTS"


def test_date_parsers_accept_dotted_and_slashed_input():
    assert normalize_interpark_date("2026.12.24") == "20261224"
    assert normalize_interpark_date("2026/12/24") == "20261224"
    assert config.normalize_search_date("2026.12.24") == "20261224"
    assert config.normalize_search_date("2026/12/24") == "20261224"


def test_extract_airport_code_rejects_invalid_input():
    assert config._extract_airport_code("ICN 인천") == "ICN"
    assert config._extract_airport_code("AB") == ""
    assert config._extract_airport_code("12") == ""


def _evaluate_script_on_html(html: str, script: str):
    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:
        pytest.skip(f"Playwright unavailable: {exc}")

    try:
        with sync_playwright() as playwright:
            try:
                browser = playwright.chromium.launch(headless=True)
            except Exception:
                browser = None
                for channel in ("chrome", "msedge"):
                    try:
                        browser = playwright.chromium.launch(
                            headless=True, channel=channel
                        )
                        break
                    except Exception:
                        continue
                if browser is None:
                    pytest.skip("Playwright browser unavailable")
            page = browser.new_page()
            page.set_content(html)
            result = page.evaluate(script)
            browser.close()
            return result
    except Exception as exc:
        pytest.skip(f"Playwright browser unavailable: {exc}")


def test_flight_result_coerces_mistyped_numerics():
    from typing import Any, Dict

    from scraping.models import FlightResult, effective_flight_price

    # Deliberately mistyped payload (e.g. from a corrupt session file).
    row: Dict[str, Any] = {
        "airline": "X",
        "price": "not-a-number",
        "stops": "many",
        "is_round_trip": "yes",
        "benefit_price": None,
        "confidence": "high",
        "seat_availability": "3",
    }
    flight = FlightResult(**row)
    assert flight.price == 0
    assert flight.stops == 0
    assert flight.is_round_trip is True
    assert flight.benefit_price == 0
    assert flight.confidence == 0.0
    assert flight.seat_availability == 3
    assert effective_flight_price(flight) == 0
    assert f"{flight.price:,}원" == "0원"


def test_load_session_tolerates_mistyped_and_malformed_rows(tmp_path):
    import json

    from app.session_manager import SessionManager
    from scraping.models import effective_flight_price

    payload = {
        "schema_version": 999,
        "saved_at": "2026-11-24T00:00:00",
        "search_params": {"origin": "ICN", "dest": "NRT", "dep": "20261224"},
        "results": [
            {"airline": "X", "price": "not-a-number", "stops": "many"},
            "garbage-row",
            {"airline": "Y", "price": 150000, "stops": 0},
        ],
    }
    path = tmp_path / "bad_session.json"
    path.write_text(json.dumps(payload), encoding="utf-8")

    params, results, _saved = SessionManager.load_session(str(path))
    assert params["origin"] == "ICN"
    assert len(results) == 2
    assert results[0].price == 0
    assert effective_flight_price(results[0]) == 0
    assert results[1].price == 150000


def test_load_session_rejects_non_dict_root(tmp_path):
    import json

    from app.session_manager import SessionManager

    path = tmp_path / "bad_root.json"
    path.write_text(json.dumps(["not", "a", "dict"]), encoding="utf-8")
    assert SessionManager.load_session(str(path)) == ({}, [], "")


def _domestic_item(key: str, price: int) -> dict:
    return {
        "key": key,
        "schedule": {
            "departureAt": "2026-03-01T09:00:00",
            "arrivalAt": "2026-03-01T10:00:00",
            "marketingCarrier": "7C",
            "flightNumber": "7C101",
        },
        "fares": [{"totalPrice": price}],
        "seatAvailability": 3,
    }


def test_domestic_pagination_retries_single_empty_page(monkeypatch):
    from scraping.domestic.api import extract_domestic_api_flights_data

    scraper = PlaywrightScraper()
    cast(Any, scraper).page = object()
    scraper._last_search_context = {"cabin_class": "ECONOMY"}
    scraper._search_metrics = {}
    calls: list[int] = []

    def _fake_fetch(_scraper, _key, *, page_number=1, page_size=20, cabin="ECONOMY"):
        calls.append(page_number)
        if page_number == 1:
            return {
                "page": {"pageSize": 20, "totalCount": 40},
                "items": [_domestic_item("p1", 50000)],
            }
        if calls.count(2) == 1:
            return {"page": {"pageSize": 20, "totalCount": 40}, "items": []}
        return {
            "page": {"pageSize": 20, "totalCount": 40},
            "items": [_domestic_item("p2", 60000)],
        }

    monkeypatch.setattr(
        "scraping.domestic.api._fetch_domestic_search_page", _fake_fetch
    )

    items, meta = extract_domestic_api_flights_data(
        scraper, search_key="DOMESTIC::retry"
    )

    assert calls == [1, 2, 2]
    assert len(items) == 2
    assert meta["fetched_pages"] == 2
    assert meta["pages_truncated"] is False
    assert scraper._search_metrics.get("api_page_retry_count") == 1


def test_domestic_pagination_marks_truncated_on_persistent_gap(monkeypatch):
    from scraping.domestic.api import extract_domestic_api_flights_data

    scraper = PlaywrightScraper()
    cast(Any, scraper).page = object()
    scraper._last_search_context = {"cabin_class": "ECONOMY"}
    scraper._search_metrics = {}
    calls: list[int] = []

    def _fake_fetch(_scraper, _key, *, page_number=1, page_size=20, cabin="ECONOMY"):
        calls.append(page_number)
        if page_number == 1:
            return {
                "page": {"pageSize": 20, "totalCount": 40},
                "items": [_domestic_item("p1", 50000)],
            }
        return {"page": {"pageSize": 20, "totalCount": 40}, "items": []}

    monkeypatch.setattr(
        "scraping.domestic.api._fetch_domestic_search_page", _fake_fetch
    )

    items, meta = extract_domestic_api_flights_data(
        scraper, search_key="DOMESTIC::gap"
    )

    assert calls == [1, 2, 2]
    assert len(items) == 1
    assert meta["fetched_pages"] == 1
    assert meta["pages_truncated"] is True
    assert (
        scraper._search_metrics.get("api_failure_reason")
        == "domestic_api_payload_mismatch"
    )


def test_international_pagination_retries_single_empty_page(monkeypatch):
    from scraping.international.api import _fetch_international_result_pages

    scraper = PlaywrightScraper()
    cast(Any, scraper).page = object()
    scraper._search_metrics = {}
    calls: list[int] = []

    def _fake_fetch(_scraper, _url, *, method="GET", body=None):
        page_number = int((body or {}).get("pageNumber", 1))
        calls.append(page_number)
        if page_number == 2 and calls.count(2) == 1:
            return {}
        return {
            "page": {
                "currentPage": page_number,
                "pageSize": 20,
                "totalCount": 60,
            },
            "contents": [{"id": page_number}],
        }

    monkeypatch.setattr("scraping.international.api.page_fetch_json", _fake_fetch)

    payloads = _fetch_international_result_pages(scraper, "INTERNATIONAL::retry")

    assert calls == [1, 2, 2, 3]
    assert len(payloads) == 3
    assert scraper._search_metrics["api_pages_truncated"] is False
    assert scraper._search_metrics.get("api_page_retry_count") == 1


def test_international_pagination_marks_truncated_on_persistent_gap(monkeypatch):
    from scraping.international.api import _fetch_international_result_pages

    scraper = PlaywrightScraper()
    cast(Any, scraper).page = object()
    scraper._search_metrics = {}
    calls: list[int] = []

    def _fake_fetch(_scraper, _url, *, method="GET", body=None):
        page_number = int((body or {}).get("pageNumber", 1))
        calls.append(page_number)
        if page_number >= 2:
            return {}
        return {
            "page": {"currentPage": 1, "pageSize": 20, "totalCount": 60},
            "contents": [{"id": 1}],
        }

    monkeypatch.setattr("scraping.international.api.page_fetch_json", _fake_fetch)

    payloads = _fetch_international_result_pages(scraper, "INTERNATIONAL::gap")

    assert calls == [1, 2, 2]
    assert len(payloads) == 1
    assert scraper._search_metrics["api_pages_truncated"] is True


def _expired_key_payload() -> dict:
    return {
        "code": "INVALID_CACHE_SEARCH_KEY",
        "title": "만료",
        "message": "해당 항공편 조회시간이 경과되었습니다.",
    }


def _intl_result_page(page_number: int, total: int) -> dict:
    return {
        "page": {
            "currentPage": page_number,
            "pageSize": 20,
            "totalCount": total,
        },
        "contents": [{"id": page_number}],
    }


def test_international_invalid_cache_search_key_detection():
    from scraping.international.api import _is_invalid_cache_search_key

    assert _is_invalid_cache_search_key(_expired_key_payload()) is True
    assert _is_invalid_cache_search_key({"code": "SOME_OTHER_ERROR"}) is False
    assert _is_invalid_cache_search_key({}) is False
    assert _is_invalid_cache_search_key(cast(Any, [])) is False


def test_international_pagination_refreshes_expired_key_once(monkeypatch):
    from scraping.international.api import _fetch_international_result_pages

    scraper = PlaywrightScraper()
    cast(Any, scraper).page = object()
    scraper._search_metrics = {}
    calls: list[tuple[int, str]] = []

    def _fake_fetch(_scraper, url, *, method="GET", body=None):
        page_number = int((body or {}).get("pageNumber", 1))
        calls.append((page_number, url))
        if "INTERNATIONAL::expired" in url:
            return _expired_key_payload()
        return _intl_result_page(page_number, 40)

    monkeypatch.setattr("scraping.international.api.page_fetch_json", _fake_fetch)
    monkeypatch.setattr(
        "scraping.international.api._refresh_international_search_key",
        lambda _scraper, **_kwargs: "INTERNATIONAL::fresh",
    )

    payloads = _fetch_international_result_pages(scraper, "INTERNATIONAL::expired")

    assert [page for page, _ in calls] == [1, 1, 2]
    assert "INTERNATIONAL::fresh" in calls[-1][1]
    assert len(payloads) == 2
    assert scraper._search_metrics["api_pages_truncated"] is False
    assert scraper._search_metrics.get("api_key_retry_count") == 1


def test_international_pagination_records_key_expired_when_refresh_fails(
    monkeypatch,
):
    from scraping.international.api import _fetch_international_result_pages

    scraper = PlaywrightScraper()
    cast(Any, scraper).page = object()
    scraper._search_metrics = {}

    monkeypatch.setattr(
        "scraping.international.api.page_fetch_json",
        lambda _scraper, _url, **_kwargs: _expired_key_payload(),
    )
    monkeypatch.setattr(
        "scraping.international.api._refresh_international_search_key",
        lambda _scraper, **_kwargs: "",
    )

    payloads = _fetch_international_result_pages(scraper, "INTERNATIONAL::expired")

    assert payloads == []
    assert (
        scraper._search_metrics.get("api_failure_reason")
        == "international_api_key_expired"
    )
    assert scraper._search_metrics["api_pages_truncated"] is False


def test_search_cache_returns_isolated_copies():
    from scraping.models import FlightResult
    from scraping.searcher import FlightSearcher

    FlightSearcher.clear_cache()
    try:
        original = [
            FlightResult(airline="X", price=100000, departure_time="10:00",
                         arrival_time="12:00")
        ]
        key = FlightSearcher._build_cache_key(
            "ICN", "NRT", "20261224", None, 1, "ECONOMY", 1000, 0, 0
        )
        FlightSearcher._store_cached_results(key, original)
        first = FlightSearcher._get_cached_results(key)
        assert first is not None
        first[0].price = 1
        first.append(
            FlightResult(airline="Z", price=5, departure_time="00:00",
                         arrival_time="01:00")
        )
        second = FlightSearcher._get_cached_results(key)
        assert second is not None
        assert [r.price for r in second] == [100000]
    finally:
        FlightSearcher.clear_cache()


def test_concurrent_price_history_writes_stay_consistent(tmp_path):
    import threading

    from database import FlightDatabase

    db = FlightDatabase(str(tmp_path / "concurrent.db"))
    errors: list = []

    def _write(n: int):
        try:
            for i in range(100):
                db.add_price_history("ICN", "NRT", "20261224", 100000 + n * 1000 + i)
        except Exception as exc:  # noqa: BLE001 -- collected for assertion
            errors.append(exc)

    threads = [threading.Thread(target=_write, args=(n,)) for n in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=120)

    assert not errors
    history = db.get_price_history("ICN", "NRT", days=30)
    assert len(history) == 200
    FlightDatabase.close_all_connections()


def test_domestic_script_keeps_unknown_airline_as_gita():
    from scraping.interpark.scripts import ScraperScripts

    html = (
        "<html><body><main>"
        "<button><div><p>10:20 - 12:45</p>"
        "<p>신규가상항공</p><p>123,000원</p></div></button>"
        "</main></body></html>"
    )
    results = _evaluate_script_on_html(
        html,
        ScraperScripts.get_domestic_list_script(str(list(DOMESTIC_AIRLINE_NAMES))),
    )
    assert results
    assert results[0]["airline"] == "기타"
    assert results[0]["price"] == 123000
