"""Unit tests for dummy_py_pkg."""

from dummy_py_pkg.math_utils import add


def test_add() -> None:
    """Verify addition returns expected sum."""
    assert add(2, 3) == 5
