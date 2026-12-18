"""Email alert consent/preference enforcement."""
import uuid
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
