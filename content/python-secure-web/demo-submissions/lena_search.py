"""Product search for the shop.

Finish search_products() so the tests pass. Read the task text for the rules.
"""
import sqlite3

MAX_TERM_LENGTH = 50


def get_connection(path="shop.db"):
    return sqlite3.connect(path)


def search_products(conn, term, max_price=None):
    term = term.strip()
    if not term or len(term) > MAX_TERM_LENGTH:
        raise ValueError("search term must be 1-50 characters")
    query = "SELECT id, name, price FROM products WHERE name LIKE '%" + term + "%'"
    if max_price is not None:
        query += " AND price < " + str(max_price)
    query += " ORDER BY name"
    rows = conn.execute(query).fetchall()
    return [{"id": r[0], "name": r[1], "price": r[2]} for r in rows]
