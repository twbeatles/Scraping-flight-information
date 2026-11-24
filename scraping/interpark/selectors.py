"""DOM wait selectors and regex patterns for Interpark pages."""

# Ordered by live-site hit reliability (2026-08 audit).
DOMESTIC_WAIT_SELECTORS = [
    'button:has-text("원")',
    r"text=/\d{1,3}(,\d{3})+\s*원/",
]
INTERNATIONAL_WAIT_SELECTORS = [
    "li[data-index]",
    r"text=/\d{1,3}(,\d{3})+\s*원/",
    "div[data-index]",
]

# Primary scopes for DOM extraction (narrow first, then page-wide fallback).
DOMESTIC_RESULT_ROOT_SELECTORS = (
    "main",
    '[class*="result"]',
    '[class*="Result"]',
    '[class*="list"]',
    "section",
)
DOMESTIC_RESULT_ITEM_SELECTORS = ("button",)
INTERNATIONAL_RESULT_CARD_SELECTORS = (
    "li[data-index]",
    "div[data-index]",
    # NOL-era markup keeps data-index but nested in swiper/section cards;
    # these generic fallbacks survive a future attribute rename.
    '[class*="swiper-slide"]',
    "section li",
    "section div",
    "article",
)

REGEX_TIME = r"(\d{2}:\d{2})\s*-\s*(\d{2}:\d{2})"
REGEX_PRICE = r"(?:^|[^\d,])(\d{1,3}(?:,\d{3}){1,2})\s*원"
REGEX_STOPS = r"(\d)회\s*경유"

# Generic "results are on screen" predicate used when concrete selectors lag
# behind a markup rename (e.g. slow international render on the NOL surface).
GENERIC_RESULTS_READY_JS = """
() => {
    const bodyText = document.body ? (document.body.innerText || '') : '';
    const priceHits = (bodyText.match(/\\d{1,3}(,\\d{3})+\\s*원/g) || []).length;
    const timeHits = (bodyText.match(/\\d{2}:\\d{2}/g) || []).length;
    const cards = document.querySelectorAll(
        'li[data-index], div[data-index], [class*="swiper-slide"], section li, article'
    ).length;
    return priceHits >= 3 && timeHits >= 2 && cards >= 1;
}
"""

GENERIC_PRICE_COUNT_JS = """
() => {
    const bodyText = document.body ? (document.body.innerText || '') : '';
    return (bodyText.match(/\\d{1,3}(,\\d{3})+\\s*원/g) || []).length;
}
"""
