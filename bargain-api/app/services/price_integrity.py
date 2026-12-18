"""Price plausibility guards for scraped deal inventory.

Deal sources occasionally expose accessory prices, protection-plan prices,
or "from" prices on the wrong product. Those rows look like once-in-a-decade
glitches (for example a $2,000 television for $1) and are especially damaging
because users only discover the mismatch after clicking through.
"""

from typing import Any


def _as_float(value: Any) -> float:
    if value in (None, ""):
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def is_implausible_price_outlier(buy_price: Any, reference_price: Any) -> bool:
    """Return True for extreme prices that need independent verification.

    The thresholds intentionally target only nearly-impossible combinations,
    not ordinary deep-clearance or legitimate glitch deals:
    - a nominally $50+ item for $1 or less
    - a nominally $100+ item for $5 or less
    - a nominally $500+ item for $10 or less
    """
    buy = _as_float(buy_price)
    reference = _as_float(reference_price)
    if buy <= 0 or reference <= 0:
        return False
    return (
        (buy <= 1 and reference >= 50)
        or (buy <= 5 and reference >= 100)
        or (buy <= 10 and reference >= 500)
    )


def reference_price_for_deal(deal: Any) -> Any:
    """Best available ordinary-price reference for a deal-like object."""
    return (
        getattr(deal, "historical_avg", None)
        or getattr(deal, "original_price", None)
        or getattr(deal, "sell_price", None)
    )



def has_comp_backed_resale_math(deal: Any) -> bool:
    """True only when profit/ROI fields came from sold-comp resale math.

    Most deal rows are retail discounts: sell_price is the merchant reference
    price and the internal spread is consumer savings, not resale profit. Only
    eBay comp rows with fee/cost/profit/ROI fields support resale math.
    """
    return (
        getattr(deal, "sell_platform", None) == "ebay"
        and getattr(deal, "platform_fee", None) is not None
        and getattr(deal, "total_costs", None) is not None
        and getattr(deal, "net_profit", None) is not None
        and getattr(deal, "roi", None) is not None
    )
