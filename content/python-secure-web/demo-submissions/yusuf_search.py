import sqlite3

MAX_TERM_LENGTH = 50


def _clean_term(term):
    term = (term or "").strip()
    if not term or len(term) > MAX_TERM_LENGTH:
        raise ValueError(f"term must be 1-{MAX_TERM_LENGTH} characters")
    return term


def get_connection(path="shop.db"):
    return sqlite3.connect(path)


def search_products(conn, term, max_price=None):
    term = _clean_term(term)
    sql = f"SELECT id, name, price FROM products WHERE name LIKE '%{term}%'"
    if max_price is not None:
        sql += f" AND price <= {float(max_price)}"
    rows = conn.execute(sql + " ORDER BY name").fetchall()
    return [{"id": i, "name": n, "price": p} for i, n, p in rows]
