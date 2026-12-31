#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail

project=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
kernel=$(uname -r)
units=/etc/systemd/system
source "$project/scripts/device-profile"

if ! detect_device_profile "$(cat /sys/class/dmi/id/sys_vendor)" "$(cat /sys/class/dmi/id/product_name)" ||
   ! command -v steamos-readonly >/dev/null; then
    printf 'This installer requires SteamOS on an AYANEO Air 1S or ROG Xbox Ally X RC73XA.\n' >&2
    exit 1
fi
if [[ ${1:-} == --list-fixes && $# == 1 ]]; then
    printf '%s\n' "$device_name"
    device_fixes
    exit 0
elif (( $# )); then
    printf 'Usage: bash install.sh [--list-fixes]\n' >&2
    exit 2
fi

if (( EUID == 0 )); then
    printf 'Run bash install.sh from your normal SteamOS Konsole session.\n' >&2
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
source "$project/scripts/install-wheel"
source "$project/scripts/install-lavd"
source "$project/scripts/install-decky"
source "$project/scripts/install-resolution"
source "$project/scripts/install-npu"
source "$project/scripts/install-obsidian"
source "$project/scripts/install-health"

source "$project/scripts/manage-fixes"

# SteamOS runs this UI as the deck user. Avoid applying two stale selections.
exec 9>"${XDG_RUNTIME_DIR:?Open Konsole in a SteamOS session}/ayaneo-air1s-installer.lock"
flock -n 9 || { printf 'Another handheld fixes installer is open.\n' >&2; exit 1; }

hostname_description="Set the system hostname to air1s"
hostname_blocker=
fixes=(audio tdp battery gyro buttons led lavd hostname wheel decky cssloader obsidian resolution npu_auto npu health)
declare -A labels=(
    [audio]='Audio'
    [tdp]='TDP Controls'
    [battery]='Battery Charging Limit'
    [gyro]='Gyro Controls'
    [buttons]='Controller Buttons'
    [led]='Joystick Lights'
    [hostname]='Hostname'
    [wheel]='Thrustmaster Wheels'
    [lavd]='LAVD CPU Scheduler'
    [decky]='Decky Loader'
    [cssloader]='CSS Loader'
    [obsidian]='Obsidian OLED Theme'
    [resolution]='960x540 Game Resolution'
    [npu_auto]='NPU Autosuspend'
    [npu]='NPU Scaling'
    [health]='Battery & Sleep Monitor'
)
declare -A groups=([hostname]=Optional [wheel]=Optional [decky]=Optional [cssloader]=Optional [obsidian]=Optional [resolution]=Optional [npu_auto]=Optional [npu]=Experimental [health]=Debug)
if [[ $device_profile == xbox-ally-x ]]; then groups[lavd]=Optional; fi
declare -A installed remove refresh
fresh=1
[[ ! -d $history ]] || fresh=0
for fix in "${fixes[@]}"; do
    installed[$fix]=OFF
    device_supports_fix "$fix" || continue
    if [[ -f ${evidence[$fix]} || ( $fix == lavd && -f $units/$lavd_service ) ||
          ( $fix == npu && ( -f $npu_drop || -f $npu_config/scaling ) ) ||
          ( $fix == decky && ( -f $decky_binary || -f $decky_receipt ) ) ]]; then
        installed[$fix]=ON
        if [[ $fix != decky && $fix != cssloader && $fix != npu ]]; then fresh=0; fi
    fi
done
if cssloader_present && [[ ! -f $cssloader_receipt ]]; then installed[cssloader]=EXTERNAL; fi
led_sleep=firmware
if [[ -f $led_config/dark-sleep ]]; then led_sleep=dark; fi
decky_mode=$(decky_initial_mode)
if decky_external; then
    installed[decky]=EXTERNAL
    decky_description='Externally installed · kept on removal'
    if ! decky_service_present || { [[ ! -x $decky_binary ]] && ! systemctl is-active --quiet "$decky_unit"; }; then
        cssloader_blocker='Repair your external Decky Loader installation before using CSS Loader.'
        obsidian_blocker=$cssloader_blocker
        resolution_blocker='Repair your external Decky Loader installation before adding 960x540.'
        npu_blocker='Repair your external Decky Loader installation before using NPU Scaling.'
    fi
fi
for fix in "${fixes[@]}"; do
    state=${installed[$fix]}
    if [[ $state == EXTERNAL ]]; then state=ON; fi
    if (( fresh )) && [[ ${groups[$fix]:-Recommended} == Recommended ]]; then state=ON; fi
    if ! device_supports_fix "$fix"; then state=OFF; fi
    printf -v "${fix}_selected" '%s' "$state"
done
# An orphaned external plugin alone should not request a new loader.
if [[ ${installed[cssloader]} == EXTERNAL && ${installed[decky]} == OFF ]]; then cssloader_selected=OFF; fi
[[ $obsidian_selected != ON ]] || cssloader_selected=ON
if [[ $cssloader_selected == ON || $resolution_selected == ON || $npu_selected == ON ]]; then decky_selected=ON; fi
menu_focus=''
menu_message=''
while true; do
    menu_args=(--message "$menu_message" --focus "$menu_focus" --device-name "$device_name")
    for fix in "${fixes[@]}"; do
        device_supports_fix "$fix" || continue
        description="${fix}_description"
        selected_flag="${fix}_selected"
        group=${groups[$fix]:-Recommended}
        menu_args+=(--row "$fix" "${labels[$fix]}" "${!description}" "${!selected_flag}" "${installed[$fix]}" "$group")
    done
    menu_args+=(--decky-mode "$decky_mode" --led-sleep "$led_sleep")
    # A successful empty selection removes all installed fixes.
    selected=$(python3 "$project/scripts/select-fixes.py" "${menu_args[@]}" 3>&1 1>&2) || {
        menu_result=$?
        (( menu_result == 1 )) && exit 0
        exit "$menu_result"
    }

    for fix in "${fixes[@]}"; do
        printf -v "${fix}_selected" '%s' OFF
    done
    menu_message=
    menu_focus=
    while IFS= read -r fix; do
        [[ -n $fix ]] || continue
        case $fix in
            led-sleep-firmware|led-sleep-dark)
                led_sleep=${fix#led-sleep-}
                continue ;;
            decky-mode-external|decky-mode-once|decky-mode-stable|decky-mode-prerelease)
                decky_mode=${fix#decky-mode-}
                continue ;;
        esac
        [[ -n ${labels[$fix]:-} ]] || exit 1
        device_supports_fix "$fix" || { printf 'Unsupported fix for %s: %s\n' "$device_name" "$fix" >&2; exit 1; }
        printf -v "${fix}_selected" '%s' ON
        blocker="${fix}_blocker"
        if [[ -z $menu_message && -n ${!blocker} && ${installed[$fix]} == OFF ]]; then
            menu_focus=$fix
            menu_message=${!blocker}
        fi
    done <<< "$selected"
    if [[ $resolution_selected == ON && $decky_selected != ON ]]; then
        menu_focus=resolution
        menu_message='960x540 Game Resolution requires Decky Loader. Select both to apply.'
    fi
    if [[ $npu_selected == ON && $decky_selected != ON ]]; then
        menu_focus=npu
        menu_message='NPU Scaling requires Decky Loader. Select both to apply.'
    fi
    if [[ $obsidian_selected == ON && $cssloader_selected != ON ]]; then
        menu_focus=obsidian
        menu_message='Obsidian requires CSS Loader. Select both to apply.'
    fi
    if [[ $cssloader_selected == ON && $decky_selected != ON ]]; then
        menu_focus=cssloader
        menu_message='CSS Loader requires Decky Loader. Select both to apply.'
    fi
    if [[ $decky_selected == ON && $decky_mode != external && -n $decky_blocker ]]; then
        menu_focus=decky
        menu_message=$decky_blocker
    fi
    [[ -n $menu_message ]] || break
done

for fix in "${fixes[@]}"; do
    if ! device_supports_fix "$fix"; then
        refresh[$fix]=OFF
        remove[$fix]=OFF
        continue
    fi
    flag="${fix}_selected"
    blocker="${fix}_blocker"
    refresh[$fix]=${!flag}
    remove[$fix]=OFF
    if [[ ${installed[$fix]} == EXTERNAL ]]; then
        refresh[$fix]=OFF
    elif [[ ${installed[$fix]} == ON ]]; then
        if [[ ${!flag} == OFF ]]; then
            remove[$fix]=ON
        elif [[ -n ${!blocker} ]]; then
            refresh[$fix]=OFF
            printf 'Keeping %s. Refresh unavailable: %s\n' "${labels[$fix]}" "${!blocker}"
        fi
    fi
done

release_decky=OFF
if [[ $decky_selected == ON ]]; then
    if [[ $decky_mode == external ]]; then
        refresh[decky]=OFF
        if [[ -f $decky_receipt ]]; then release_decky=ON; fi
    elif [[ ${installed[decky]} == EXTERNAL ]]; then
        refresh[decky]=ON
    fi
fi

if [[ $release_decky == OFF && -d $history && " ${refresh[*]} ${remove[*]} " != *" ON "* ]]; then
    printf 'Selection already applied.\n'
    exit 0
fi

# Validate shared boot ownership before downloads or any installation.
if npu_boot_changes && [[ $npu_auto_selected == ON || $npu_selected == ON ]]; then
    check_npu_boot
fi

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
if [[ ${refresh[audio]} == ON ]]; then
    prepare_audio
fi
if [[ ${refresh[tdp]} == ON ]]; then
    prepare_tdp
fi
if [[ ${refresh[gyro]} == ON ]]; then
    prepare_gyro
fi
if [[ ${refresh[led]} == ON ]]; then
    prepare_led
fi

if [[ ${refresh[wheel]} == ON ]]; then
    prepare_wheel
fi

if [[ ${refresh[decky]} == ON ]]; then prepare_decky; fi
if [[ ${refresh[cssloader]} == ON ]]; then prepare_cssloader; fi
if [[ ${refresh[obsidian]} == ON ]]; then prepare_obsidian; fi
if [[ ${refresh[npu]} == ON ]]; then
    prepare_npu
fi

sudo -v
sudo -n install -d -m 0755 -- "$history"
if [[ ${refresh[audio]} == ON ]]; then
    install_audio
fi
native_services=()
if [[ ${refresh[tdp]} == ON ]]; then
    install_tdp
    native_services+=("$tdp_service" "$tdp_timer")
fi
if [[ ${refresh[battery]} == ON ]]; then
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
if [[ ${refresh[audio]} == ON ]]; then
    printf '\nAudio installed. Reboot to apply speaker routing.\n'
fi
if [[ ${refresh[tdp]} == ON ]]; then
    verify_steam_control "TDP Controls" get-tdp-limit
    printf '\nTDP Controls installed. Open Quick Access → Performance in Gaming Mode.\n'
fi
if [[ ${refresh[battery]} == ON ]]; then
    verify_steam_control "Battery Charging Limit" get-max-charge-level
    printf '\nBattery Charging Limit installed. Choose a percentage in Gaming Mode power settings.\n'
fi

if [[ ${refresh[gyro]} == ON || ${refresh[buttons]} == ON ]]; then
    install_input
fi

if [[ ${refresh[led]} == ON ]]; then
    install_led
fi
if [[ ${refresh[hostname]} == ON ]]; then
    install_hostname
fi

if [[ ${refresh[wheel]} == ON ]]; then
    install_wheel
fi

if [[ ${refresh[lavd]} == ON ]]; then
    install_lavd
fi

if [[ $release_decky == ON ]]; then
    sudo -n rm -f -- "$decky_receipt" "$history/decky-created-debug-flags"
    printf 'Decky Loader is now externally managed.\n'
fi
if [[ ${refresh[decky]} == ON ]]; then install_decky; fi
if [[ ${refresh[cssloader]} == ON && ! -f $cssloader_receipt ]]; then
    install_cssloader
    decky_reload=yes
fi
if [[ ${refresh[obsidian]} == ON ]]; then install_obsidian; fi
if [[ ${refresh[resolution]} == ON ]]; then install_resolution; fi
if [[ ${refresh[npu]} == ON ]]; then install_npu; fi
# Reconcile both flags once, even when switching from one to the other.
if npu_boot_changes; then configure_npu_boot; fi
if [[ ${refresh[health]} == ON ]]; then install_health; fi

# Complete new installations before removing any deselected fixes.
for fix in audio tdp battery led hostname wheel lavd npu resolution obsidian cssloader decky health; do
    if [[ ${remove[$fix]} == ON ]]; then
        "remove_$fix"
        printf 'Removed %s.\n' "${labels[$fix]}"
    fi
done
if [[ $decky_reload == yes && ${remove[decky]} != ON ]] && decky_service_present; then
    if [[ $resolution_selected == ON || $obsidian_selected == ON || $cssloader_selected == ON ]]; then
        sudo -n systemctl restart "$decky_unit"
    else
        sudo -n systemctl try-restart "$decky_unit"
    fi
fi
if [[ ${remove[gyro]} == ON || ${remove[buttons]} == ON ]]; then
    remove_input
fi
sudo -n systemctl daemon-reload
if [[ ${remove[battery]} == ON || ${remove[tdp]} == ON ]]; then
    sudo -n busctl --system call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus ReloadConfig
    systemctl --user restart steamos-manager.service
fi
printf 'Selection applied.\n'
