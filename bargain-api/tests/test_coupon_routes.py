"""Coupon route-order regressions."""

import uuid

from app.db.models import User
from app.routers.auth import create_access_token


def _user(is_admin=False):
    user = User(email=f"{uuid.uuid4()}@test.com", hashed_password="x", is_active=True)
    user.id = uuid.uuid4()
    user.role = "admin" if is_admin else "customer"
    return user


def test_pending_coupons_static_route_is_not_swallowed_by_coupon_id_route(client, db_mock):
    user = _user(is_admin=False)
    db_mock.first_return = user
    token = create_access_token(str(user.id))

    resp = client.get("/api/v1/coupons/pending", headers={"Authorization": f"Bearer {token}"})

    assert resp.status_code == 403, resp.text
    assert "Admin access required" in resp.json()["detail"]
