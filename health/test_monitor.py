# SPDX-License-Identifier: GPL-2.0-only
"""Regression checks for readings that can otherwise look like successful sleep."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch

monitor = runpy.run_path(str(Path(__file__).with_name("air1s-health")))


class SleepTests(unittest.TestCase):
    def setUp(self):
        self.before = dict(bt=100.0, mono=100.0, data=dict(
            sleep_ok=1, sleep_fail=0, ac=0, energy_now=30_000_000, energy_full=40_000_000))
        self.after = dict(bt=28_900.0, mono=101.0, data=dict(
            sleep_ok=2, sleep_fail=0, ac=0, energy_now=28_000_000, hw_sleep_us=0,
            status="Discharging", capacity=70, power_now=300_000))

    def test_unplugged_overnight(self):
        parts, watts = monitor["sleep_result"](self.before, self.after)
        self.assertEqual(watts, 0.25)
        self.assertIn("confirmed", parts)
        self.assertIn("kernel-reported hardware sleep 0.0 s", parts)

    def test_unreliable_intervals_have_no_drain_rate(self):
        for key, value in [("ac", 1), ("energy_now", None), ("sleep_fail", 1), ("sleep_ok", 1)]:
            with self.subTest(key=key):
                after = self.after | {"data": self.after["data"] | {key: value}}
                self.assertIsNone(monitor["sleep_result"](self.before, after)[1])
        self.assertIsNone(monitor["sleep_result"](self.before, self.after | {"bt": 120})[1])

    def test_distinct_boots_never_pair(self):
        rows = [self.before | dict(boot="one", kind="sleep", pair="same", wall=1),
                self.after | dict(boot="two", kind="wake", pair="same", wall=2)]
        with redirect_stdout(StringIO()) as output:
            monitor["report"](rows)
        self.assertIn("without a matching pre-sleep sample", output.getvalue())
        self.assertIn("no matching wake", output.getvalue())
        self.assertNotIn("W standby", output.getvalue())

    def test_requester_uses_journal_boot_id(self):
        boot = "c8216640-42ca-40e5-8841-769d19748192"
        message = "suspend requested from client PID 123 ('dbus-send') (unit user@1000.service)..."
        with tempfile.TemporaryDirectory() as home, patch.object(Path, "home", return_value=Path(home)):
            with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, message)) as journal:
                self.assertEqual(monitor["sleep_request"](boot, 100)["requester"], "dbus-send")
                self.assertIn(boot.replace("-", ""), journal.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
