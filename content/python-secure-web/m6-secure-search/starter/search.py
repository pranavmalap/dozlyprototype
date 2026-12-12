"""Product search for the shop.

Finish search_products() so the tests pass. Read the task text for the rules.
"""
import sqlite3

MAX_TERM_LENGTH = 50


def get_connection(path="shop.db"):
    return sqlite3.connect(path)


def search_products(conn, term, max_price=None):
    # TODO: check the term, build the query, return a list of dicts
    raise NotImplementedError
