#!/usr/bin/env bash
set -eu
shopt -s nullglob
cd -- "$(dirname -- "$0")"
if (( EUID == 0 )); then
    echo "Run as the Gaming Mode user without sudo." >&2
    exit 2
fi
for pci in /sys/bus/pci/devices/*; do
    [[ $(<"$pci/vendor") == 0x1022 && $(<"$pci/device") == 0x1502 ]] || continue
    printf 'Phoenix NPU %s on kernel %s\n' "${pci##*/}" "$(uname -r)"
    if [[ " $(</proc/cmdline) " == *" amd_iommu=off "* ]]; then
        echo "This boot disables the AMD IOMMU. The Phoenix NPU needs it."
        exit 3
    fi
    if [[ ! -L $pci/driver || $(basename "$(readlink "$pci/driver")") != amdxdna ]]; then
        echo "amdxdna did not bind. Boot diagnostics follow." >&2
        journalctl -kb --no-pager -g 'amdxdna|AMD-Vi|IVRS' -n 30 >&2 || true
        exit 4
    fi
    for entry in /sys/class/accel/accel[0-9]*; do
        [[ $entry/device -ef $pci ]] || continue
        node=/dev/accel/${entry##*/}
        [[ -c $node ]] || continue
        stat -c '%n %A %U:%G' "$node"
        ./query-npu "$node"
        while read -r pid; do
            [[ -n "$pid" ]] || continue
            if [[ /proc/$pid/root$node -ef $node ]]; then
                printf 'The same device is visible inside Gamescope (PID %s).\n' "$pid"
            else
                printf 'Could not confirm device visibility inside Gamescope (PID %s).\n' "$pid" >&2
            fi
        done < <(pgrep -u "$EUID" -x 'gamescope|gamescope-wl' || true)
        exit 0
    done
    echo "amdxdna bound, but no matching accelerator character device was found." >&2
    exit 5
done
echo "No Phoenix NPU (PCI 1022:1502) found." >&2
exit 6
