#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail

project=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
firmware="$project/firmware/awinic_smartk_acf.bin"
firmware_sha256=d29703932b73a6588c131ea20d0f2d2cf76221018aa179984a758da2982dab15
config=/etc/ayaneo-air1s-audio
device=/sys/bus/i2c/devices/i2c-AWDZ8830:00
kernel=$(uname -r)
cache="/home/.steamos/ayaneo-air1s-audio/$kernel"
route=ayaneo-air1s-speaker-route.service
repair=ayaneo-air1s-speaker-repair.service
timer=ayaneo-air1s-speaker-repair.timer
keep=60-ayaneo-air1s-audio.conf
module_name=snd-soc-aw87xxx.ko

if (( EUID == 0 )); then
    printf 'Run bash install.sh from your normal SteamOS Konsole session.\n' >&2
    exit 1
fi

if [[ $(cat /sys/class/dmi/id/sys_vendor) != AYANEO ||
      $(cat /sys/class/dmi/id/product_name) != 'AIR 1S' ||
      ! -r $device/modalias ]] || ! command -v steamos-readonly >/dev/null; then
    printf 'This installer requires SteamOS on an AYANEO Air 1S with the AWDZ8830 amplifier.\n' >&2
    exit 1
fi

if [[ ! -f $firmware ]]; then
    printf 'Missing firmware. Copy awinic_smartk_acf.bin from the AYANEO driver ZIP to %s.\n' "$firmware" >&2
    printf 'See README.md for the download and extraction path.\n' >&2
    exit 1
fi
if ! printf '%s  %s\n' "$firmware_sha256" "$firmware" | sha256sum --check --status; then
    printf 'The firmware checksum differs from the verified AIR 1S file. Check the source path in README.md.\n' >&2
    exit 1
fi

matching_module() {
    local version
    [[ -r $1 ]] || return 1
    version=$(modinfo -F vermagic "$1") || return 1
    [[ ${version%% *} == "$kernel" ]]
}

module=
alias=$(cat "$device/modalias")
if [[ ! -L $device/driver ]] &&
   ! modprobe --resolve-alias "$alias" >/dev/null 2>&1 &&
   ! matching_module "$cache/$module_name"; then
    work=$(mktemp -d)
    trap 'rm -rf -- "$work"' EXIT
    module="$work/$module_name"
    printf 'Building the speaker driver for %s.\n' "$kernel"
    bash "$project/scripts/build-module" "$module" "$project/driver"
fi

sudo -v
sudo -n install -d -m 0755 -- "$config/driver"
sudo -n install -m 0755 -- "$project/scripts/restore-audio" "$project/scripts/build-module" "$config/"
sudo -n install -m 0644 -- "$firmware" "$config/aw87xxx_acf_air1s.bin"
sudo -n install -m 0644 -- "$project/driver/"* "$config/driver/"
if [[ -n $module ]]; then
    sudo -n install -d -m 0755 -- "$cache"
    sudo -n install -m 0644 -- "$module" "$cache/$module_name"
fi
sudo -n install -m 0644 -- "$project/systemd/$route" "$project/systemd/$repair" "$project/systemd/$timer" /etc/systemd/system/
sudo -n install -m 0644 -- "$project/config/$keep" "/etc/atomic-update.conf.d/$keep"

sudo -n systemd-analyze verify "/etc/systemd/system/$route" "/etc/systemd/system/$repair" "/etc/systemd/system/$timer"
sudo -n systemctl daemon-reload
sudo -n systemctl enable "$route" "$timer"
sudo -n systemctl start "$repair"
sudo -n systemctl start "$timer"
printf '\nAir 1S speaker support is installed. Reboot SteamOS to apply the speaker routing.\n'
