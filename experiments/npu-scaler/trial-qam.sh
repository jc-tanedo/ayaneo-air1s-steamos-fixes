#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
[[ $(id -un) == deck && $(< /sys/class/dmi/id/product_name) == "AIR 1S" ]] || {
    echo "Run as deck on the Air 1S. The installer will prompt for sudo." >&2
    exit 1
}
slot=/run/air1s-npu-trial/$(id -u)
drop=/run/systemd/user/gamescope-session.service.d/85-air1s-npu-trial.conf
plugin=$HOME/homebrew/plugins/air1s-npu-scaler
unit=air1s-npu-trial-worker.service
marker=.air1s-npu-trial
if [[ -L $plugin || ( -e $plugin && ! -f $plugin/$marker ) ]]; then
    echo "A different installation occupies $plugin. Leaving it in place." >&2
    exit 1
fi
managed_slot="$HOME/.local/share/ayaneo-air1s-npu-scaler/session"
managed_drop="$HOME/.config/systemd/user/gamescope-session.service.d/99-ayaneo-air1s-npu.conf"

# A previous per-boot trial can also own a higher-priority user drop-in.
# Retire that override only when its complete contents match our launcher.
clear_direct_trial() {
    local direct="$XDG_RUNTIME_DIR/systemd/user/gamescope-session.service.d/95-air1s-direct-session.conf"
    if [[ -f $direct ]] && cmp -s "$direct" <(printf '%s\n' '[Service]' \
        "Environment=\"PATH=$XDG_RUNTIME_DIR/air1s-direct-session/bin:/usr/local/bin:/usr/bin\""); then
        rm -f -- "$direct"
    fi
}
stage=no
if [[ ${1:-} == --stage ]]; then
    # The next boot supplies IOMMU and direct commands. The session launcher
    # still requires both the boot option and a working worker before use.
    stage=yes
    shift
    set -- --install "$@"
fi
case "${1:-enable}" in
    --update-picker)
        if [[ ! -f $plugin/$marker || ! -s decky/dist/index.js ]] || ! cmp -s decky/main.py "$plugin/main.py"; then
            echo "Install the matching scaler trial with bash trial-qam.sh first." >&2
            exit 1
        fi
        sudo -v
        display=$(sed -nE 's/^DISPLAY=(:[0-9]+)$/\1/p' "${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/gamescope-environment" 2>/dev/null || true)
        mode=
        if [[ -n $display ]]; then
            mode=$(xprop -display "$display" -root GAMESCOPE_AIR1S_NPU_SELECTED 2>/dev/null || true)
        fi
        sudo install -m 0644 decky/dist/index.js "$plugin/dist/index.js.new"
        sudo mv -fT -- "$plugin/dist/index.js.new" "$plugin/dist/index.js"
        sudo systemctl restart plugin_loader.service
        # Decky may clear the selection when unloading the previous frontend.
        if [[ $mode =~ ^GAMESCOPE_AIR1S_NPU_SELECTED\(CARDINAL\)\ =\ ([12])$ ]]; then
            saved=${BASH_REMATCH[1]}
            if [[ $(xprop -display "$display" -root GAMESCOPE_AIR1S_NPU_SELECTED 2>/dev/null) == 'GAMESCOPE_AIR1S_NPU_SELECTED(CARDINAL) = 0' ]]; then
                xprop -display "$display" -root -f GAMESCOPE_AIR1S_NPU_SELECTED 32c -set GAMESCOPE_AIR1S_NPU_SELECTED "$saved"
            fi
        fi
        echo "Open Quick Access > Decky > Air 1S NPU Scaler and move the slider left or right."
        exit 0 ;;
    --restore|--uninstall)
        if [[ $1 == --restore && -f $managed_drop ]]; then
            echo "Uncheck NPU Scaling in install.sh to remove the managed installation." >&2
            exit 1
        fi
        sudo -v
        if [[ $1 == --uninstall ]]; then
            rm -f -- "$managed_drop" "$XDG_RUNTIME_DIR/ayaneo-air1s-npu-direct"
            clear_direct_trial
        fi
        sudo rm -f -- "$drop" "$slot/bin/gamescope" "$slot/bundle" "$slot/libexec/gamescope"
        if [[ -f $plugin/$marker ]]; then
            sudo rm -r --one-file-system -- "$plugin"
            if [[ ${2:-} != --keep-loader-running ]] && systemctl is-active --quiet plugin_loader.service; then
                sudo systemctl restart plugin_loader.service
            fi
        fi
        systemctl --user daemon-reload
        if systemctl --user is-active --quiet "$unit"; then systemctl --user stop "$unit"; fi
        echo "Restored stock session startup. Re-enter Gaming Mode to use stock Gamescope."
        exit 0 ;;
    --install)
        [[ $# == 2 ]] || { echo "Supply the prepared NPU bundle directory." >&2; exit 2; }
        cd -- "$2"
        slot=$managed_slot
        drop=$managed_drop
        if [[ $stage == yes ]]; then
            rm -f -- "$XDG_RUNTIME_DIR/ayaneo-air1s-npu-direct"
        else
            # The installer verified the root-only live driver option for this boot.
            touch "$XDG_RUNTIME_DIR/ayaneo-air1s-npu-direct"
        fi
        ;;
    enable)
        [[ ! -f $managed_drop ]] || { echo "Manage this NPU installation with install.sh." >&2; exit 1; }
        ;;
    *) echo "Usage: $0 [--update-picker|--restore]" >&2; exit 2 ;;
esac
[[ $(pacman -Q gamescope) == "gamescope 3.16.30.2-2" ]] || {
    echo "This compositor was built for SteamOS gamescope 3.16.30.2-2." >&2
    exit 1
}
[[ -d $HOME/homebrew/plugins ]] && systemctl is-active --quiet plugin_loader.service || {
    echo "Start Decky Loader on this device first." >&2
    exit 1
}
for file in gamescope-npu session-gamescope npu-worker.py frame-trial.py air1s_buffers.so start-worker.sh fast.xclbin fast.insts fsr.xclbin fsr.insts \
            decky/{plugin.json,package.json,main.py,dist/index.js}; do
    [[ -s $file ]] || { echo "Missing $PWD/$file" >&2; exit 1; }
done
./gamescope-npu --help 2>&1 | grep 'npu-fsr' >/dev/null
sudo -v
if [[ ${1:-enable} == --install && -f $drop && -f $plugin/$marker &&
      -f $slot/bundle && $(<"$slot/bundle") == "$PWD" ]] &&
   cmp -s session-gamescope "$slot/bin/gamescope" && cmp -s gamescope-npu "$slot/libexec/gamescope" &&
   cmp -s decky/dist/index.js "$plugin/dist/index.js" && cmp -s decky/main.py "$plugin/main.py" &&
   cmp -s decky/package.json "$plugin/package.json" && cmp -s decky/plugin.json "$plugin/plugin.json"; then
    echo "NPU Scaling is installed. Reboot after changing NPU options."
    exit 0
fi

if systemctl --user is-active --quiet "$unit"; then systemctl --user stop "$unit"; fi
if [[ $stage == no ]]; then
    ./start-worker.sh
    for ((n=0; n<50; n++)); do
        [[ -S $XDG_RUNTIME_DIR/air1s-npu-trial/scaler.sock ]] && break
        sleep .1
    done
    [[ -S $XDG_RUNTIME_DIR/air1s-npu-trial/scaler.sock ]] || {
        journalctl --user -u "$unit" -n 12 --no-pager >&2
        exit 1
    }
fi
slot_privilege=(sudo)
path_setting='Environment="PATH=/run/air1s-npu-trial/%U/bin:/usr/local/bin:/usr/bin"'
if [[ ${1:-enable} == --install ]]; then
    slot_privilege=()
    path_setting='Environment="PATH=%h/.local/share/ayaneo-air1s-npu-scaler/session/bin:/usr/local/bin:/usr/bin"'
fi
"${slot_privilege[@]}" install -D -m 0755 gamescope-npu "$slot/libexec/gamescope.next"
"${slot_privilege[@]}" install -D -m 0755 session-gamescope "$slot/bin/gamescope.next"
"${slot_privilege[@]}" mv -fT -- "$slot/libexec/gamescope.next" "$slot/libexec/gamescope"
"${slot_privilege[@]}" mv -fT -- "$slot/bin/gamescope.next" "$slot/bin/gamescope"
printf '%s\n' "$PWD" | "${slot_privilege[@]}" install -m 0644 /dev/stdin "$slot/bundle"
sudo install -d -m 0755 "$plugin/dist"
sudo install -m 0644 /dev/null "$plugin/$marker"
sudo install -m 0644 decky/{plugin.json,package.json,main.py} "$plugin/"
sudo install -m 0644 decky/dist/index.js "$plugin/dist/"
printf '%s\n' '[Service]' "$path_setting" | "${slot_privilege[@]}" install -D -m 0644 /dev/stdin "$drop"
if [[ ${1:-enable} == --install ]]; then clear_direct_trial; fi
systemctl --user daemon-reload
sudo systemctl restart plugin_loader.service
if [[ $stage == yes ]]; then
    echo 'NPU Scaling staged. Reboot before opening the Decky scaler.'
else
    echo "Select Return to Gaming Mode, then Quick Access > Decky > Air 1S NPU Scaler."
fi
echo "Use a 1280x720 SDR game on the 1920x1080 display and choose FSR 1 (NPU-assisted) or NPU Nearest."
if [[ ${1:-enable} == --install ]]; then
    echo "Uncheck NPU Scaling in install.sh to restore stock session startup."
else
    echo "Reboot for stock Gamescope, or run this script with --restore to also remove the plugin."
fi
