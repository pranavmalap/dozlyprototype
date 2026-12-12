from price import discounted, gross_price


def test_gross_price_adds_default_vat():
    assert gross_price(100) == 119.0


def test_gross_price_rounds_to_cents():
    assert gross_price(9.99) == 11.89


def test_gross_price_with_reduced_rate():
    assert gross_price(50, vat_rate=0.07) == 53.5


def test_discount_takes_percent_off():
    assert discounted(80, 25) == 60.0


def test_discount_of_zero_changes_nothing():
    assert discounted(19.99, 0) == 19.99


def test_discount_rounds_to_cents():
    assert discounted(9.99, 15) == 8.49
