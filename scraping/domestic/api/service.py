"""Domestic API pagination orchestration (SRP: page-loop only)."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, Dict, List, Tuple

import scraping.interpark as scraper_config
from scraping.domestic.api.failures import _record_domestic_api_failure
from scraping.domestic.api.key_refresh import (
    _is_invalid_cache_search_key,
    _refresh_domestic_search_key,
)
from scraping.domestic.api.normalize import (
    _collect_result_items,
    _normalize_domestic_api_item,
)
from scraping.interpark.adapter import get_interpark_adapter
from scraping.playwright_api import get_api_meta
from scraping.search_cancel import raise_if_search_cancelled

if TYPE_CHECKING:
    from scraping.playwright_scraper import PlaywrightScraper


logger = logging.getLogger("ScraperV2")


def _api_package():
    """Return the `scraping.domestic.api` facade for monkeypatch-compatible lookups.

    Tests patch collaborators (key resolution, page fetch) on the facade
    namespace; resolving them here at call time keeps those seams working
    after the module -> package split.
    """

    from scraping.domestic import api as api_package

    return api_package


def extract_domestic_api_flights_data(
    scraper: "PlaywrightScraper",
    *,
    search_key: str | None = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    if not scraper.page:
        return [], {"total_count": 0, "fetched_pages": 0}

    adapter = get_interpark_adapter()
    api = _api_package()
    key = str(search_key or "").strip() or api.resolve_search_key(
        scraper, trip_kind="domestic"
    )
    waited_for_key = False
    if not key:
        waited_for_key = True
        key = api.wait_for_search_key(scraper, trip_kind="domestic")
    if not key:
        # NOL-era domestic pages issue an initial search GET (like
        # international) before the result POST. Bootstrap a key the same way
        # when the network listener has not captured one yet.
        key = _bootstrap_domestic_search_key(scraper, api)
    if not key:
        reason = (
            "domestic_api_key_timeout" if waited_for_key else "domestic_api_key_missing"
        )
        # Stubs without wait capability still surface the historical missing reason.
        page = getattr(scraper, "page", None)
        if waited_for_key and not (
            page is not None and hasattr(page, "wait_for_timeout")
        ):
            reason = "domestic_api_key_missing"
        logger.info("국내선 API search key를 찾지 못했습니다 (%s).", reason)
        _record_domestic_api_failure(scraper, reason, {})
        return [], {"total_count": 0, "fetched_pages": 0}

    context = getattr(scraper, "_last_search_context", {}) or {}
    cabin = str(context.get("cabin_class", "ECONOMY") or "ECONOMY").upper()
    page_cap = max(int(getattr(scraper_config, "DOMESTIC_API_MAX_PAGES", 30)), 1)
    page_size = max(int(adapter.default_api_page_size), 1)
    page_number = 1
    total_pages = 1
    total_pages_estimated = 1
    pages_truncated = False
    total_count = 0
    seen: Dict[str, Dict[str, Any]] = {}
    key_retry_used = False
    retried_pages: set[int] = set()

    # 키는 비동기 검색이 끝나야 쓸 수 있다. 먼저 요청하면 서버가 만료 코드
    # (INVALID_CACHE_SEARCH_KEY)를 돌려줘 DOM 폴백으로 빠진다.
    _wait_for_domestic_status(scraper, key)

    def _fetch_page(number: int, size: int) -> Dict[str, Any]:
        payload = api._fetch_domestic_search_page(
            scraper,
            key,
            page_number=number,
            page_size=size,
            cabin=cabin,
        )
        return payload if isinstance(payload, dict) else {}

    def _fetch_page_with_single_retry(number: int, size: int) -> Dict[str, Any]:
        payload = _fetch_page(number, size)
        if payload or number in retried_pages:
            return payload
        retried_pages.add(number)
        _note_page_retry(scraper)
        return _fetch_page(number, size)

    while page_number <= total_pages:
        raise_if_search_cancelled(scraper)
        payload = _fetch_page_with_single_retry(page_number, page_size)
        if not payload:
            _record_domestic_api_failure(
                scraper, "domestic_api_result_fetch_failed", {}
            )
            pages_truncated = pages_truncated or bool(seen)
            break

        if _is_invalid_cache_search_key(payload):
            if not key_retry_used:
                logger.info(
                    "국내선 search key 만료 감지 — 새 키로 1회 재시도 "
                    f"(page {page_number})"
                )
                key_retry_used = True
                refreshed = _refresh_domestic_search_key(scraper, expired_key=key)
                metrics = getattr(scraper, "_search_metrics", None)
                if isinstance(metrics, dict):
                    metrics["api_key_retry_count"] = (
                        int(metrics.get("api_key_retry_count", 0) or 0) + 1
                    )
                if refreshed:
                    key = refreshed
                    _wait_for_domestic_status(scraper, key)
                    continue
                _record_domestic_api_failure(
                    scraper, "domestic_api_key_expired", payload
                )
                break
            _record_domestic_api_failure(scraper, "domestic_api_key_expired", payload)
            break

        page_meta = payload.get(adapter.page_meta_key)
        if not isinstance(page_meta, dict):
            _record_domestic_api_failure(
                scraper, "domestic_api_payload_mismatch", payload
            )
            pages_truncated = pages_truncated or bool(seen)
            break

        page_size = adapter.page_size_of(page_meta, page_size)
        total_count = max(total_count, adapter.page_total_count_of(page_meta))
        total_pages_estimated = max(
            (total_count + page_size - 1) // page_size, page_number
        )
        pages_truncated = pages_truncated or total_pages_estimated > page_cap
        total_pages = min(total_pages_estimated, page_cap)

        items = _collect_result_items(payload, adapter.domestic_result_buckets)
        if not items and page_number not in retried_pages:
            # 일시적 빈 페이지 가능성에 같은 페이지만 1회 다시 받아본다.
            retried_pages.add(page_number)
            _note_page_retry(scraper)
            payload = _fetch_page(page_number, page_size)
            if payload and not _is_invalid_cache_search_key(payload):
                page_meta_retry = payload.get(adapter.page_meta_key)
                if isinstance(page_meta_retry, dict):
                    page_size = adapter.page_size_of(page_meta_retry, page_size)
                    total_count = max(
                        total_count, adapter.page_total_count_of(page_meta_retry)
                    )
                items = _collect_result_items(payload, adapter.domestic_result_buckets)
        if not items:
            _record_domestic_api_failure(
                scraper, "domestic_api_payload_mismatch", payload
            )
            pages_truncated = pages_truncated or bool(seen)
            break

        for item in items:
            normalized = _normalize_domestic_api_item(item)
            if not normalized:
                continue
            seen[normalized["key"]] = normalized

        page_number += 1

    return (
        sorted(seen.values(), key=lambda item: item.get("price", float("inf"))),
        {
            "total_count": total_count,
            "fetched_pages": max(page_number - 1, 0),
            "page_cap": page_cap,
            "pages_truncated": pages_truncated,
            "total_pages_estimated": total_pages_estimated,
        },
    )


def _note_page_retry(scraper: "PlaywrightScraper") -> None:
    metrics = getattr(scraper, "_search_metrics", None)
    if isinstance(metrics, dict):
        metrics["api_page_retry_count"] = (
            int(metrics.get("api_page_retry_count", 0) or 0) + 1
        )


def _bootstrap_domestic_search_key(scraper: "PlaywrightScraper", api) -> str:
    """Fetch an initial domestic search key via the NOL-era bootstrap GET.

    Returns "" when no search context is available or the bootstrap fails.
    """

    context = getattr(scraper, "_last_search_context", {}) or {}
    origin = str(context.get("origin", "") or "").strip()
    destination = str(context.get("destination", "") or "").strip()
    departure = str(
        context.get("departure_date", "") or context.get("dep_date", "") or ""
    ).strip()
    if not origin or not destination or not departure:
        return ""

    from scraping.interpark.urls import build_interpark_domestic_api_search_url

    search_url = build_interpark_domestic_api_search_url(
        origin,
        destination,
        departure,
        str(context.get("return_date", "") or "") or None,
        cabin=str(context.get("cabin_class", "ECONOMY") or "ECONOMY"),
        adults=int(context.get("adults", 1) or 1),
        child=int(context.get("child", 0) or 0),
        infant=int(context.get("infant", 0) or 0),
    )
    try:
        initial = api.page_fetch_json(scraper, search_url)
    except Exception as exc:
        logger.info("국내선 초기 검색 bootstrap 실패: %s", exc)
        return ""
    if not isinstance(initial, dict):
        return ""

    from scraping.playwright_api.keys import extract_search_key_from_payload

    fresh = extract_search_key_from_payload(initial)
    if fresh:
        api.cache_search_key(scraper, trip_kind="domestic", key=fresh)
        return fresh
    return api.resolve_search_key(scraper, trip_kind="domestic")


def _wait_for_domestic_status(scraper: "PlaywrightScraper", search_key: str) -> None:
    """Best-effort wait for the domestic async status to settle (NOL-era).

    Gives up as soon as the status endpoint stops being informative so the
    result request can report the real failure.
    """

    adapter = get_interpark_adapter()
    status_url = adapter.build_domestic_status_url(search_key)
    max_polls = max(
        int(getattr(scraper_config, "DOMESTIC_STATUS_MAX_POLLS", 30)), 1
    )
    poll_initial_ms = max(
        int(getattr(scraper_config, "DOMESTIC_STATUS_POLL_INITIAL_MS", 1000)), 250
    )
    poll_max_ms = max(
        int(getattr(scraper_config, "DOMESTIC_STATUS_POLL_MAX_MS", 2000)),
        poll_initial_ms,
    )
    page = getattr(scraper, "page", None)
    fetch = getattr(_api_package(), "page_fetch_json", None)
    if fetch is None:
        return
    for attempt in range(max_polls):
        raise_if_search_cancelled(scraper)
        try:
            payload = fetch(scraper, status_url)
        except Exception:
            return
        if not isinstance(payload, dict):
            return
        meta = get_api_meta(payload)
        if meta and not bool(meta.get("ok", True)):
            return
        if adapter.is_status_complete(payload) or payload.get(
            adapter.error_code_field
        ):
            return
        if not (payload.get(adapter.status_field) or payload.get("state")):
            return
        if page is not None and hasattr(page, "wait_for_timeout"):
            try:
                page.wait_for_timeout(
                    min(poll_initial_ms * (attempt // 5 + 1), poll_max_ms)
                )
            except Exception:
                return
