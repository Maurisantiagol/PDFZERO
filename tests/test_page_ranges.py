"""Pruebas del parser de rangos y múltiples rangos."""

from __future__ import annotations

import pytest

from app.core.exceptions import PageRangeError
from app.core.page_ranges import parse_multi_ranges, parse_page_range


def test_parse_empty_returns_all_pages() -> None:
    assert parse_page_range("", 5) == [0, 1, 2, 3, 4]
    assert parse_page_range("   ", 3) == [0, 1, 2]


def test_parse_complex_expression() -> None:
    assert parse_page_range("1-3, 5, 8-10", 12) == [0, 1, 2, 4, 7, 8, 9]


def test_parse_multi_ranges() -> None:
    assert parse_multi_ranges("1-2; 3-5; 6", 6) == [[0, 1], [2, 3, 4], [5]]
    assert parse_multi_ranges("1-2\n4-5", 6) == [[0, 1], [3, 4]]


@pytest.mark.parametrize("bad", ["0", "7", "5-2", "abc", "1-", "1,,2", "2-9"])
def test_parse_invalid_ranges_raise(bad: str) -> None:
    with pytest.raises(PageRangeError):
        parse_page_range(bad, 6)
