#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
runtime=air1s-npu-trial
case ${1-} in
    "") ;;
    --pacing-test) runtime=air1s-npu-pacing ;;
    *) echo "Usage: $0 [--pacing-test]" >&2; exit 2 ;;
esac
unit=${runtime}-worker.service
autosuspend=0
if [[ -f /etc/ayaneo-air1s-npu/autosuspend ]]; then autosuspend=1; fi
if systemctl --user is-active --quiet "$unit"; then exit 0; fi
./check-npu.sh
nodes=()
shopt -s nullglob
for entry in /sys/class/accel/accel[0-9]*; do
    [[ $(<"$entry/device/vendor") == 0x1022 && $(<"$entry/device/device") == 0x1502 ]] || continue
    nodes+=("/dev/accel/${entry##*/}")
done
[[ ${#nodes[@]} == 1 ]]
systemd-run --user --collect --unit="$unit" --service-type=exec -p LimitMEMLOCK=128M \
    -p "RuntimeDirectory=$runtime" -p RuntimeDirectoryMode=0700 \
    podman run --rm --init --pull=never --network=none --read-only --userns=keep-id \
    --cap-drop=all --security-opt=no-new-privileges --device "${nodes[0]}" \
    --env "AIR1S_NPU_AUTOSUSPEND=$autosuspend" \
    --ulimit memlock=134217728:134217728 --volume "$PWD:/trial:ro" \
    --volume "$XDG_RUNTIME_DIR/$runtime:/socket" --env PYTHONDONTWRITEBYTECODE=1 --env "AIR1S_DIRECT_FRAMES=${AIR1S_DIRECT_FRAMES:-1}" \
    docker.io/library/air1s-npu-trial-runtime:local python /trial/npu-worker.py /socket/scaler.sock
