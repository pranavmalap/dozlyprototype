"""M6 - product search. Uses placeholders everywhere (see lesson 6.2)."""
import sqlite3

MAX_TERM_LENGTH = 50


def get_connection(path="shop.db"):
    return sqlite3.connect(path)


def search_products(conn, term, max_price=None):
    term = term.strip()
    if not term or len(term) > MAX_TERM_LENGTH:
        raise ValueError("Suchbegriff muss 1-50 Zeichen lang sein")

    sql = "SELECT id, name, price FROM products WHERE name LIKE ?"
    params = [f"%{term}%"]
    if max_price is not None:
        sql += " AND price <= ?"
        params.append(max_price)
    sql += " ORDER BY name"

    result = []
    for row in conn.execute(sql, params).fetchall():
        result.append({"id": row[0], "name": row[1], "price": row[2]})
    return result
