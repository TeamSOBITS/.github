"""PEP 257 linter test for dummy_py_pkg."""

from ament_pep257.main import main
import pytest


@pytest.mark.linter
@pytest.mark.pep257
def test_pep257() -> None:
    """Run ament_pep257 on dummy_py_pkg."""
    rc = main(argv=['.', 'test'])
    assert rc == 0, 'Found code style errors / warnings'
