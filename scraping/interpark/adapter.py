"""Interpark site/API adapter configuration.

2026-11 live-site migration note: the search surface moved from
``travel.interpark.com`` to ``tour.yanolja.com`` (NOL rebrand) and the API
base moved from ``.../inpark-air-web-api`` to ``.../nol-air-web-api``. The
old origin still redirects (with ``channel_from=interpark``), so this adapter
keeps the legacy values as fallbacks while defaulting to the new surface.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from scraping.interpark.contract.schemas import (
    DEFAULT_API_PAGE_SIZE,
    DOMESTIC_CABIN_FILTER_KEY,
    DOMESTIC_RESULT_ITEM_BUCKETS,
    ERROR_CODE_FIELD,
    ERROR_CODE_FIELDS,
    ERROR_MESSAGE_FIELDS,
    INTERNATIONAL_RESULT_ITEM_BUCKETS,
    PAGE_CURRENT_FIELD,
    PAGE_META_KEY,
    PAGE_NUMBER_FIELD,
    PAGE_NUMBER_FIELDS,
    PAGE_SIZE_FIELD,
    PAGE_SIZE_FIELDS,
    PAGE_TOTAL_COUNT_FIELD,
    PAGE_TOTAL_COUNT_FIELDS,
    SEARCH_KEY_FIELDS,
    STATUS_COMPLETE_VALUE,
    STATUS_FIELD,
    STATUS_PATH_SUFFIX,
    STATUS_VALUES_COMPLETE,
)
from scraping.interpark.runtime import INTERPARK_INTERNATIONAL_API_VERSION

# Canonical (post-migration) surface — verified live 2026-11-24.
CANONICAL_SITE_ORIGIN = "https://tour.yanolja.com"
CANONICAL_SEARCH_URL_BASE = "https://tour.yanolja.com/air/search"
CANONICAL_AIR_API_BASE = "https://tour.yanolja.com/air/air-api/nol-air-web-api"

# Legacy (pre-migration) surface — still redirects; kept for fallback.
LEGACY_SITE_ORIGIN = "https://travel.interpark.com"
LEGACY_SEARCH_URL_BASE = "https://travel.interpark.com/air/search"
LEGACY_AIR_API_BASE = "https://travel.interpark.com/air/air-api/inpark-air-web-api"

# Path fingerprints recognised anywhere in a URL (new + legacy).
AIR_API_PATH_FINGERPRINTS: tuple[str, ...] = (
    "nol-air-web-api",
    "inpark-air-web-api",
    "/air/air-api/",
)
SEARCH_API_PATH_FINGERPRINTS: tuple[str, ...] = (
    "/domestic/flights/search/",
    "/international/flights/search/",
    "/flights/search/",
)


def _env_or(name: str, default: str) -> str:
    value = os.environ.get(name, "").strip()
    return value or default


@dataclass(frozen=True)
class InterparkAdapterConfig:
    """Canonical Interpark/NOL Air endpoints, path fragments, and payload schema."""

    site_origin: str = CANONICAL_SITE_ORIGIN
    search_url_base: str = CANONICAL_SEARCH_URL_BASE
    air_api_base: str = CANONICAL_AIR_API_BASE
    international_api_version: str = INTERPARK_INTERNATIONAL_API_VERSION
    domestic_key_prefix: str = "DOMESTIC::"
    international_key_prefix: str = "INTERNATIONAL::"

    # Payload / status schema (single source for extractors).
    search_key_fields: tuple[str, ...] = SEARCH_KEY_FIELDS
    domestic_result_buckets: tuple[str, ...] = DOMESTIC_RESULT_ITEM_BUCKETS
    international_result_buckets: tuple[str, ...] = INTERNATIONAL_RESULT_ITEM_BUCKETS
    page_meta_key: str = PAGE_META_KEY
    page_total_count_field: str = PAGE_TOTAL_COUNT_FIELD
    page_size_field: str = PAGE_SIZE_FIELD
    page_number_field: str = PAGE_NUMBER_FIELD
    page_current_field: str = PAGE_CURRENT_FIELD
    page_total_count_fields: tuple[str, ...] = PAGE_TOTAL_COUNT_FIELDS
    page_size_fields: tuple[str, ...] = PAGE_SIZE_FIELDS
    page_number_fields: tuple[str, ...] = PAGE_NUMBER_FIELDS
    status_path_suffix: str = STATUS_PATH_SUFFIX
    status_field: str = STATUS_FIELD
    status_complete_value: str = STATUS_COMPLETE_VALUE
    status_complete_values: tuple[str, ...] = STATUS_VALUES_COMPLETE
    error_code_field: str = ERROR_CODE_FIELD
    error_code_fields: tuple[str, ...] = ERROR_CODE_FIELDS
    error_message_fields: tuple[str, ...] = ERROR_MESSAGE_FIELDS
    domestic_cabin_filter_key: str = DOMESTIC_CABIN_FILTER_KEY
    default_api_page_size: int = DEFAULT_API_PAGE_SIZE
    legacy_site_origin: str = LEGACY_SITE_ORIGIN
    legacy_air_api_base: str = LEGACY_AIR_API_BASE
    api_base_candidates: tuple[str, ...] = field(
        default=(CANONICAL_AIR_API_BASE, LEGACY_AIR_API_BASE)
    )

    @property
    def domestic_search_api_path(self) -> str:
        return "/domestic/flights/search/"

    @property
    def international_search_api_path(self) -> str:
        version = (self.international_api_version or "v2").strip("/")
        return f"/international/flights/search/{version}/"

    @property
    def international_initial_search_api_path(self) -> str:
        return "/flights/search/"

    @property
    def domestic_initial_search_api_path(self) -> str:
        return "/flights/search/"

    def api_base_for_page_url(self, page_url: str) -> str:
        """Return the API base matching the page's origin when recognisable.

        The live page may sit on the new NOL origin or the legacy Interpark
        origin (redirect window). Deriving the base from the page keeps
        same-origin ``fetch`` working after future origin moves.
        """

        text = str(page_url or "").lower()
        if "tour.yanolja.com" in text:
            return CANONICAL_AIR_API_BASE
        if "travel.interpark.com" in text:
            return LEGACY_AIR_API_BASE
        for candidate in self.api_base_candidates:
            if candidate and candidate.lower() in text:
                return candidate
        return self.air_api_base

    def is_search_api_url(self, url: str) -> bool:
        """True for any known search-API URL (new or legacy path)."""

        text = str(url or "")
        if self.domestic_key_prefix in text or self.international_key_prefix in text:
            return True
        for fragment in (
            self.domestic_search_api_path,
            self.international_search_api_path,
            self.international_initial_search_api_path,
            *AIR_API_PATH_FINGERPRINTS,
        ):
            if fragment and fragment in text:
                # Require a search-ish marker so generic gateway URLs do not match.
                if fragment in SEARCH_API_PATH_FINGERPRINTS or "flights/search" in text:
                    return True
        return any(
            fragment in text for fragment in SEARCH_API_PATH_FINGERPRINTS
        )

    def infer_trip_kind(self, url: str, key: str = "") -> str:
        if self.domestic_search_api_path in str(url or "") or str(key or "").startswith(
            self.domestic_key_prefix
        ):
            return "domestic"
        return "international"

    def is_status_complete(self, payload: dict) -> bool:
        if not isinstance(payload, dict):
            return False
        raw = str(payload.get(self.status_field) or "").strip().upper()
        if not raw:
            raw = str(payload.get("state") or "").strip().upper()
        return raw in {v.upper() for v in self.status_complete_values}

    def error_code_of(self, payload: dict) -> str:
        if not isinstance(payload, dict):
            return ""
        for key in self.error_code_fields:
            value = str(payload.get(key) or "").strip()
            if value:
                return value
        return ""

    @staticmethod
    def _first_int(payload: dict, fields: tuple[str, ...], default: int = 0) -> int:
        for key in fields:
            try:
                value = int(payload.get(key) or 0)
            except (TypeError, ValueError):
                continue
            if value:
                return value
        return default

    def page_total_count_of(self, page_meta: dict) -> int:
        if not isinstance(page_meta, dict):
            return 0
        return self._first_int(page_meta, self.page_total_count_fields)

    def page_size_of(self, page_meta: dict, default: int = 20) -> int:
        if not isinstance(page_meta, dict):
            return max(default, 1)
        return max(self._first_int(page_meta, self.page_size_fields, default), 1)

    def page_number_of(self, page_meta: dict, default: int = 1) -> int:
        if not isinstance(page_meta, dict):
            return default
        for key in self.page_number_fields:
            try:
                value = int(page_meta.get(key) or 0)
            except (TypeError, ValueError):
                continue
            if value:
                return value
        return default

    def build_domestic_result_url(self, search_key: str) -> str:
        return f"{self.air_api_base}{self.domestic_search_api_path}{search_key}"

    def build_domestic_status_url(self, search_key: str) -> str:
        suffix = (
            self.status_path_suffix
            if self.status_path_suffix.startswith("/")
            else f"/{self.status_path_suffix}"
        )
        return f"{self.build_domestic_result_url(search_key)}{suffix}"

    def build_international_result_url(self, search_key: str) -> str:
        return f"{self.air_api_base}{self.international_search_api_path}{search_key}"

    def build_international_status_url(self, search_key: str) -> str:
        suffix = (
            self.status_path_suffix
            if self.status_path_suffix.startswith("/")
            else f"/{self.status_path_suffix}"
        )
        return f"{self.build_international_result_url(search_key)}{suffix}"

    def result_url_for_key(self, search_key: str) -> str:
        """Build a result URL from a key prefix without knowing the trip kind."""

        key = str(search_key or "")
        if key.startswith(self.domestic_key_prefix):
            return self.build_domestic_result_url(key)
        return self.build_international_result_url(key)

    def status_url_for_key(self, search_key: str) -> str:
        key = str(search_key or "")
        if key.startswith(self.domestic_key_prefix):
            return self.build_domestic_status_url(key)
        return self.build_international_status_url(key)

    def domestic_result_request_body(
        self,
        *,
        page_number: int,
        page_size: int,
        cabin: str,
    ) -> dict:
        return {
            self.page_number_field: page_number,
            self.page_size_field: page_size,
            "filter": {
                self.domestic_cabin_filter_key: [cabin],
            },
        }

    def international_result_request_body(
        self,
        *,
        page_number: int,
        page_size: int,
    ) -> dict:
        return {
            self.page_number_field: page_number,
            self.page_size_field: page_size,
            "filter": {},
        }


def _default_adapter_from_env() -> InterparkAdapterConfig:
    """Build the default adapter honouring explicit environment overrides."""

    site_origin = _env_or("FLIGHTBOT_SITE_ORIGIN", CANONICAL_SITE_ORIGIN)
    search_base = _env_or("FLIGHTBOT_SEARCH_URL_BASE", CANONICAL_SEARCH_URL_BASE)
    api_base = _env_or("FLIGHTBOT_AIR_API_BASE", CANONICAL_AIR_API_BASE)
    version = _env_or(
        "FLIGHTBOT_INTERNATIONAL_API_VERSION", INTERPARK_INTERNATIONAL_API_VERSION
    )
    candidates: list[str] = []
    for candidate in (
        api_base,
        CANONICAL_AIR_API_BASE,
        LEGACY_AIR_API_BASE,
        _env_or("FLIGHTBOT_AIR_API_BASE_FALLBACK", ""),
    ):
        if candidate and candidate not in candidates:
            candidates.append(candidate)
    return InterparkAdapterConfig(
        site_origin=site_origin,
        search_url_base=search_base,
        air_api_base=api_base,
        international_api_version=version,
        api_base_candidates=tuple(candidates),
    )


DEFAULT_INTERPARK_ADAPTER = _default_adapter_from_env()


def get_interpark_adapter() -> InterparkAdapterConfig:
    return DEFAULT_INTERPARK_ADAPTER
