"""International API extraction path."""

import logging
from typing import TYPE_CHECKING, Any, Callable, Dict, List

import scraping.interpark as scraper_config
from scraping.international.helpers import _result_unique_key
from scraping.international.normalizer import _normalize_international_api_item
from scraping.interpark.adapter import get_interpark_adapter
from scraping.models import FlightResult
from scraping.playwright_api import (
    cache_search_key,
    drop_cached_search_key,
    extract_search_key_from_payload,
    get_api_meta,
    page_fetch_json,
    recent_api_resource_urls,
    resolve_search_key,
    wait_for_search_key,
)
from scraping.search_cancel import raise_if_search_cancelled

if TYPE_CHECKING:
    from scraping.playwright_scraper import PlaywrightScraper


logger = logging.getLogger("ScraperV2")

INVALID_CACHE_SEARCH_KEY = "INVALID_CACHE_SEARCH_KEY"


def _is_invalid_cache_search_key(payload: Dict[str, Any]) -> bool:
    """True when the API signals an expired search key (NOL error payload)."""
    if not isinstance(payload, dict):
        return False
    adapter = get_interpark_adapter()
    code = str(payload.get(adapter.error_code_field) or "").strip().upper()
    if code == INVALID_CACHE_SEARCH_KEY:
        return True
    message = " ".join(
        str(payload.get(field) or "") for field in adapter.error_message_fields
    )
    return "조회시간이 경과" in message or "INVALID_CACHE_SEARCH_KEY" in message.upper()


def _refresh_international_search_key(
    scraper: "PlaywrightScraper", *, expired_key: str
) -> str:
    """Try to obtain a fresher international search key after expiry.

    Mirrors the domestic refresh strategy:
    1. Wait briefly for a *new* key (excluding the expired one).
    2. If none arrives, soft-reload the current search URL so the page issues
       a new search-key request, then wait again.
    """
    exclude = {str(expired_key).strip()} if expired_key else set()
    wait_seconds = float(
        getattr(scraper_config, "SEARCH_KEY_RETURN_WAIT_TIMEOUT_SECONDS", 10.0)
    )

    fresh = wait_for_search_key(
        scraper,
        trip_kind="international",
        timeout_seconds=min(wait_seconds, 4.0),
        exclude_keys=exclude,
    )
    if fresh and fresh not in exclude:
        return fresh

    page = getattr(scraper, "page", None)
    if page is not None and hasattr(page, "reload"):
        try:
            # Drop the expired key from in-memory cache so we do not reuse it.
            if expired_key:
                drop_cached_search_key(
                    scraper, trip_kind="international", key=expired_key
                )
            page.reload(
                wait_until="domcontentloaded",
                timeout=scraper_config.PAGE_LOAD_TIMEOUT_MS,
            )
            metrics = getattr(scraper, "_search_metrics", None)
            if isinstance(metrics, dict):
                metrics["api_key_reload_attempted"] = True
        except Exception as exc:
            logger.info("국제선 key 갱신을 위한 soft reload 실패: %s", exc)

    fresh = wait_for_search_key(
        scraper,
        trip_kind="international",
        timeout_seconds=wait_seconds,
        exclude_keys=exclude,
    )
    if fresh and fresh not in exclude:
        return fresh
    latest = resolve_search_key(
        scraper, trip_kind="international", exclude_keys=exclude
    )
    return latest if latest and latest not in exclude else ""


def _extract_international_prices_via_api(
    scraper: "PlaywrightScraper",
    log: Callable[[str], None] | None = None,
) -> List[FlightResult]:
    try:
        context = getattr(scraper, "_last_search_context", {}) or {}
        if not context or context.get("is_domestic"):
            return []

        adapter = get_interpark_adapter()
        search_key = resolve_search_key(scraper, trip_kind="international")
        initial: Dict[str, Any] = {}
        if not search_key:
            search_url = scraper_config.build_interpark_international_api_search_url(
                context.get("origin", ""),
                context.get("destination", ""),
                context.get("departure_date", ""),
                context.get("return_date"),
                cabin=context.get("cabin_class", "ECONOMY"),
                adults=context.get("adults", 1),
                child=context.get("child", 0),
                infant=context.get("infant", 0),
            )
            initial = page_fetch_json(scraper, search_url)
            search_key = extract_search_key_from_payload(initial)
            if search_key:
                cache_search_key(scraper, trip_kind="international", key=search_key)
        if not search_key:
            logger.info("국제선 API search key를 찾지 못했습니다: %s", initial)
            _record_international_api_failure(
                scraper, "international_api_key_missing", initial
            )
            return []

        status_url = adapter.build_international_status_url(search_key)
        max_polls = max(
            int(getattr(scraper_config, "INTERNATIONAL_STATUS_MAX_POLLS", 60)),
            1,
        )
        poll_initial_ms = max(
            int(getattr(scraper_config, "INTERNATIONAL_STATUS_POLL_INITIAL_MS", 1000)),
            250,
        )
        poll_max_ms = max(
            int(getattr(scraper_config, "INTERNATIONAL_STATUS_POLL_MAX_MS", 2000)),
            poll_initial_ms,
        )
        status_payload: Dict[str, Any] = {}

        for attempt in range(max_polls):
            raise_if_search_cancelled(scraper)
            if log is not None and attempt > 0 and attempt % 10 == 0:
                log(f"🌍 국제선 결과 집계 대기 중... ({attempt}/{max_polls})")
            status_payload = page_fetch_json(scraper, status_url)
            status_meta = get_api_meta(status_payload)
            if status_meta and not bool(status_meta.get("ok", True)):
                logger.info("국제선 API status HTTP 실패: %s", status_meta)
                _record_international_api_failure(
                    scraper, "international_api_http_failed", status_payload
                )
                return []
            if adapter.is_status_complete(status_payload):
                if isinstance(getattr(scraper, "_search_metrics", None), dict):
                    scraper._search_metrics["api_status_poll_attempts"] = attempt + 1
                break
            if adapter.error_code_of(status_payload):
                logger.info("국제선 API status 실패: %s", status_payload)
                _record_international_api_failure(
                    scraper, "international_api_status_failed", status_payload
                )
                return []
            if scraper.page:
                wait_ms = min(poll_initial_ms * (attempt // 5 + 1), poll_max_ms)
                scraper.page.wait_for_timeout(wait_ms)
            if attempt == max_polls - 1:
                logger.info("국제선 API status polling timeout: %s", search_key)
                if isinstance(getattr(scraper, "_search_metrics", None), dict):
                    scraper._search_metrics["api_status_poll_attempts"] = attempt + 1
                _record_international_api_failure(
                    scraper, "international_api_status_timeout", status_payload
                )
                return []

        payloads = _fetch_international_result_pages(scraper, search_key)
        if not payloads:
            if not _has_specific_api_failure(scraper):
                _record_international_api_failure(
                    scraper, "international_api_result_fetch_failed", {}
                )
            return []

        items: List[Dict[str, Any]] = []
        fetched_pages = 0
        api_total_count = 0
        for payload in payloads:
            page_meta = payload.get(adapter.page_meta_key)
            if isinstance(page_meta, dict):
                fetched_pages = max(
                    fetched_pages,
                    adapter.page_number_of(page_meta),
                )
                api_total_count = max(
                    api_total_count,
                    adapter.page_total_count_of(page_meta),
                )
            for bucket in adapter.international_result_buckets:
                value = payload.get(bucket)
                if isinstance(value, list):
                    items.extend(item for item in value if isinstance(item, dict))

        if not items:
            logger.info(
                "국제선 API 결과 payload shape mismatch: %s",
                list(payloads[0].keys())[:10],
            )
            if not _has_specific_api_failure(scraper):
                _record_international_api_failure(
                    scraper, "international_api_payload_mismatch", payloads[0]
                )
            return []

        normalized: Dict[str, FlightResult] = {}
        for item in items:
            result = _normalize_international_api_item(item)
            if result is None:
                continue
            normalized[_result_unique_key(result)] = result
        scraper._search_metrics.update(
            {
                "api_total_count": api_total_count,
                "fetched_pages": fetched_pages,
                "api_fetched_pages": fetched_pages,
                "api_item_count": len(normalized),
            }
        )
        return sorted(
            normalized.values(),
            key=lambda item: item.price if item.price > 0 else float("inf"),
        )
    except Exception as exc:
        logger.info("국제선 API 추출 예외: %s", exc)
        _record_international_api_failure(
            scraper, "international_api_exception", {"error": str(exc)}
        )
        return []


def _fetch_international_result_pages(
    scraper: "PlaywrightScraper",
    search_key: str,
) -> List[Dict[str, Any]]:
    adapter = get_interpark_adapter()
    current_key = str(search_key or "")
    result_url = adapter.build_international_result_url(current_key)
    default_page_size = max(int(adapter.default_api_page_size), 1)
    first_payload = page_fetch_json(
        scraper,
        result_url,
        method="POST",
        body=adapter.international_result_request_body(
            page_number=1,
            page_size=default_page_size,
        ),
    )
    if not isinstance(first_payload, dict):
        return []

    truncated = False
    key_retry_used = False

    def _refresh_key_once(expired_payload: Dict[str, Any]) -> bool:
        """Refresh an expired search key once per result walk.

        Returns True when a fresh key was installed (callers must refetch
        with the rebuilt ``result_url``); records ``international_api_key_expired``
        and returns False when the refresh fails.
        """
        nonlocal key_retry_used, current_key, result_url
        if key_retry_used:
            return False
        key_retry_used = True
        metrics = getattr(scraper, "_search_metrics", None)
        if isinstance(metrics, dict):
            metrics["api_key_retry_count"] = (
                int(metrics.get("api_key_retry_count", 0) or 0) + 1
            )
        refreshed = _refresh_international_search_key(scraper, expired_key=current_key)
        if not refreshed:
            _record_international_api_failure(
                scraper, "international_api_key_expired", expired_payload
            )
            return False
        logger.info("국제선 search key 만료 감지 — 새 키로 1회 재시도")
        current_key = refreshed
        result_url = adapter.build_international_result_url(current_key)
        return True

    if _is_invalid_cache_search_key(first_payload):
        if not _refresh_key_once(first_payload):
            _record_international_pagination_metrics(
                scraper, fetched_pages=0, total_pages=0, page_cap=0, truncated=False
            )
            return []
        first_payload = page_fetch_json(
            scraper,
            result_url,
            method="POST",
            body=adapter.international_result_request_body(
                page_number=1,
                page_size=default_page_size,
            ),
        )
        if not isinstance(first_payload, dict):
            return []

    payloads = [first_payload]
    page_meta = first_payload.get(adapter.page_meta_key)
    if not isinstance(page_meta, dict):
        _record_international_pagination_metrics(
            scraper, fetched_pages=1, total_pages=1, page_cap=1
        )
        return payloads

    total_count = adapter.page_total_count_of(page_meta)
    page_size = adapter.page_size_of(page_meta, default_page_size)
    total_pages = max((total_count + page_size - 1) // page_size, 1)
    page_cap = max(int(getattr(scraper_config, "INTERNATIONAL_API_MAX_PAGES", 50)), 1)
    limited_total_pages = min(total_pages, page_cap)

    retried_pages: set[int] = set()

    def _fetch_result_page(page_number: int) -> Dict[str, Any]:
        payload = page_fetch_json(
            scraper,
            result_url,
            method="POST",
            body=adapter.international_result_request_body(
                page_number=page_number,
                page_size=page_size,
            ),
        )
        return payload if isinstance(payload, dict) and payload else {}

    for page_number in range(2, limited_total_pages + 1):
        raise_if_search_cancelled(scraper)
        payload = _fetch_result_page(page_number)
        if _is_invalid_cache_search_key(payload):
            if _refresh_key_once(payload):
                payload = _fetch_result_page(page_number)
            else:
                truncated = True
                break
        if not payload and page_number not in retried_pages:
            # 일시적 빈 페이지 가능성에 같은 페이지만 1회 다시 받아본다.
            retried_pages.add(page_number)
            _note_international_page_retry(scraper)
            payload = _fetch_result_page(page_number)
        if not payload:
            truncated = True
            break
        payloads.append(payload)

    _record_international_pagination_metrics(
        scraper,
        fetched_pages=len(payloads),
        total_pages=total_pages,
        page_cap=page_cap,
        truncated=truncated,
    )
    return payloads


def _note_international_page_retry(scraper: "PlaywrightScraper") -> None:
    metrics = getattr(scraper, "_search_metrics", None)
    if isinstance(metrics, dict):
        metrics["api_page_retry_count"] = (
            int(metrics.get("api_page_retry_count", 0) or 0) + 1
        )


def _record_international_pagination_metrics(
    scraper: "PlaywrightScraper",
    *,
    fetched_pages: int,
    total_pages: int,
    page_cap: int,
    truncated: bool = False,
) -> None:
    metrics = getattr(scraper, "_search_metrics", None)
    if not isinstance(metrics, dict):
        return
    metrics.update(
        {
            "api_page_cap": page_cap,
            "api_pages_truncated": bool(truncated) or total_pages > page_cap,
            "api_total_pages_estimated": total_pages,
            "api_fetched_pages": fetched_pages,
        }
    )


def _has_specific_api_failure(scraper: "PlaywrightScraper") -> bool:
    """True when a specific API failure reason was already recorded.

    Generic fallbacks (fetch-failed / payload-mismatch) must not overwrite a
    more specific reason such as ``international_api_key_expired``.
    """
    metrics = getattr(scraper, "_search_metrics", None)
    return bool(isinstance(metrics, dict) and metrics.get("api_failure_reason"))


def _record_international_api_failure(
    scraper: "PlaywrightScraper",
    reason: str,
    payload: Dict[str, Any],
) -> None:
    if not getattr(scraper, "_manual_reason", ""):
        scraper._manual_reason = reason
    metrics = getattr(scraper, "_search_metrics", None)
    if not isinstance(metrics, dict):
        return
    adapter = get_interpark_adapter()
    meta = get_api_meta(payload) if isinstance(payload, dict) else {}
    metrics["api_failure_reason"] = reason
    metrics["api_failure_payload_keys"] = (
        list(payload.keys())[:20] if isinstance(payload, dict) else []
    )
    if isinstance(payload, dict):
        code = payload.get(adapter.error_code_field)
        if code:
            metrics["api_failure_code"] = str(code)
        for message_field in adapter.error_message_fields:
            message = payload.get(message_field)
            if message:
                metrics["api_failure_message"] = str(message)
                break
    if meta:
        metrics["api_failure_meta"] = {
            "status": int(meta.get("status") or 0),
            "ok": bool(meta.get("ok")),
            "payload_keys": [str(item) for item in meta.get("payload_keys", [])[:20]],
        }
    resources = recent_api_resource_urls(scraper, trip_kind="international")
    if resources:
        metrics["api_recent_resources"] = resources
