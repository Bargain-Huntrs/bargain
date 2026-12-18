"""Seller showcase demo fallback semantics."""

import uuid
from datetime import datetime

from app.db.models import SellerSubmission
from app.routers import seller


def _submission(title, is_demo):
    return SellerSubmission(
        id=uuid.uuid4(),
        seller_id=uuid.uuid4(),
        submission_type="coupon_code",
        title=title,
        url="https://example.com/item",
        retailer="Example Retailer",
        category="general",
        coupon_code="CODE",
        discount_type="percentage",
        discount_value=10,
        status="approved",
        is_demo=is_demo,
        created_at=datetime.utcnow(),
    )


def test_real_submissions_replace_demo_showcase_rows(client, db_mock, monkeypatch):
    monkeypatch.setattr(seller, "_showcase_ensured", True)
    db_mock.all_return_for(SellerSubmission, [
        _submission("Demo sample", True),
        _submission("Real seller coupon", False),
    ])

    resp = client.get("/api/v1/seller/showcase")

    assert resp.status_code == 200, resp.text
    assert [(item["title"], item["is_demo"]) for item in resp.json()["items"]] == [
        ("Real seller coupon", False)
    ]


def test_demo_rows_remain_only_when_no_real_submissions_exist(client, db_mock, monkeypatch):
    monkeypatch.setattr(seller, "_showcase_ensured", True)
    db_mock.all_return_for(SellerSubmission, [_submission("Demo sample", True)])

    resp = client.get("/api/v1/seller/showcase")

    assert resp.status_code == 200, resp.text
    assert [(item["title"], item["is_demo"]) for item in resp.json()["items"]] == [
        ("Demo sample", True)
    ]
