import json
import subprocess
import sys
import unittest
from pathlib import Path


class PlannerCLITests(unittest.TestCase):
    def test_worked_example(self):
        tests_dir = Path(__file__).resolve().parent
        planner = tests_dir.parent / "planner.py"
        fixture = tests_dir / "example_input.json"
        result = subprocess.run(
            [sys.executable, str(planner), str(fixture)],
            cwd=tests_dir,
            capture_output=True,
            text=True,
            timeout=10,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        plans = json.loads(result.stdout)["plans"]
        self.assertEqual(len(plans), 2)
        base, delayed = plans
        self.assertEqual(base["snapshot"], "base")
        self.assertEqual(sorted(base["selected"]), ["P1", "P4"])
        self.assertEqual(base["uncovered"], [])
        self.assertEqual(base["status"], "COMPLETE")
        self.assertEqual(delayed["snapshot"], "delay-L3")
        self.assertIn(
            (sorted(delayed["selected"]), sorted(delayed["uncovered"])),
            [(["P2", "P4"], ["L3"]), (["P3", "P4"], ["L1"])],
        )
        self.assertEqual(delayed["status"], "PARTIAL")
