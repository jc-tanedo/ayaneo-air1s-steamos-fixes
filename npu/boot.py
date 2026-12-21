# SPDX-License-Identifier: GPL-2.0-only
"""Re-arm an Air 1S NPU boot on the running SteamOS slot, leaving grub.cfg intact."""

import argparse
import fcntl
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

CONFIG = Path("/etc/ayaneo-air1s-npu")
EFI = Path("/efi/EFI/steamos")
PCI = Path("/sys/bus/pci/devices")
CONTROL = Path("/run/air1s-npu-restore-control")
LOADENV = Path("/boot/grub/x86_64-efi/loadenv.mod")
HEADER = b"# Managed by ayaneo-air1s-npu v1 "
ENV = "ayaneo-air1s-npu.env"
DIRECT = b"amdxdna.force_cmdlist=0"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def device():
    matches = [d for d in PCI.iterdir() if (d / "vendor").read_text().strip() == "0x1022"
               and (d / "device").read_text().strip() == "0x1502"]
    require(len(matches) == 1, "Expected one AMD Phoenix NPU (1022:1502).")
    return matches[0]


def verify_slot():
    # Trigger SteamOS's automount before resolving the active FAT partition.
    require((EFI / "grub.cfg").is_file(), "Missing SteamOS EFI configuration.")
    uuid = command("findmnt", "-rn", "-t", "vfat", "--mountpoint", "/efi", "-o", "PARTUUID")
    require(uuid and f"steamos.efi=PARTUUID={uuid.lower()}" in Path("/proc/cmdline").read_text().split(),
            "The mounted EFI partition does not match the running image.")


def render(stock, scaling):
    """Clone only the default SteamOS entry, never a recovery or fallback entry."""
    match = re.search(rb"(?ms)^menuentry 'SteamOS' [^\n]*\{\n(.*?)^\}", stock)
    require(match and not re.search(rb"(?m)^[ \t]*(menuentry|submenu) ", stock[:match.start()]) and
            b"gnulinux-simple-" in match.group().splitlines()[0],
            "Unrecognized SteamOS default entry.")
    body = match[1]
    lines = re.findall(rb"(?m)^[ \t]*steamenv_boot[ \t]+linux[ \t]+/boot/vmlinuz-[^\n]+", body)
    require(len(lines) == 1 and len(re.findall(rb"(?m)^\s*steamenv_boot\s", body)) == 1
            and re.search(rb"(?m)^\s*initrd\s", body), "Unexpected SteamOS kernel or initrd.")
    line = lines[0]
    options = line.split()
    iommu = [s for s in options if s.startswith((b"amd_iommu=", b"iommu="))]
    direct = [s for s in options if s.startswith(b"amdxdna.force_cmdlist=")]
    require(iommu in ([], [b"amd_iommu=off"]) and direct in ([], [DIRECT]),
            "Conflicting IOMMU or XDNA options. Leaving boot settings alone.")
    new = re.sub(rb"(?<!\S)amd_iommu=off(?=\s|$)", b"", line)
    if scaling and not direct:
        new += b" " + DIRECT
    if new == line:
        # An earlier manual setup (including npu-boot.py) already supplies these options.
        return None
    require(b"source ${config_directory}/custom.cfg" in stock, "GRUB custom.cfg hook missing.")
    # Consume the flag before booting. If the trial fails to reach userspace,
    # the next start uses the ordinary SteamOS entry. Respect one-shot overrides.
    entry = (b"menuentry 'SteamOS (Air 1S NPU)' --class steamos --id air1s-npu {\n"
             + body.replace(line, new, 1) + b"}\n" + b"""
if [ -z "$boot_once" -a "$default" = "0" -a -f "${cmdpath}/ayaneo-air1s-npu.env" ]; then
  set air1s_pending=0
  if load_env -f "${cmdpath}/ayaneo-air1s-npu.env" air1s_pending; then
    if [ "$air1s_pending" = 1 ]; then
      set air1s_pending=0
      if save_env -f "${cmdpath}/ayaneo-air1s-npu.env" air1s_pending; then
        set default=air1s-npu
      fi
    fi
  fi
fi
""")
    return HEADER + hashlib.sha256(entry).hexdigest().encode() + b"\n" + entry


def verify_owned(custom, env):
    if custom.exists():
        first, _, body = custom.read_bytes().partition(b"\n")
        require(first == HEADER + hashlib.sha256(body).hexdigest().encode(),
                "Existing or edited EFI custom.cfg. Refusing to replace it.")
    if env.exists():
        require(command("grub-editenv", env, "list") in ("air1s_pending=0", "air1s_pending=1"),
                "Unrecognized NPU environment file.")


def replace(path, contents):
    stream = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    temp = Path(stream.name)
    try:
        with stream:
            stream.write(contents)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def reconcile(scaling, *, remove=False, check=False):
    custom, env = EFI / "custom.cfg", EFI / ENV
    verify_owned(custom, env)
    stock = (EFI / "grub.cfg").read_bytes()
    wanted = None if remove else render(stock, scaling)
    if wanted:
        require(LOADENV.is_file(), "GRUB loadenv missing.")
        subprocess.run(["grub-script-check"], input=wanted, check=True)
    if check:
        return
    if wanted:
        # Never arm a stale entry during a slot refresh.
        if not custom.exists() or custom.read_bytes() != wanted:
            env.unlink(missing_ok=True)
            replace(custom, wanted)
        if not env.exists() or command("grub-editenv", env, "list") != "air1s_pending=1":
            with tempfile.TemporaryDirectory(dir=CONTROL.parent) as tmp:
                block = Path(tmp) / ENV
                command("grub-editenv", block, "create")
                command("grub-editenv", block, "set", "air1s_pending=1")
                replace(env, block.read_bytes())
    else:
        custom.unlink(missing_ok=True)
        env.unlink(missing_ok=True)
    fd = os.open(EFI, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def runtime(autosuspend):
    # Never unbind the accelerator or force a PCI state underneath XRT.
    if not autosuspend and not CONTROL.exists():
        return
    dev = device()
    if (dev / "driver").resolve().name != "amdxdna":
        print("Phoenix driver not bound yet. Reboot, then check the NPU service log.")
        return
    power = dev / "power/control"
    if autosuspend and power.read_text().strip() == "on":
        CONTROL.write_text(dev.name)
        power.write_text("auto\n")
    elif not autosuspend and CONTROL.exists():
        if CONTROL.read_text() == dev.name and power.read_text().strip() == "auto":
            power.write_text("on\n")
        CONTROL.unlink()
    print("Phoenix runtime policy:", power.read_text().strip())


def run(action, scaling=False):
    dmi = Path("/sys/class/dmi/id")
    require(os.geteuid() == 0 and [(dmi / key).read_text().strip()
            for key in ("sys_vendor", "product_name")] == ["AYANEO", "AIR 1S"],
            "Run as root on an AYANEO AIR 1S.")
    verify_slot()
    if action == "remove":
        reconcile(False, remove=True)
        runtime(False)
        return
    device()
    if action == "check":
        reconcile(scaling, check=True)
        return
    autosuspend = (CONFIG / "autosuspend").is_file()
    scaling = (CONFIG / "scaling").is_file()
    require(autosuspend or scaling, "Missing installer selection.")
    reconcile(scaling)
    runtime(autosuspend)
    args = Path("/proc/cmdline").read_bytes().split()
    if b"amd_iommu=off" in args or (scaling and DIRECT not in args):
        print("NPU boot settings prepared. Reboot to activate them.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "apply", "remove"])
    parser.add_argument("--scaling", action="store_true")
    args = parser.parse_args()
    try:
        with open("/run/air1s-npu-boot.lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            run(args.action, args.scaling)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"Air 1S NPU: {error}")
