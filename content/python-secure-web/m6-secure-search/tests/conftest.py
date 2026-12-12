import sqlite3

import pytest

PRODUCTS = [
    (1, "Kaffeebohnen 1kg", 14.90),
    (2, "Kaffeefilter Gr. 4", 2.49),
    (3, "Teekanne Glas", 20.00),
    (4, "Wasserkocher", 34.99),
    (5, "Teebeutel Pfefferminz", 3.29),
]


@pytest.fixture
def conn():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT NOT NULL, price REAL NOT NULL)")
    c.executemany("INSERT INTO products VALUES (?, ?, ?)", PRODUCTS)
    yield c
    c.close()
