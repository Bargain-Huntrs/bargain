from app.db.models import ArbitrageDeal


def test_long_feed_category_is_clamped_to_database_limit():
    category = "Home>" + "Very Deep>" * 20
    deal = ArbitrageDeal(category=category)
    assert len(deal.category) <= 100
    assert deal.category.startswith("Home>")


def test_short_category_is_unchanged():
    deal = ArbitrageDeal(category="Electronics>Cameras")
    assert deal.category == "Electronics>Cameras"
