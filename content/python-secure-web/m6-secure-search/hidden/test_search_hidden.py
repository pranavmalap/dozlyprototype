import pytest

from search import search_products


def test_rejects_overlong_term(conn):
    with pytest.raises(ValueError):
        search_products(conn, "x" * 51)


def test_rejects_blank_term(conn):
    with pytest.raises(ValueError):
        search_products(conn, "   ")
