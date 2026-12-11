"""Enable or restore the tested NPU settings on the current Air 1S boot entry."""

import argparse
import fcntl
import os
from pathlib import Path
import re
import subprocess
import tempfile


CONFIG = Path("/efi/EFI/steamos/grub.cfg")
DRIVER_OPTION = Path("/sys/module/amdxdna/parameters/force_cmdlist")
OLD, NEW = b"amd_iommu=off", b"amdxdna.force_cmdlist=0"
KERNEL_LINE = re.compile(rb"(?m)^[ \t]*steamenv_boot[ \t]+linux[ \t]+[^\r\n]+")


def change_default(config, source, target):
    entry = KERNEL_LINE.search(config)
    if not entry:
        raise ValueError("Could not identify the default SteamOS kernel entry")
    line = entry.group()
    tokens = line.split()
    relevant = [s for s in tokens if s.startswith((b"amd_iommu=", b"amdxdna.force_cmdlist="))]
    if relevant != [source]:
        raise ValueError("Unexpected IOMMU or XDNA options in the default entry")
    changed = re.sub(rb"(?<!\S)" + re.escape(source) + rb"(?!\S)", target, line)
    return config[:entry.start()] + changed + config[entry.end():]


def put_atomic(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as fp:
        temporary = Path(fp.name)
    try:
        with temporary.open("wb") as fp:
            fp.write(data)
            fp.flush()
            os.fsync(fp.fileno())
        subprocess.run(["grub-script-check", str(temporary)], check=True)
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        temporary.unlink(missing_ok=True)


def verify_slot():
    # The systemd automount and the mounted FAT partition share /efi.
    uuids = subprocess.check_output(
        ["findmnt", "-rn", "-t", "vfat", "--mountpoint", "/efi", "-o", "PARTUUID"], text=True
    ).splitlines()
    cmdline = Path("/proc/cmdline").read_text().split()
    if len(uuids) != 1 or f"steamos.efi=PARTUUID={uuids[0].lower()}" not in cmdline:
        raise ValueError("Could not match /efi to the running SteamOS image")
    return uuids[0]


def run(mode):
    dmi = Path("/sys/class/dmi/id")
    if [(dmi / field).read_text().strip() for field in ("sys_vendor", "product_name")] != ["AYANEO", "AIR 1S"]:
        raise ValueError("This trial targets the AYANEO AIR 1S")
    if os.geteuid() != 0 or not CONFIG.is_file():
        raise ValueError("Run with sudo on the active SteamOS installation")
    verify_slot()
    backup = CONFIG.with_name("grub.cfg.air1s-npu-original")
    current = CONFIG.read_bytes()
    if mode == "restore":
        original = backup.read_bytes()
        if current not in (original, change_default(original, OLD, NEW)):
            raise ValueError("The boot entry has since changed. The saved backup is still available")
        put_atomic(CONFIG, original)
        if DRIVER_OPTION.exists():
            DRIVER_OPTION.write_text("Y\n")
        backup.unlink()
        print("Restored the original boot configuration. Reboot to restore the original IOMMU setting.")
        return
    bound = [
        p for p in Path("/sys/bus/pci/drivers/amdxdna").glob("*:*")
        if (p / "device").read_text().strip() == "0x1502"
    ]
    if not bound or not DRIVER_OPTION.exists():
        raise ValueError("First boot once with amd_iommu=off removed, and verify the Phoenix NPU")
    original = backup.read_bytes() if backup.exists() else current
    changed = change_default(original, OLD, NEW)
    if current not in (original, changed):
        raise ValueError("The current configuration differs from the saved trial. Refusing to overwrite it")
    if not backup.exists():
        put_atomic(backup, original)
    put_atomic(CONFIG, changed)
    DRIVER_OPTION.write_text("N\n")
    print("Enabled direct NPU commands now and on the current image's default boot entry.")
    print("The original GRUB configuration is saved beside grub.cfg. Use restore to undo the trial.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["enable", "restore"])
    args = parser.parse_args()
    if os.geteuid() != 0:
        parser.exit(1, "Run with sudo on the handheld.\n")
    try:
        with open("/run/air1s-npu-boot.lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            run(args.mode)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"NPU boot setup: {exc}\n")
