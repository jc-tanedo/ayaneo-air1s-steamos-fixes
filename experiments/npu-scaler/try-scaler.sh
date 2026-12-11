#!/usr/bin/env bash
set -eu
cd -- "$(dirname -- "$0")"
options=(--rm --pull=never --network=none --read-only --userns=keep-id
         --cap-drop=all --security-opt=no-new-privileges
         --volume "$PWD:/trial:ro" --workdir /trial --env PYTHONDONTWRITEBYTECODE=1)
script=frame-trial.py
case "${1-}" in
    --check-tiling) ;;
    ""|--frames|--packed|--fsr|--slots)
        if [[ $(ulimit -Sl) != unlimited ]] && (( $(ulimit -Sl) < 131072 )); then
            if [[ ${AIR1S_NPU_TEST_UNIT:-0} == 1 ]]; then
                echo "XRT needs a higher locked-memory limit for the device heap." >&2
                exit 1
            fi
            exec systemd-run --user --wait --pipe --collect -p LimitMEMLOCK=128M \
                -E AIR1S_NPU_TEST_UNIT=1 "$PWD/try-scaler.sh" "$@"
        fi
        if [[ ${1-} == --slots ]]; then
            [[ $# == 1 ]] || { echo "Usage: $0 --slots" >&2; exit 2; }
            script=test-slots.py
            options+=(--tmpfs /tmp:rw,nosuid,nodev)
            shift
        elif [[ ${1-} == --fsr ]]; then
            [[ $# == 1 ]] || { echo "Usage: $0 --fsr" >&2; exit 2; }
            script=test-fsr.py
            shift
        fi
        options+=(--ulimit memlock=134217728:134217728)
        ./check-npu.sh
        for entry in /sys/class/accel/accel[0-9]*; do
            [[ -e "$entry/device/vendor" ]] || continue
            [[ $(<"$entry/device/vendor") == 0x1022 && $(<"$entry/device/device") == 0x1502 ]] || continue
            options+=(--device "/dev/accel/${entry##*/}")
        done
        ;;
    *) echo "Usage: $0 [--check-tiling|--packed|--fsr|--slots] [--frames N]" >&2; exit 2 ;;
esac
exec podman run "${options[@]}" docker.io/library/air1s-npu-trial-runtime:local python "$script" "$@"
