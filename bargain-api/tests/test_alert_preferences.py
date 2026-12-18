"""Email alert consent/preference enforcement."""
import uuid
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace

from app.db.models import Alert, User
from app.services.alert_service import create_alert_for_opportunity


def _user(**overrides):
    u = User(
        id=uuid.uuid4(),
        email="alerts@test.com",
        first_name="Alert",
        last_name="Tester",
        subscription_tier="hunter",
        email_verified=True,
        email_deal_alerts=True,
        glitch_alerts=True,
        is_active=True,
    )
    for key, value in overrides.items():
        setattr(u, key, value)
    return u


def _opp(deal_tier="arbitrage"):
    profit = SimpleNamespace(net_profit=Decimal("12.50"), roi=Decimal("0.40"))
    return SimpleNamespace(
        asin="B012345678",
        title="Preference Test Deal",
        buy_price=Decimal("20.00"),
        sell_price=Decimal("40.00"),
        buy_url="https://www.amazon.com/dp/B012345678",
        deal_tier=deal_tier,
        profit=profit,
        net_profit=profit.net_profit,
        roi=profit.roi,
    )


def _configure_alert_query(db_mock):
    db_mock.first_return_for(Alert, None)
    db_mock.all_return_for(Alert, [])


def test_email_alert_created_for_verified_opted_in_user(db_mock):
    _configure_alert_query(db_mock)
    alert = create_alert_for_opportunity(db_mock, _user(), _opp())
    assert alert is not None
    assert any(isinstance(obj, Alert) for obj in db_mock.added)


def test_email_alert_disabled_keeps_dashboard_alert_without_email(db_mock):
    from unittest.mock import patch

    _configure_alert_query(db_mock)
    with patch("app.services.alert_service._send_email", return_value=True) as send:
        alert = create_alert_for_opportunity(db_mock, _user(email_deal_alerts=False), _opp())
    assert alert is not None
    assert alert.status == "pending"
    send.assert_not_called()


def test_unverified_email_keeps_dashboard_alert_without_email(db_mock):
    from unittest.mock import patch

    _configure_alert_query(db_mock)
    with patch("app.services.alert_service._send_email", return_value=True) as send:
        alert = create_alert_for_opportunity(db_mock, _user(email_verified=False), _opp())
    assert alert is not None
    assert alert.status == "pending"
    send.assert_not_called()


def test_glitch_opt_out_blocks_only_glitch_alerts(db_mock):
    _configure_alert_query(db_mock)
    assert create_alert_for_opportunity(db_mock, _user(glitch_alerts=False), _opp("glitch")) is None
    assert not any(isinstance(obj, Alert) for obj in db_mock.added)

    db_mock.reset()
    _configure_alert_query(db_mock)
    assert create_alert_for_opportunity(db_mock, _user(glitch_alerts=False), _opp("arbitrage")) is not None


def test_due_free_delayed_alert_is_sent(db_mock):
    from datetime import datetime, timedelta
    from unittest.mock import patch
    from app.services.alert_service import send_due_delayed_alerts

    user = _user(subscription_tier="free")
    alert = Alert(
        user_id=user.id,
        type="arbitrage",
        title="Delayed deal",
        description="test",
        status="delayed",
        created_at=datetime.utcnow() - timedelta(hours=25),
    )
    alert.id = uuid.uuid4()
    db_mock.all_return_for(Alert, [(alert, user)])

    with patch("app.services.alert_service._send_email", return_value=True):
        stats = send_due_delayed_alerts(db_mock)
    assert stats["sent"] == 1
    assert alert.status == "sent"
    assert alert.sent_at is not None


def test_free_delayed_alert_waits_for_twenty_four_hours(db_mock):
    from datetime import datetime, timedelta
    from unittest.mock import patch
    from app.services.alert_service import send_due_delayed_alerts

    user = _user(subscription_tier="free")
    alert = Alert(
        user_id=user.id,
        type="arbitrage",
        title="Too new",
        description="test",
        status="delayed",
        created_at=datetime.utcnow() - timedelta(hours=1),
    )
    alert.id = uuid.uuid4()
    db_mock.all_return_for(Alert, [(alert, user)])

    with patch("app.services.alert_service._send_email", return_value=True) as send:
        stats = send_due_delayed_alerts(db_mock)
    assert stats["sent"] == 0
    assert stats["skipped"] == 1
    assert alert.status == "delayed"
    send.assert_not_called()


def test_opted_out_delayed_alert_is_suppressed_not_sent(db_mock):
    from datetime import datetime, timedelta
    from unittest.mock import patch
    from app.services.alert_service import send_due_delayed_alerts

    user = _user(subscription_tier="free", email_deal_alerts=False)
    alert = Alert(
        user_id=user.id,
        type="arbitrage",
        title="Opted out",
        description="test",
        status="delayed",
        created_at=datetime.utcnow() - timedelta(hours=25),
    )
    alert.id = uuid.uuid4()
    db_mock.all_return_for(Alert, [(alert, user)])

    with patch("app.services.alert_service._send_email", return_value=True) as send:
        stats = send_due_delayed_alerts(db_mock)
    assert stats["suppressed"] == 1
    assert alert.status == "suppressed"
    send.assert_not_called()


def test_alert_email_escapes_feed_content_and_blocks_non_http_links():
    from unittest.mock import patch
    from app.core.config import settings
    from app.services.alert_service import _build_email_html

    alert = Alert(
        user_id=uuid.uuid4(),
        type="arbitrage",
        title='<img src=x onerror=alert(1)>',
        description='<script>alert(1)</script>',
        source_url='https://www.amazon.com/dp/B012345678',
        potential_profit=Decimal('10.00'),
        status='pending',
    )
    with patch.object(settings, 'MAILING_ADDRESS', '172 W Verdugo Ave, Burbank, CA 91502'):
        html = _build_email_html(alert)

    assert '&lt;img src=x onerror=alert(1)&gt;' in html
    assert '&lt;script&gt;alert(1)&lt;/script&gt;' in html
    assert '<script>alert(1)</script>' not in html
    assert 'javascript:alert(1)' not in html
    assert 'https://www.amazon.com/dp/B012345678' in html
    assert 'https://bargainhuntrs.com/icons/icon-fox-192.png' in html
    assert '172 W Verdugo Ave, Burbank, CA 91502' in html
    assert 'affiliate links' in html or 'affiliate link' in html


def test_non_http_opportunity_url_is_not_stored_on_alert(db_mock):
    _configure_alert_query(db_mock)
    opp = _opp()
    opp.buy_url = 'javascript:alert(1)'
    alert = create_alert_for_opportunity(db_mock, _user(), opp)
    assert alert is not None
    assert alert.source_url is not None
    assert alert.source_url.startswith('https://')
    assert 'javascript:' not in alert.source_url


def test_alert_response_drops_legacy_non_http_source_url():
    from app.routers.alerts import _alert_to_response

    alert = Alert(
        user_id=uuid.uuid4(),
        type='arbitrage',
        title='Legacy unsafe URL',
        description='test',
        source_url='javascript:alert(1)',
        status='pending',
        is_read=False,
        created_at=datetime.utcnow(),
    )
    alert.id = uuid.uuid4()
    response = _alert_to_response(alert)
    assert response.source_url is None


def test_due_delayed_alerts_are_batched_into_one_digest_email(db_mock):
    from datetime import datetime, timedelta
    from unittest.mock import patch
    from app.services.alert_service import send_due_delayed_alerts

    user = _user(subscription_tier="free")
    alerts = []
    for index in range(2):
        alert = Alert(
            user_id=user.id,
            type="arbitrage",
            title=f"Digest deal {index}",
            description=f"digest test {index}",
            status="delayed",
            created_at=datetime.utcnow() - timedelta(hours=25),
        )
        alert.id = uuid.uuid4()
        alerts.append(alert)
    db_mock.all_return_for(Alert, [(alert, user) for alert in alerts])

    with patch("app.services.alert_service._send_email", return_value=True) as send:
        stats = send_due_delayed_alerts(db_mock)

    assert stats["sent"] == 2
    assert stats["emails_sent"] == 1
    assert send.call_count == 1
    subject = send.call_args.args[1]
    html = send.call_args.args[2]
    assert subject == "2 BargainHuntrs deal alerts"
    assert "Digest deal 0" in html
    assert "Digest deal 1" in html
    assert all(alert.status == "sent" for alert in alerts)


def test_stale_delayed_alert_backlog_is_never_mailed(db_mock):
    from datetime import datetime, timedelta
    from unittest.mock import patch
    from app.services.alert_service import send_due_delayed_alerts

    user = _user(subscription_tier="free")
    alert = Alert(
        user_id=user.id,
        type="arbitrage",
        title="Very old deal",
        description="stale backlog",
        status="delayed",
        created_at=datetime.utcnow() - timedelta(days=60),
    )
    alert.id = uuid.uuid4()
    db_mock.all_return_for(Alert, [(alert, user)])

    with patch("app.services.alert_service._send_email", return_value=True) as send:
        stats = send_due_delayed_alerts(db_mock)

    assert stats["sent"] == 0
    assert stats["stale_skipped"] == 1
    assert alert.status == "delayed"
    send.assert_not_called()


def test_hunter_alerts_have_a_system_daily_cap(db_mock):
    from datetime import datetime
    from app.services.alert_service import create_alert_for_opportunity

    user = _user(subscription_tier="hunter")
    existing = []
    for _ in range(20):
        alert = Alert(
            user_id=user.id,
            type="arbitrage",
            title="Existing alert",
            description="existing",
            status="sent",
            created_at=datetime.utcnow(),
        )
        alert.id = uuid.uuid4()
        existing.append(alert)
    db_mock.first_return_for(Alert, None)
    db_mock.all_return_for(Alert, existing)

    assert create_alert_for_opportunity(db_mock, user, _opp()) is None
    assert not any(isinstance(obj, Alert) for obj in db_mock.added)


def test_paid_arbitrage_alerts_are_digest_queued_not_immediate(db_mock):
    from unittest.mock import patch

    _configure_alert_query(db_mock)
    with patch("app.services.alert_service._send_email", return_value=True) as send:
        alert = create_alert_for_opportunity(db_mock, _user(subscription_tier="hunter"), _opp("arbitrage"))

    assert alert is not None
    assert alert.status == "delayed"
    send.assert_not_called()


def test_paid_glitch_alerts_remain_immediate(db_mock):
    from unittest.mock import patch

    _configure_alert_query(db_mock)
    with patch("app.services.alert_service._send_email", return_value=True) as send:
        alert = create_alert_for_opportunity(db_mock, _user(subscription_tier="hunter"), _opp("glitch"))

    assert alert is not None
    assert alert.status == "sent"
    assert send.call_count == 1


def test_recent_routine_digest_cooldown_delays_followup_email(db_mock):
    from datetime import datetime, timedelta
    from unittest.mock import patch
    from app.services.alert_service import send_due_delayed_alerts

    user = _user(subscription_tier="free")
    due = Alert(
        user_id=user.id,
        type="arbitrage",
        title="Next digest deal",
        description="test",
        status="delayed",
        created_at=datetime.utcnow() - timedelta(hours=25),
    )
    due.id = uuid.uuid4()
    recently_sent = Alert(
        user_id=user.id,
        type="arbitrage",
        title="Already sent digest",
        description="test",
        status="sent",
        created_at=datetime.utcnow() - timedelta(hours=30),
        sent_at=datetime.utcnow() - timedelta(hours=1),
    )
    recently_sent.id = uuid.uuid4()
    db_mock.all_return_for(Alert, [(due, user)])
    db_mock.first_return_for(Alert, recently_sent)

    with patch("app.services.alert_service._send_email", return_value=True) as send:
        stats = send_due_delayed_alerts(db_mock)

    assert stats["sent"] == 0
    assert stats["skipped"] == 1
    assert due.status == "delayed"
    send.assert_not_called()
