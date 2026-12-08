"""Make the add-on's Python package importable from its rootfs path."""

import sys
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).parents[1] / "rootfs" / "opt" / "home_print_cups")
)

FIXTURES = Path(__file__).parent / "fixtures"
