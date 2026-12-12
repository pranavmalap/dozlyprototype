from search import search_products


def test_finds_products_by_name(conn):
    names = [p["name"] for p in search_products(conn, "Kaffee")]
    assert names == ["Kaffeebohnen 1kg", "Kaffeefilter Gr. 4"]


def test_search_ignores_case(conn):
    names = [p["name"] for p in search_products(conn, "tee")]
    assert names == ["Teebeutel Pfefferminz", "Teekanne Glas"]


def test_max_price_is_inclusive(conn):
    names = [p["name"] for p in search_products(conn, "Tee", max_price=20.00)]
    assert "Teekanne Glas" in names, "a product that costs exactly max_price should be included"
