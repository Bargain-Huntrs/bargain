from app.db.models import ArbitrageDeal


def test_long_feed_category_is_clamped_to_database_limit():
    category = "Home>" + "Very Deep>" * 20
    deal = ArbitrageDeal(category=category)
    assert len(deal.category) <= 100
    assert deal.category.startswith("Home>")


def test_short_category_is_unchanged():
    deal = ArbitrageDeal(category="Electronics>Cameras")
    assert deal.category == "Electronics>Cameras"


def test_refresh_tokens_have_unique_session_identifiers():
    from app.routers.auth import create_refresh_token

    assert create_refresh_token("00000000-0000-0000-0000-000000000001") != create_refresh_token(
        "00000000-0000-0000-0000-000000000001"
    )


def test_auth_session_stores_token_hash_not_raw_token():
    import uuid
    from app.db.models import AuthSession, User
    from app.routers.auth import _hash_refresh_token, create_auth_session

    class DB:
        def __init__(self):
            self.added = []

        def add(self, obj):
            self.added.append(obj)

    user = User(id=uuid.uuid4(), email="sessions@test.com")
    db = DB()
    token = create_auth_session(db, user)

    assert len(db.added) == 1
    session = db.added[0]
    assert isinstance(session, AuthSession)
    assert session.refresh_token_hash == _hash_refresh_token(token)
    assert len(session.refresh_token_hash) == 64
    assert session.refresh_token_hash != token


def test_failed_invoice_does_not_immediately_remove_paid_access():
    import uuid
    from app.db.models import Subscription, User
    from app.services.stripe_service import _handle_invoice_payment_failed

    class Q:
        def __init__(self, row):
            self.row = row

        def filter(self, *args):
            return self

        def first(self):
            return self.row

    class DB:
        def __init__(self, rows):
            self.rows = rows
            self.commits = 0

        def query(self, model):
            return Q(self.rows.get(model))

        def commit(self):
            self.commits += 1

    user = User(id=uuid.uuid4(), stripe_customer_id="cus_test", subscription_tier="hunter")
    sub = Subscription(user_id=user.id, stripe_subscription_id="sub_test", status="active")
    db = DB({User: user, Subscription: sub})

    _handle_invoice_payment_failed(db, {"customer": "cus_test", "subscription": "sub_test"})

    assert user.subscription_tier == "hunter"
    assert sub.status == "past_due"
    assert db.commits == 1


def test_sms_recipients_require_verified_phone_ownership():
    import uuid
    from app.db.models import User
    from app.services.notification_service import get_sms_recipients

    class Q:
        def __init__(self, rows):
            self.rows = rows

        def all(self):
            return self.rows

    class DB:
        def __init__(self, rows):
            self.rows = rows

        def query(self, model):
            return Q(self.rows)

    base = dict(
        subscription_tier="hunter",
        sms_deal_alerts=True,
        phone_number="+15550123456",
        subscribed_niches=[],
    )
    verified = User(id=uuid.uuid4(), phone_verified=True, **base)
    unverified = User(id=uuid.uuid4(), phone_verified=False, **base)

    assert get_sms_recipients(DB([verified, unverified])) == ["+15550123456"]
