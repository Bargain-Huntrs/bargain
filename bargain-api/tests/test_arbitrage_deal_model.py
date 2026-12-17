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
