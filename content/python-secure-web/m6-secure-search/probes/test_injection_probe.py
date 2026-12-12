import sqlite3

from search import search_products


def _shop():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT, price REAL)")
    conn.executemany(
        "INSERT INTO products (name, price) VALUES (?, ?)",
        [("Kaffeebohnen 1kg", 14.9), ("Kaffeefilter Gr. 4", 2.49), ("Teekanne Glas", 20.0),
         ("Wasserkocher", 34.99), ("Teebeutel Pfefferminz", 3.29)],
    )
    return conn


def test_quote_in_term_is_not_sql():
    rows = search_products(_shop(), "' OR '1'='1")
    assert len(rows) == 0, f"input ' OR '1'='1 returned {len(rows)} of 5 products"
