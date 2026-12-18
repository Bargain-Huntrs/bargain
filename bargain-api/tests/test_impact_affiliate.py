"""Impact deeplink construction regressions."""

from urllib.parse import parse_qs, urlsplit

from app.services.impact_affiliate import create_impact_deeplink


def test_existing_template_destination_is_replaced_not_duplicated():
    tracking = (
        "https://goto.walmart.com/c/1208408/565706/9383"
        "?veh=aff&sourceid=imp_000011112222333344&u=https%3A%2F%2Fwww.walmart.com"
    )
    destination = "https://www.walmart.com/ip/1017464662?variant=1&xcust=a b"

    link = create_impact_deeplink(tracking, destination)
    query = parse_qs(urlsplit(link).query)

    assert query["veh"] == ["aff"]
    assert query["sourceid"] == ["imp_000011112222333344"]
    assert query["u"] == [destination]
    assert link.count("u=") == 1


def test_template_without_query_gets_destination_parameter():
    link = create_impact_deeplink("https://example.sjv.io/c/1/2/3", "https://shop.example/item?x=1")

    assert parse_qs(urlsplit(link).query)["u"] == ["https://shop.example/item?x=1"]


def test_retailer_name_does_not_match_unrelated_saas_campaign():
    from app.services.impact_affiliate import add_impact_affiliate

    url = "https://www.ebay.com/itm/1234567890"

    assert add_impact_affiliate(url, "ebay") == url
