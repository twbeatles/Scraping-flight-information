"""Backward-compatible international extraction helpers.

Prefer `scraping.international` for new code.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, List

from scraping.international import (
    extract_international_prices as _extract_international_prices,
)
from scraping.models import FlightResult

if TYPE_CHECKING:
    from scraping.playwright_scraper import PlaywrightScraper


def extract_international_prices(scraper: "PlaywrightScraper") -> List[FlightResult]:
    return _extract_international_prices(scraper)
