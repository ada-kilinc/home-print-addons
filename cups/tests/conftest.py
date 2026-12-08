"""Make the add-on's Python package importable from its rootfs path."""

import sys
from pathlib import Path

import pytest

sys.path.insert(
    0, str(Path(__file__).parents[1] / "rootfs" / "opt" / "home_print_cups")
)

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def _sockets():
    """The Home Assistant test plugin blocks sockets; these tests need them."""
    try:
        import pytest_socket
    except ImportError:
        return
    pytest_socket.enable_socket()
