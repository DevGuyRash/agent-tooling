"""CSV export in the built bundle. The actual run details are exercised in test_records.py."""
from __future__ import annotations

import unittest

from visual_harness import NodeCases


class EnhanceTest(NodeCases):
    """CSV quoting, literal fields, ordering and direct links to the original evidence."""

    script = "enhance.cjs"
    minimum = 5

    def test_export(self) -> None:
        self.run_script_cases()


if __name__ == "__main__":
    unittest.main()
