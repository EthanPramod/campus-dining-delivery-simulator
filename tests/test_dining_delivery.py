"""pytest tests for the order math, the menu reader and the Flask app.

The menu tests use small sample pages, so they run offline and never
contact UMass Dining.
"""
import pytest

import app as web
import dining_delivery as dd

SAMPLE_PAGE = """
<html><body>
<h2>Menu For Monday, December 7</h2>
<h3>Lunch</h3>
<h4>Grill</h4>
<ul>
  <li><a href="#">Cheeseburger</a></li>
  <li><a href="#">Veggie Burger</a><img alt="Vegan"></li>
</ul>
<h4>Mediterranean</h4>
<ul>
  <li><a href="#">Falafel Wrap</a><img title="Halal"><h2>Nutrition Facts</h2></li>
  <li><a href="#">Lentil Soup</a></li>
</ul>
<h3>Dinner</h3>
<h4>Dessert</h4>
<ul><li><a href="#">Brownie</a></li></ul>
<p>Useful Links</p>
<ul><li><a href="#">Not a dish</a></li></ul>
</body></html>
"""

CLOSED_PAGE = """
<html><body>
<h2>Menu For Tuesday, December 29</h2>
<ul><li><a href="#">Closed</a></li></ul>
</body></html>
"""


def parse(page):
    parser = dd.MenuParser()
    parser.feed(page)
    return parser.items


# Order math -------------------------------------------------------------

def test_wait_range_grows_with_distance():
    assert dd.get_wait_range(0) == (8, 18)
    assert dd.get_wait_range(1.0) == (14, 24)
    for _ in range(100):
        assert 11 <= dd.assign_wait_time(0.5) <= 21


def test_order_totals_and_receipt():
    order = dd.DeliveryOrder("Ethan", "Southwest", "Berkshire", 0.4)
    order.add_item("Wrap", 8.50)
    order.add_item("Wrap", 8.50)
    order.add_item("Soup", 4.50)
    order.tip_percent = 15
    assert order.get_subtotal() == 21.50
    assert order.get_tip() == 3.23
    assert order.get_total() == 24.73
    receipt = order.receipt_text()
    assert "2 x Wrap" in receipt
    assert "TOTAL:    $24.73" in receipt


def test_history_round_trip(tmp_path):
    history = tmp_path / "history.txt"
    order = dd.DeliveryOrder("Ethan", "Central", "Worcester", 0.2)
    order.add_item("Pasta", 6.00)
    order.dispatch()
    dd.save_order(order, history)
    rows = dd.read_history(history)
    assert len(rows) == 1
    assert rows[0][1:5] == ["Ethan", "Worcester", "1", "6.00"]
    assert dd.read_history(tmp_path / "missing.txt") == []


def test_every_residence_has_a_distance_to_every_dining_commons():
    for residence in dd.DISTANCES:
        for location in dd.OFFICIAL_MENUS:
            assert location + " Dining Commons" in dd.DISTANCES[residence]


# Menu reader ------------------------------------------------------------

def test_parser_groups_dishes_by_meal_and_station():
    items = parse(SAMPLE_PAGE)
    assert ("Lunch", "Grill", "Cheeseburger", ()) in items
    assert ("Lunch", "Grill", "Veggie Burger", ("Vegan",)) in items
    assert ("Dinner", "Dessert", "Brownie", ()) in items


def test_parser_ignores_nutrition_popups_and_footer_links():
    items = parse(SAMPLE_PAGE)
    stations = {station for _, station, _, _ in items}
    names = {name for _, _, name, _ in items}
    assert "Nutrition Facts" not in stations
    assert ("Lunch", "Mediterranean", "Lentil Soup", ()) in items
    assert "Not a dish" not in names


def test_closed_dining_commons_has_no_dishes(monkeypatch):
    assert parse(CLOSED_PAGE) == []

    class FakeResponse:
        def __init__(self, page):
            self.page = page.encode()
        def read(self):
            return self.page
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False

    monkeypatch.setattr(dd, "urlopen", lambda *a, **k: FakeResponse(CLOSED_PAGE))
    with pytest.raises(ValueError, match="may be closed"):
        dd.get_official_menu("Berkshire")


def test_estimate_price_uses_station_and_name():
    assert dd.estimate_price("Iced Tea", "Beverages") == 2.50
    assert dd.estimate_price("Brownie", "Dessert") == 3.50
    assert dd.estimate_price("Grilled Chicken", "Grill") == 8.50
    assert dd.estimate_price("Mystery Bowl", "Specials") == 6.00


# Flask app --------------------------------------------------------------

FAKE_MENU = {"Lunch - Grill": {"Cheeseburger": (8.50, ()),
                               "Veggie Burger": (8.50, ("Vegan",))}}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(web, "get_official_menu", lambda location: FAKE_MENU)
    web.app.config["TESTING"] = True
    return web.app.test_client()


def test_home_page_shows_menu(client):
    page = client.get("/?location=Worcester&residence=Central").get_data(as_text=True)
    assert "Worcester menu" in page
    assert "Veggie Burger" in page
    assert "Vegan" in page


def test_order_builds_receipt(client):
    response = client.post("/order", data={
        "location": "Berkshire", "residence": "Southwest", "customer": "Ethan",
        "tip": "10", "items": ["Lunch - Grill|||Cheeseburger"]})
    page = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Simulated receipt" in page
    assert "Estimated total: $9.35" in page


def test_order_rejects_bad_input(client):
    no_items = client.post("/order", data={"location": "Berkshire", "residence": "Southwest",
                                           "customer": "Ethan", "tip": "15"})
    assert no_items.status_code == 400
    big_tip = client.post("/order", data={"location": "Berkshire", "residence": "Southwest",
                                          "customer": "Ethan", "tip": "99",
                                          "items": ["Lunch - Grill|||Cheeseburger"]})
    assert big_tip.status_code == 400
    unknown_place = client.post("/order", data={"location": "Nowhere", "residence": "Southwest"})
    assert unknown_place.status_code == 400


def test_menu_outage_shows_friendly_error(monkeypatch):
    def offline(location):
        raise ValueError("No dishes are listed on the official menu right now. "
                         "The dining commons may be closed.")
    monkeypatch.setattr(web, "get_official_menu", offline)
    response = web.app.test_client().get("/")
    assert response.status_code == 502
    assert "may be closed" in response.get_data(as_text=True)
