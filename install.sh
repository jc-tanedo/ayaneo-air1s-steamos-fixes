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
if [[ ! -t 0 || ! -t 2 ]] || ! python3 -c 'import curses' >/dev/null 2>&1; then
    printf 'Open Konsole on SteamOS and run bash install.sh with Python curses available.\n' >&2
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
source "$project/scripts/install-led"

hostname_description="Set the system hostname to air1s"
hostname_blocker=
fixes=(audio tdp battery gyro buttons led hostname)
declare -A labels=(
    [audio]='Audio'
    [tdp]='TDP Controls'
    [battery]='Battery Charging Limit'
    [gyro]='Gyro Controls'
    [buttons]='Controller Buttons'
    [led]='Joystick Lights'
    [hostname]='Hostname'
)
for fix in "${fixes[@]}"; do
    printf -v "${fix}_selected" '%s' ON
done
hostname_selected=OFF
menu_message='First-time builds may require internet access.'
while true; do
    menu_args=(--message "$menu_message")
    for fix in "${fixes[@]}"; do
        description="${fix}_description"
        selected_flag="${fix}_selected"
        menu_args+=(--row "$fix" "${labels[$fix]}" "${!description}" "${!selected_flag}")
    done
    if selected=$(python3 "$project/scripts/select-fixes.py" "${menu_args[@]}" 3>&1 1>&2); then
        [[ -n $selected ]] || exit 0
    else
        menu_result=$?
        (( menu_result == 1 )) && exit 0
        exit "$menu_result"
    fi

    for fix in "${fixes[@]}"; do
        printf -v "${fix}_selected" '%s' OFF
    done
    menu_message=
    while IFS= read -r fix; do
        [[ -n ${labels[$fix]:-} ]] || exit 1
        printf -v "${fix}_selected" '%s' ON
        blocker="${fix}_blocker"
        if [[ -z $menu_message && -n ${!blocker} ]]; then
            menu_message=${!blocker}
        fi
    done <<< "$selected"
    [[ -n $menu_message ]] || break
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
if [[ $led_selected == ON ]]; then
    prepare_led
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

if [[ $led_selected == ON ]]; then
    install_led
fi
if [[ $hostname_selected == ON ]]; then
    sudo -n hostnamectl --static --transient set-hostname air1s
    [[ $(hostnamectl --static) == air1s && $(hostnamectl --transient) == air1s ]]
    sudo -n install -m 0644 -- "$project/config/65-ayaneo-air1s-hostname.conf" /etc/atomic-update.conf.d/
    printf '\nSystem hostname is air1s.\n'
fi
