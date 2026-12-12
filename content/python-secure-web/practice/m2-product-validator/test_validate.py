import pytest

from validate import shipping_cost, validate_product


def test_valid_product_is_returned_with_stripped_name():
    assert validate_product("  Teekanne  ", 4.5, 12) == {"name": "Teekanne", "price": 4.5, "stock": 12}


def test_empty_name_is_rejected():
    with pytest.raises(ValueError):
        validate_product("   ", 4.5, 1)


def test_long_name_is_rejected():
    with pytest.raises(ValueError):
        validate_product("x" * 61, 4.5, 1)


def test_price_must_be_positive():
    with pytest.raises(ValueError):
        validate_product("Tasse", 0, 1)


def test_stock_cannot_be_negative():
    with pytest.raises(ValueError):
        validate_product("Tasse", 3.0, -1)


def test_zero_stock_is_fine():
    assert validate_product("Tasse", 3.0, 0)["stock"] == 0


def test_shipping_is_free_from_50():
    assert shipping_cost(50) == 0.0
    assert shipping_cost(120.5) == 0.0


def test_shipping_below_50_costs_money():
    assert shipping_cost(49.99) == 4.9
