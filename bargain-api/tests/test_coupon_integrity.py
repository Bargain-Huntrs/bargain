"""Coupon-ingestion integrity: only explicit redeemable codes are coupons."""
import asyncio

from app.services import public_coupon_scraper


class _FakeResponse:
    status_code = 200

    def __init__(self, content: bytes):
        self.content = content


class _FakeClient:
    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def get(self, url, headers=None):
        xml = b"""<?xml version='1.0'?>
        <rss><channel>
          <item>
            <title>Amazon has Widget Pro for $20 with code SAVE20</title>
            <link>https://www.amazon.com/dp/B0TESTCODE</link>
            <description>Use code SAVE20 for 20% off.</description>
          </item>
          <item>
            <title>Amazon mentions a coupon but hides the code</title>
            <link>https://www.amazon.com/dp/B0NOCODE00</link>
            <description>Clip the coupon on the product page for savings.</description>
          </item>
        </channel></rss>"""
        return _FakeResponse(xml)


def test_public_feed_skips_items_without_explicit_coupon_code(monkeypatch):
    monkeypatch.setattr(public_coupon_scraper.httpx, "AsyncClient", _FakeClient)

    coupons = asyncio.run(
        public_coupon_scraper._scrape_feed({"name": "test", "url": "https://feed.test/rss"})
    )

    assert [coupon.code for coupon in coupons] == ["SAVE20"]
    assert "SEE_SITE" not in [coupon.code for coupon in coupons]
