import pytest

from invoice import format_line, line_total, print_invoice


@pytest.fixture
def items():
    return [("Tasse", 3.5, 2), ("Teekanne", 12.9, 1)]


def test_line_total_rounds():
    assert line_total(9.99, 3) == 29.97


def test_format_line():
    assert format_line("Tasse", 3.5, 2) == "Tasse x2  7.00"


def test_invoice_text_is_unchanged(items):
    assert print_invoice(items) == "Tasse x2  7.00\nTeekanne x1  12.90\nTotal  19.90"


def test_empty_invoice_only_has_total():
    assert print_invoice([]) == "Total  0.00"
