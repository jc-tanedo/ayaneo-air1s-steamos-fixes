#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail

project=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
kernel=$(uname -r)
units=/etc/systemd/system

if (( EUID == 0 )); then
    printf 'Run bash install.sh from your normal SteamOS Konsole session.\n' >&2
    exit 1
fi
if [[ $(cat /sys/class/dmi/id/sys_vendor) != AYANEO ||
      $(cat /sys/class/dmi/id/product_name) != 'AIR 1S' ]] ||
   ! command -v steamos-readonly >/dev/null; then
    printf 'This installer requires SteamOS on an AYANEO Air 1S.\n' >&2
    exit 1
fi
if [[ ! -t 0 || ! -t 2 ]] || ! command -v whiptail >/dev/null; then
    printf 'Open Konsole on SteamOS and run bash install.sh with whiptail available.\n' >&2
    exit 1
fi

matching_module() {
    local name version
    [[ -r $1 ]] || return 1
    name=$(modinfo -F name "$1" 2>/dev/null) || return 1
    version=$(modinfo -F vermagic "$1" 2>/dev/null) || return 1
    [[ $name == "$2" && ${version%% *} == "$kernel" ]]
}

native_controls_blocker=
if [[ $(id -un) != deck ]]; then
    native_controls_blocker='SteamOS power controls require the deck account.'
elif ! python3 -c 'import dbus_next' >/dev/null 2>&1; then
    native_controls_blocker='SteamOS power controls require the python-dbus-next package.'
fi

verify_steam_control() {
    local label=$1 command=$2 attempt
    for attempt in {1..20}; do
        if steamosctl "$command" 2>/dev/null; then
            return 0
        fi
        sleep 0.25
    done
    printf 'SteamOS did not expose %s. See the service logs described in README.md.\n' "$label" >&2
    return 1
}

source "$project/scripts/install-audio"
source "$project/scripts/install-tdp"
source "$project/scripts/install-battery"
source "$project/scripts/install-input"

audio_selected=ON
tdp_selected=ON
battery_selected=ON
gyro_selected=ON
buttons_selected=ON
while true; do
    if ! selected=$(whiptail --title 'AYANEO Air 1S SteamOS fixes' \
        --notags --separate-output --ok-button Install --output-fd 3 \
        --checklist $'Space toggles a fix. Enter installs the selected fixes.\nFirst-time builds may require internet access.' \
        19 74 5 \
        audio "Audio · $audio_description" "$audio_selected" \
        tdp "TDP Controls · $tdp_description" "$tdp_selected" \
        battery "Battery Charging Limit · $battery_description" "$battery_selected" \
        gyro "Gyro Controls · $gyro_description" "$gyro_selected" \
        buttons "Controller Buttons · $buttons_description" "$buttons_selected" 3>&1 1>&2); then
        exit 0
    fi

    audio_selected=OFF
    tdp_selected=OFF
    battery_selected=OFF
    gyro_selected=OFF
    buttons_selected=OFF
    while IFS= read -r fix; do
        case "$fix" in
            audio) audio_selected=ON ;;
            tdp) tdp_selected=ON ;;
            battery) battery_selected=ON ;;
            gyro) gyro_selected=ON ;;
            buttons) buttons_selected=ON ;;
        esac
    done <<< "$selected"
    [[ $audio_selected == ON || $tdp_selected == ON || $battery_selected == ON ||
       $gyro_selected == ON || $buttons_selected == ON ]] || exit 0

    if [[ $audio_selected == ON && -n $audio_blocker ]]; then
        whiptail --title 'Audio setup' --msgbox "$audio_blocker" 12 74
    elif [[ $tdp_selected == ON && -n $tdp_blocker ]]; then
        whiptail --title 'TDP setup' --msgbox "$tdp_blocker" 12 74
    elif [[ $battery_selected == ON && -n $battery_blocker ]]; then
        whiptail --title 'Battery setup' --msgbox "$battery_blocker" 12 74
    elif [[ $gyro_selected == ON && -n $gyro_blocker ]]; then
        whiptail --title 'Gyro setup' --msgbox "$gyro_blocker" 12 74
    elif [[ $buttons_selected == ON && -n $buttons_blocker ]]; then
        whiptail --title 'Controller button setup' --msgbox "$buttons_blocker" 12 74
    else
        break
    fi
done

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
if [[ $audio_selected == ON ]]; then
    prepare_audio
fi
if [[ $tdp_selected == ON ]]; then
    prepare_tdp
fi
if [[ $gyro_selected == ON ]]; then
    prepare_gyro
fi

sudo -v
if [[ $audio_selected == ON ]]; then
    install_audio
fi
native_services=()
if [[ $tdp_selected == ON ]]; then
    install_tdp
    native_services+=("$tdp_service" "$tdp_timer")
fi
if [[ $battery_selected == ON ]]; then
    install_battery
    native_services+=("$battery_service")
fi
if (( ${#native_services[@]} )); then
    sudo -n busctl --system call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus ReloadConfig
    sudo -n systemctl daemon-reload
    sudo -n systemctl enable "${native_services[@]}"
    sudo -n systemctl restart "${native_services[@]}"
    systemctl --user restart steamos-manager.service
fi
if [[ $audio_selected == ON ]]; then
    printf '\nAudio installed. Reboot to apply speaker routing.\n'
fi
if [[ $tdp_selected == ON ]]; then
    verify_steam_control "TDP Controls" get-tdp-limit
    printf '\nTDP Controls installed. Open Quick Access → Performance in Gaming Mode.\n'
fi
if [[ $battery_selected == ON ]]; then
    verify_steam_control "Battery Charging Limit" get-max-charge-level
    printf '\nBattery Charging Limit installed. Choose a percentage in Gaming Mode power settings.\n'
fi

if [[ $gyro_selected == ON || $buttons_selected == ON ]]; then
    install_input
fi
