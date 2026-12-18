"""Coupon response normalization."""

import uuid
from datetime import datetime

from app.db.models import CouponCode
from app.routers.coupons import _coupon_to_response


def test_coupon_response_decodes_rss_html_entities():
    coupon = CouponCode(
        id=uuid.uuid4(),
        code="SAVE20",
        retailer="amazon",
        title="Women&#8217;s Bodysuits &amp; Layers",
        description="Use code SAVE20 — final cost $4.99! [&#8230;]",
        discount_type="percentage",
        discount_value=20,
        category="Hip2Save",
        product_url="https://example.test/deal/?a=1&amp;b=2",
        source="rss",
        source_url="https://example.test/deal/?a=1&amp;b=2",
        status="active",
        scraped_at=datetime.utcnow(),
    )

    data = _coupon_to_response(coupon)

    assert data.title == "Women’s Bodysuits & Layers"
    assert "&#8230;" not in data.description
    assert data.product_url == "https://example.test/deal/?a=1&b=2"
    assert data.source_url == "https://example.test/deal/?a=1&b=2"
