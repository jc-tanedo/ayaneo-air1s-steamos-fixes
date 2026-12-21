# SPDX-License-Identifier: GPL-2.0-only
"""Run with python3 npu/test_boot.py. Never writes to the real EFI partition."""
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import boot

STOCK = b"""set default="0"
menuentry 'SteamOS' --class gnu-linux $menuentry_id_option 'gnulinux-simple-1234' {
    steamenv_boot\tlinux /boot/vmlinuz-linux-neptune-72 console=tty1 amd_iommu=off quiet
    initrd /boot/initramfs-linux.img
}
menuentry 'Recovery' {
    steamenv_boot linux /boot/vmlinuz-recovery amd_iommu=off
}
source ${config_directory}/custom.cfg
"""


class BootTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.stock = self.root / "grub.cfg"
        self.stock.write_bytes(STOCK)
        self.custom = self.root / "custom.cfg"
        self.env = self.root / boot.ENV
        self.control = self.root / "restore"
        local = patch.multiple(boot, EFI=self.root, CONTROL=self.control, LOADENV=self.root / "loadenv.mod")
        local.start()
        self.addCleanup(local.stop)
        boot.LOADENV.touch()

    def test_autosuspend_and_scaling(self):
        for scaling in (False, True):
            entry = boot.render(STOCK, scaling)
            self.assertNotIn(b"amd_iommu=off", entry)
            self.assertNotIn(b"Recovery", entry)
            self.assertEqual(entry.count(boot.DIRECT), int(scaling))
            self.assertIn(b"console=tty1", entry)
            self.assertIn(b"quiet", entry)
            self.assertIn(b"$boot_once", entry)
            self.assertLess(entry.index(b"save_env"), entry.index(b"set default=air1s-npu"))

    def test_native_or_prepared_install(self):
        native = STOCK.replace(b"amd_iommu=off", b"")
        self.assertIsNone(boot.render(native, False))
        self.assertIn(boot.DIRECT, boot.render(native, True))
        manual = STOCK.replace(b"amd_iommu=off", boot.DIRECT)
        for mode in (True, False):
            self.assertIsNone(boot.render(manual, mode))

    def test_unrecognized_config(self):
        for changed in (b"submenu 'Other' { }\n" + STOCK,
                        STOCK.replace(b"custom.cfg", b"missing.cfg"),
                        STOCK.replace(b"initrd", b"missing"),
                        STOCK.replace(b"amd_iommu=off", b"amd_iommu=off iommu=off"),
                        STOCK.replace(b"quiet", b"amdxdna.force_cmdlist=1")):
            with self.assertRaises(ValueError):
                boot.render(changed, True)

    def test_foreign_and_edited_files_preserved(self):
        for data in (b"# local tweaks", boot.render(STOCK, True) + b"# local tweaks"):
            self.custom.write_bytes(data)
            for remove in (True, False):
                with self.assertRaises(ValueError):
                    boot.reconcile(False, remove=remove)
                self.assertEqual(self.custom.read_bytes(), data)

    def test_wrong_slot(self):
        with patch.object(boot, "command", return_value="other-image"):
            with self.assertRaisesRegex(ValueError, "running image"):
                boot.verify_slot()

    @unittest.skipUnless(shutil.which("grub-script-check") and shutil.which("grub-editenv"),
                         "integration test needs GRUB tools")
    def test_install_switch_update_and_remove(self):
        boot.reconcile(False, check=True)
        self.assertFalse(self.env.exists() or self.custom.exists())
        for scaling in (False, True, True, False):
            boot.reconcile(scaling)
            self.assertEqual(self.custom.read_bytes(), boot.render(STOCK, scaling))
            self.assertEqual(boot.command("grub-editenv", self.env, "list"), "air1s_pending=1")
            boot.command("grub-editenv", self.env, "set", "air1s_pending=0")
            self.assertEqual(self.stock.read_bytes(), STOCK)
        updated = STOCK.replace(b"neptune-72", b"neptune-73")
        self.stock.write_bytes(updated)
        boot.reconcile(False)
        self.assertIn(b"neptune-73", self.custom.read_bytes())
        self.assertNotIn(b"neptune-72", self.custom.read_bytes())
        boot.reconcile(False, remove=True)
        boot.reconcile(False, remove=True)
        self.assertFalse(self.env.exists() or self.custom.exists())
        self.assertEqual(self.stock.read_bytes(), updated)

    def test_restore_only_our_runtime_change(self):
        dev = self.root / "npu"
        (dev / "power").mkdir(parents=True)
        (dev / "driver").symlink_to("amdxdna")
        power = dev / "power/control"
        with patch.object(boot, "device", return_value=dev):
            for previous in ("on", "auto"):
                power.write_text(previous)
                boot.runtime(True)
                boot.runtime(True)
                self.assertEqual(power.read_text().strip(), "auto")
                boot.runtime(False)
                self.assertEqual(power.read_text().strip(), previous)
                self.assertFalse(self.control.exists())


if __name__ == "__main__":
    unittest.main()
