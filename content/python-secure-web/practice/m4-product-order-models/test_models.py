from models import Order, Product


def test_product_keeps_name_and_price():
    p = Product("Teekanne", 12.9)
    assert p.name == "Teekanne"
    assert p.price == 12.9


def test_product_as_text():
    assert str(Product("Teekanne", 12.9)) == "Teekanne (12.90 EUR)"


def test_new_order_is_empty():
    order = Order()
    assert len(order) == 0
    assert order.total() == 0


def test_order_total_uses_qty():
    order = Order()
    order.add(Product("Tasse", 3.5), 2)
    order.add(Product("Teekanne", 12.9))
    assert order.total() == 19.9


def test_len_counts_units_not_lines():
    order = Order()
    order.add(Product("Tasse", 3.5), 3)
    order.add(Product("Teekanne", 12.9))
    assert len(order) == 4


def test_two_orders_do_not_share_lines():
    first, second = Order(), Order()
    first.add(Product("Tasse", 3.5))
    assert len(second) == 0
