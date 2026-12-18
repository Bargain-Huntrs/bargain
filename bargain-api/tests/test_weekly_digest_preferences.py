"""Weekly digest audience + unsubscribe preference consistency."""
import uuid
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace

from app.db.models import NewsletterSubscriber, User
from app.services import newsletter_service


def _deal():
    return SimpleNamespace(
        id=uuid.uuid4(),
        asin="B0WEEKLY01",
        title="Weekly Digest Test Deal",
        image_url=None,
        buy_url="https://www.amazon.com/dp/B0WEEKLY01",
        buy_price=Decimal("20.00"),
        sell_price=Decimal("40.00"),
        historical_avg=Decimal("40.00"),
        net_profit=Decimal("10.00"),
        score=Decimal("90"),
        detected_at=datetime.utcnow(),
        deal_tier="arbitrage",
        retailer="amazon",
        buy_platform="amazon",
    )


def _user(email="weekly@test.com", **overrides):
    user = User(
        id=uuid.uuid4(),
        email=email,
        first_name="Weekly",
        last_name="Tester",
        is_active=True,
        email_verified=True,
        weekly_digest=True,
    )
    for key, value in overrides.items():
        setattr(user, key, value)
    return user


def _subscriber(email="newsletter@test.com", **overrides):
    sub = NewsletterSubscriber(
        id=uuid.uuid4(),
        email=email,
        name="Newsletter Reader",
        is_active=True,
    )
    for key, value in overrides.items():
        setattr(sub, key, value)
    return sub


def _configure_digest_db(db_mock, users=(), subscribers=()):
    db_mock.all_return_for(User, list(users))
    db_mock.all_return_for(NewsletterSubscriber, list(subscribers))
    db_mock.all_return_for(newsletter_service.ArbitrageDeal, [_deal()])


def test_weekly_digest_includes_verified_opted_in_account_user(db_mock, monkeypatch):
    user = _user()
    _configure_digest_db(db_mock, users=[user])
    monkeypatch.setattr(newsletter_service, "SessionLocal", lambda: db_mock)
    sent_to = []
    monkeypatch.setattr(
        newsletter_service,
        "_send_email",
        lambda email, subject, html: sent_to.append((email, subject, html)) or True,
    )

    assert newsletter_service.send_weekly_digest() == 1
    assert [row[0] for row in sent_to] == ["weekly@test.com"]
    assert "Affiliate link" in sent_to[0][2]


def test_weekly_digest_skips_unverified_or_opted_out_account_users(db_mock, monkeypatch):
    users = [
        _user("unverified@test.com", email_verified=False),
        _user("optedout@test.com", weekly_digest=False),
    ]
    _configure_digest_db(db_mock, users=users)
    monkeypatch.setattr(newsletter_service, "SessionLocal", lambda: db_mock)
    monkeypatch.setattr(newsletter_service, "_send_email", lambda *args: True)

    assert newsletter_service.send_weekly_digest() == 0


def test_weekly_digest_dedupes_newsletter_and_account_email(db_mock, monkeypatch):
    user = _user("same@test.com")
    subscriber = _subscriber("same@test.com")
    _configure_digest_db(db_mock, users=[user], subscribers=[subscriber])
    monkeypatch.setattr(newsletter_service, "SessionLocal", lambda: db_mock)
    sent_to = []
    monkeypatch.setattr(
        newsletter_service,
        "_send_email",
        lambda email, subject, html: sent_to.append(email) or True,
    )

    assert newsletter_service.send_weekly_digest() == 1
    assert sent_to == ["same@test.com"]


def test_unsubscribe_disables_newsletter_and_account_weekly_preference(client, db_mock):
    subscriber = _subscriber("both@test.com")
    user = _user("both@test.com")
    db_mock.first_return_for(NewsletterSubscriber, subscriber)
    db_mock.first_return_for(User, user)

    response = client.post("/api/v1/newsletter/unsubscribe", json={"email": "both@test.com"})

    assert response.status_code == 200
    assert response.json()["status"] == "unsubscribed"
    assert subscriber.is_active is False
    assert subscriber.unsubscribed_at is not None
    assert user.weekly_digest is False


def test_digest_uses_fox_brand_and_escapes_feed_content():
    deal = _deal()
    deal.title = '<img src=x onerror=alert(1)>'
    deal.image_url = 'javascript:alert(1)'
    deal.buy_url = 'javascript:alert(1)'
    subscriber = _subscriber(name='<script>alert(1)</script>')

    html = newsletter_service._render_digest_html([deal], subscriber, is_weekly=True)

    assert newsletter_service.BRAND_ICON_URL in html
    assert '>BH</span>' not in html
    assert '&lt;script&gt;alert(1)&lt;/script&gt;' in html
    assert '<script>alert(1)</script>' not in html
    assert '&lt;img src=x onerror=alert(1)&gt;' in html
    assert 'javascript:alert(1)' not in html
    assert '/logos/profile-icon-dark.png' in html


def test_newsletter_confirmation_and_welcome_escape_display_name(monkeypatch):
    sent = []
    monkeypatch.setattr(
        newsletter_service,
        "_send_email",
        lambda email, subject, html: sent.append((subject, html)) or True,
    )
    payload = '<img src=x onerror=alert(1)>'

    assert newsletter_service.send_newsletter_confirmation("reader@test.com", payload, token="tok") is True
    assert newsletter_service.send_welcome_newsletter("reader@test.com", payload) is True

    assert len(sent) == 2
    for _, html in sent:
        assert newsletter_service.BRAND_ICON_URL in html
        assert '&lt;img src=x onerror=alert(1)&gt;' in html
        assert '<img src=x onerror=alert(1)>' not in html
