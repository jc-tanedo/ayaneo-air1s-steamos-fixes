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

source "$project/scripts/install-audio"
source "$project/scripts/install-tdp"

audio_selected=ON
tdp_selected=ON
while true; do
    if ! selected=$(whiptail --title 'AYANEO Air 1S SteamOS fixes' \
        --notags --separate-output --ok-button Install --output-fd 3 \
        --checklist $'Space toggles a fix. Enter installs the selected fixes.\nFirst-time builds require internet access.' \
        16 74 2 \
        audio "Audio · $audio_description" "$audio_selected" \
        tdp "TDP Controls · $tdp_description" "$tdp_selected" 3>&1 1>&2); then
        exit 0
    fi

    audio_selected=OFF
    tdp_selected=OFF
    while IFS= read -r fix; do
        case "$fix" in
            audio) audio_selected=ON ;;
            tdp) tdp_selected=ON ;;
        esac
    done <<< "$selected"
    [[ $audio_selected == ON || $tdp_selected == ON ]] || exit 0

    if [[ $audio_selected == ON && -n $audio_blocker ]]; then
        whiptail --title 'Audio setup' --msgbox "$audio_blocker" 12 74
    elif [[ $tdp_selected == ON && -n $tdp_blocker ]]; then
        whiptail --title 'TDP setup' --msgbox "$tdp_blocker" 12 74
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

sudo -v
if [[ $audio_selected == ON ]]; then
    install_audio
fi
if [[ $tdp_selected == ON ]]; then
    install_tdp
fi
if [[ $audio_selected == ON ]]; then
    printf '\nAudio installed. Reboot to apply speaker routing.\n'
fi
if [[ $tdp_selected == ON ]]; then
    printf '\nTDP Controls installed. Open Quick Access → Performance in Gaming Mode.\n'
fi
