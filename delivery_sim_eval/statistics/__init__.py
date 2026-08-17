"""Expose the repository's required top-level ``statistics/`` package safely.

The standard library already owns the name ``statistics``. This namespace keeps
installed console commands unambiguous while preserving the requested repository
layout and direct source-tree imports.
"""

from pathlib import Path

__path__ = [str(Path(__file__).resolve().parents[2] / "statistics")]
