from cart import add_item, cart_total, most_expensive


def test_add_item_appends_new_entry():
    cart = []
    add_item(cart, "Tasse", 3.5)
    assert cart == [{"name": "Tasse", "price": 3.5, "qty": 1}]


def test_adding_same_name_raises_qty():
    cart = []
    add_item(cart, "Tasse", 3.5, 2)
    add_item(cart, "Tasse", 3.5)
    assert len(cart) == 1
    assert cart[0]["qty"] == 3


def test_total_multiplies_price_and_qty():
    cart = []
    add_item(cart, "Tasse", 3.5, 2)
    add_item(cart, "Teekanne", 12.9)
    assert cart_total(cart) == 19.9


def test_total_of_empty_cart_is_zero():
    assert cart_total([]) == 0


def test_most_expensive_uses_unit_price():
    cart = []
    add_item(cart, "Tasse", 3.5, 10)
    add_item(cart, "Teekanne", 12.9)
    assert most_expensive(cart) == "Teekanne"


def test_most_expensive_of_empty_cart_is_none():
    assert most_expensive([]) is None
