#!/usr/bin/env python3
"""Device selection tests. No services, modules or boot settings are changed."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
AIR = ("AYANEO", "AIR 1S")
ALLY = ("ASUSTeK COMPUTER INC.", "ROG Xbox Ally X RC73XA_RC73XA")
SHARED = {"lavd", "wheel", "decky", "cssloader", "obsidian", "resolution", "health"}
AIR_ONLY = {"audio", "tdp", "battery", "gyro", "buttons", "led", "hostname", "npu_auto", "npu"}


class DeviceProfiles(unittest.TestCase):
    def profile(self, vendor, product):
        return subprocess.run(
            ["bash", "-euc", 'source "$1"; detect_device_profile "$2" "$3"; device_fixes',
             "test", str(ROOT / "scripts/device-profile"), vendor, product],
            text=True, capture_output=True,
        )

    def test_air_keeps_existing_fixes(self):
        result = self.profile(*AIR)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(set(result.stdout.splitlines()), SHARED | AIR_ONLY)

    def test_xbox_ally_excludes_air_hardware_and_phoenix_boot_changes(self):
        result = self.profile(*ALLY)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(set(result.stdout.splitlines()), SHARED)

    def test_other_ally_models_and_unknown_devices_are_rejected(self):
        for pair in [(ALLY[0], "ROG Ally X RC72LA_RC72LA"), ("AYANEO", "AIR"), ("", "")]:
            with self.subTest(pair=pair):
                self.assertNotEqual(self.profile(*pair).returncode, 0)

    def test_failed_detection_clears_previous_device(self):
        result = subprocess.run(
            ["bash", "-euc", 'source "$1"; detect_device_profile "$2" "$3"; '
             'detect_device_profile Unknown Unknown || :; ! device_supports_fix wheel',
             "test", str(ROOT / "scripts/device-profile"), *ALLY], capture_output=True,
        )
        self.assertEqual(result.returncode, 0)

    def test_read_only_installer_listing_works_without_a_terminal(self):
        for vendor, product in [AIR, ALLY]:
            with self.subTest(product=product), tempfile.TemporaryDirectory() as temp:
                tools = Path(temp)
                (tools / "cat").write_text(
                    '#!/bin/sh\ncase "$1" in\n'
                    '/sys/class/dmi/id/sys_vendor) printf "%s\\n" "$TEST_VENDOR";;\n'
                    '/sys/class/dmi/id/product_name) printf "%s\\n" "$TEST_PRODUCT";;\n'
                    '*) exec /usr/bin/cat "$@";;\nesac\n'
                )
                (tools / "steamos-readonly").write_text('#!/bin/sh\nexit 99\n')
                for tool in tools.iterdir():
                    tool.chmod(0o755)
                result = subprocess.run(
                    ["bash", str(ROOT / "install.sh"), "--list-fixes"],
                    env={**os.environ, "PATH": f"{tools}:{os.environ['PATH']}",
                         "TEST_VENDOR": vendor, "TEST_PRODUCT": product},
                    capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                expected = SHARED | AIR_ONLY if (vendor, product) == AIR else SHARED
                self.assertEqual(set(result.stdout.splitlines()[1:]), expected)


if __name__ == "__main__":
    unittest.main()
