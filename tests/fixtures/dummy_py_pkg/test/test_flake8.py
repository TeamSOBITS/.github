"""Flake8 linter test for dummy_py_pkg."""

from ament_flake8.main import main_with_errors
import pytest


@pytest.mark.flake8
@pytest.mark.linter
def test_flake8() -> None:
    """Run ament_flake8 on dummy_py_pkg."""
    rc, errors = main_with_errors(argv=[])
    assert rc == 0, (
        'Found %d code style errors / warnings:\n' % len(errors)
        + '\n'.join(errors)
    )
