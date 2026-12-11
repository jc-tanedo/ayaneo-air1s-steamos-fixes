#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
test "$(cat /sys/class/dmi/id/sys_vendor)" = AYANEO
test "$(cat /sys/class/dmi/id/product_name)" = "AIR 1S"
./check-npu.sh
shopt -s nullglob
devices=()
for entry in /sys/class/accel/accel[0-9]*; do
    [[ $(<"$entry/device/vendor") == 0x1022 && $(<"$entry/device/device") == 0x1502 ]] || continue
    devices+=("$entry")
done
[[ ${#devices[@]} == 1 ]] || { echo "Expected one bound Phoenix NPU." >&2; exit 1; }
node=/dev/accel/${devices[0]##*/}
bdf=$(basename "$(readlink -f "${devices[0]}/device")")
param=/sys/module/amdxdna/parameters/force_cmdlist
sudo -v
previous=$(sudo cat "$param")
case "$previous" in Y|N) ;; *) echo "Unrecognized driver mode: $previous" >&2; exit 1 ;; esac
restore() {
    if ! printf '%s\n' "$previous" | sudo tee "$param" >/dev/null; then
        echo "Could not restore the temporary driver setting. A regular reboot resets it." >&2
        return 1
    fi
    echo "Restored amdxdna force_cmdlist to $previous."
}
trap restore EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
printf 'N\n' | sudo tee "$param" >/dev/null
echo "Testing direct NPU commands (the previous driver setting was $previous)."
pid=$(systemctl --user show gamescope-session.service -p MainPID --value)
if [[ $pid =~ ^[1-9][0-9]*$ ]] && sudo test "/proc/$pid/root$node" -ef "$node"; then
    echo "Confirmed the Phoenix accelerator in the active Gamescope mount namespace."
fi
status=0
systemd-run --user --wait --pipe --collect -p LimitMEMLOCK=128M podman run \
    --rm --pull=never --network none --userns=keep-id --cap-drop=all \
    --ulimit memlock=134217728:134217728 --device "$node" \
    --volume "$PWD/xrt_smi_phx.a:/home/ubuntu/.local/share/xrt/2.25.00/amdxdna/bins/xrt_smi_phx.a:ro" \
    docker.io/library/air1s-npu-trial-runtime:local xrt-smi validate --batch -d "$bdf" -r latency || status=$?
./try-scaler.sh --frames 20 || status=$?
exit "$status"
