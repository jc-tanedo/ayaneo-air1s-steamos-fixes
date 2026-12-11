# AYANEO Air 1S fixes for SteamOS

| Fix | What it enables |
| --- | --- |
| **Audio** | Sound from the built-in speakers. Requires a one-time firmware download from AYANEO. |
| **TDP Controls** | Steam's native 5–20 W power-limit slider in Gaming Mode for the Ryzen 7 7840U model. |
| **Battery Charging Limit** | A maximum charge percentage you can set in Gaming Mode. |
| **Gyro Controls** | Motion aiming through Steam Input on the Ryzen 7 7840U model. |
| **Controller Buttons** | The AYANEO button opens Steam. The extra left and right top buttons appear as L4 and R4. |
| **Joystick Lights** | Color, brightness, and on/off in the stock Gaming Mode menu. Active charging takes priority with a red indicator. |
| **Hostname** | Optionally name the handheld `air1s` on the network and in the terminal prompt. |
| **Thrustmaster Wheels** | Optional USB racing wheel force feedback with `hid-tmff2`. |

Tested on the AYANEO Air 1S 7840U with SteamOS 3.9.8.

## Install

1. In **Desktop Mode**, open Konsole and clone this repo.

   ```bash
   git clone https://github.com/jc-tanedo/ayaneo-air1s-steamos-fixes.git
   cd ayaneo-air1s-steamos-fixes
   ```

2. If you're installing Audio, follow **Get the audio firmware** below. First-time driver and gyro backport builds need internet access.

3. Run `bash install.sh`. On a fresh install, the six **Recommended** hardware fixes start checked and both **Optional** items (Hostname and Thrustmaster Wheels) start unchecked. On later runs the installer checks the fixes it finds on your handheld, including those installed with an older version.

   Use **↑/↓** to move and **Enter** or **Space** to toggle a fix. **Tab** jumps to **Apply selection**. Activate it to install or refresh checked fixes and uninstall any installed fixes you unchecked. **Uninstall all** clears the checkboxes so you can review or edit the selection before applying. **Esc** cancels. Konsole asks for your SteamOS sudo password when you apply. If you need to set one, run `passwd` first.

4. Reboot if you installed Audio, then return to Gaming Mode. TDP is under **Quick Access → Performance → Thermal Power (TDP) Limit**. The battery charge limit is in power settings, and **Joystick Lights** is under **Settings → Customization**. The controller briefly reconnects when you install Gyro Controls or Controller Buttons.

<details>
<summary><strong>What gets removed?</strong></summary>

Uninstalling a fix removes its boot services, rebuild timers, update rules and project-owned files. Gyro Controls and Controller Buttons can be removed independently. Removing Battery Charging Limit releases a charging pause owned by the fix and clears its saved limit. Removing Joystick Lights clears its saved color and returns control to the handheld firmware.

Reboot after removing Audio to clear the running speaker route. The installer keeps your original firmware download and leaves pre-existing or untracked firmware under `/usr/lib/firmware/` in place. Removing Hostname restores the previous name if the current name is still `air1s`. Older installer versions did not save the previous name, so those installations use `steamdeck` as the fallback.

After you apply an empty selection, later runs start with every option unchecked.

</details>

<details>
<summary><strong>Get the audio firmware</strong></summary>

Download the official Windows driver ZIP and open it in Archive Manager. [Download AYANEO_AIR_1S.zip](https://ayaneo-1305909189.cos.accelerate.myqcloud.com/ayaneo_com/download/2024/AYANEO_AIR_1S.zip)

Extract this file and place it in the clone as `firmware/awinic_smartk_acf.bin`.

```text
AYANEO_AIR_1S/07_Audio/AW87XXX_Driver_X64_Windows_V8.0.1.10/Driver/Signed/awinic_smartk_acf.bin
```

If the ZIP is in Downloads, run this from the clone.

```bash
bsdtar -xOf "$HOME/Downloads/AYANEO_AIR_1S.zip" \
  'AYANEO_AIR_1S/07_Audio/AW87XXX_Driver_X64_Windows_V8.0.1.10/Driver/Signed/awinic_smartk_acf.bin' \
  > firmware/awinic_smartk_acf.bin
```

The installer verifies SHA-256 `d29703932b73a6588c131ea20d0f2d2cf76221018aa179984a758da2982dab15`. It can reuse a verified copy from an existing installation. Git ignores the locally extracted firmware.

</details>

<details>
<summary><strong>TDP Controls and SteamOS updates</strong></summary>

The TDP service publishes the `TdpLimit1` interface through SteamOS Manager and applies the requested limit using RyzenAdj and `ryzen_smu`. The range is 5–20 W on battery and on AC. If a game used a higher limit with an older version, reopen Gaming Mode after updating and adjust that game's profile within the new range.

On the tested handheld, measured APU draw under the same CPU workload followed the selected cap at both 8 W and 15 W.

Audio and TDP Controls cache modules by kernel version. After a SteamOS update, they reuse a matching cache entry or rebuild from Valve's signed headers and tools. A rebuild needs internet access and available headers for the new kernel. If the slider has yet to appear after a TDP rebuild, re-enter Gaming Mode to refresh Steam's controls.

</details>

<details>
<summary><strong>How Battery Charging Limit works</strong></summary>

Select a maximum charge level in Gaming Mode. Charging stays unrestricted until you pick a percentage. The service remembers your setting across reboots and SteamOS updates. Battery Charging Limit can be installed by itself and needs no firmware download or driver build.

While SteamOS is awake and the charger is plugged in, the service pauses charging at or above your target and resumes it when the battery drops two percentage points below it. The battery may charge past the target during sleep or shutdown. On the tested Air 1S, measured charging power dropped to zero when the limit took effect, even though the battery still reported `Charging`.

</details>

<details>
<summary><strong>Set up gyro aiming and the extra buttons</strong></summary>

Open a game in your Gaming Mode Library and select the **controller icon → Edit Layout**.

- Under **Gyro**, choose **Gyro to Mouse**. Its settings include **Gyro Precision Speed** for small shakes and **Trigger Press Mouse Dampening** for movement from pulling a trigger.
- Under **Buttons → Back Grips**, bind **L4** to the left extra top button and **R4** to the right one. The AYANEO button opens the Steam menu. You can check the buttons under **Steam → Settings → Controller → Test Device Inputs**.

Both fixes use SteamOS's existing InputPlumber setup and are tested on the Air 1S 7840U. The button fix applies the upstream key mapping when the stock profile still needs it. The gyro fix corrects how the built-in BMI260's motion data is reported to Steam.

On affected InputPlumber versions, the gyro installer builds the backport in a Podman container. The first build can take several minutes. The installed build is reused after reboots and updates that keep the same InputPlumber version. If an update installs a different supported version, a timer rebuilds the backport when the handheld can reach the build sources. InputPlumber 0.82.0 and later use the packaged gyro support directly. The controller stays available through stock InputPlumber while a rebuild is pending.

</details>

<details>
<summary><strong>Joystick Lights and charging</strong></summary>

Open **Steam → Settings → Customization → Joystick Lights** in Gaming Mode to set a solid color, brightness, or on/off for both rings. The rings turn red during active charging and return to your selected settings when charging pauses or stops, including at your charge limit.

The installer remembers your lighting settings across reboots. After a SteamOS update, it loads a matching driver or rebuilds from Valve's signed kernel headers when those headers are available. If the menu is missing after a rebuild, re-enter Gaming Mode to refresh it.

</details>

<details>
<summary><strong>Set up a Thrustmaster racing wheel</strong></summary>

1. Unplug the wheel. In the installer, check **Optional → Thrustmaster Wheels** and activate **Apply selection**. The first install downloads pinned driver sources and Valve’s signed build packages.
2. Reboot, then plug the wheel into the dock or handheld. In a game with wheel support, select the wheel and enable force feedback. If the game ignores wheel input, try disabling Steam Input for that game.
3. To remove the driver, uncheck **Thrustmaster Wheels**, apply and reboot.

Upstream supports the T300RS and T248 and lists several other models as experimental. The force-feedback module and both wheel initializers compiled against the tested Air 1S SteamOS kernel. Physical wheel operation on the handheld still needs verification. [Upstream compatibility and troubleshooting](https://github.com/Kimplul/hid-tmff2#readme)

After a SteamOS update, the rebuild timer restores the modules for the running kernel. A new kernel needs internet access and matching Valve headers. If the wheel was connected during recovery, reboot with it unplugged, then reconnect. Check recovery with `journalctl -u ayaneo-air1s-wheel-rebuild.service -b`.

</details>

<details>
<summary><strong>Restart Steam and the system hostname</strong></summary>

Turn on **Steam → Settings → System → Enable Developer Mode** to make **Restart Steam** available in the stock **Steam → Power** menu. Restart Steam reloads the client without rebooting SteamOS. [Valve's Developer Mode instructions](https://partner.steamgames.com/doc/steamhardware/loadgames)

Select **Hostname** in the installer to set the system name to `air1s` and preserve it across SteamOS updates. Open a new Konsole window to see the updated prompt. The previous name may remain in other devices' network caches until they refresh.

</details>

<details>
<summary><strong>System changes and troubleshooting</strong></summary>

| Fix | System changes |
| --- | --- |
| Audio | Installs the `snd-soc-aw87xxx` module when needed, adds `aw87xxx_acf_air1s.bin` to `/usr/lib/firmware/`, and sets the Realtek ALC269VB speaker pin `0x1a` to `0x90170110` at boot. The audio recovery files live in `/etc/ayaneo-air1s-audio/`. |
| TDP Controls | Builds RyzenAdj and `ryzen_smu`, installs the bridge in `/etc/ayaneo-air1s-tdp/`, and adds a SteamOS Manager remote, a system D-Bus policy, and systemd services for TDP control and rebuilding. |
| Battery Charging Limit | Installs the `BatteryChargeLimit1` bridge and saved setting under `/etc/ayaneo-air1s-battery/`, plus a SteamOS Manager remote, a system D-Bus policy, and `ayaneo-air1s-battery.service`. The service uses the existing `ayaneo_ec` driver's `charge_behaviour` control. |
| Gyro Controls and Controller Buttons | Installs the selected input fixes under `/etc/ayaneo-air1s-input/` and adds an InputPlumber service override. Gyro builds are cached by InputPlumber version and refreshed by `ayaneo-air1s-gyro-rebuild.timer`. The button profile is generated from the stock profile at service startup. An existing custom Air 1S profile takes precedence. |
| Joystick Lights | Installs the LED module, saved color and brightness, and rebuild tools under `/etc/ayaneo-air1s-led/`. Registers a Steam-compatible, three-channel LED device and starts a kernel rebuild timer. |
| Hostname | Updates `/etc/hostname` through systemd's `hostnamectl`. |
| Thrustmaster Wheels | Keeps pinned source and a per-kernel build cache in `/etc/ayaneo-air1s-wheel/`. Installs three modules in the kernel’s `updates/ayaneo-air1s-wheel/` directory, a wheel-specific hidraw access rule, module-loading rules, and a rebuild timer. The worker temporarily unlocks the OS image when needed and restores its read-only setting. |
| All fixes | Register their files for preservation under `/etc/atomic-update.conf.d/`. Audio and TDP Controls cache compiled modules by kernel under `/home/.steamos/`. Audio recovery restores read-only mode after updating the system image if it was enabled beforehand. |

View the current TDP range, TDP limit, and battery charge limit. A charge limit of `-1` means unrestricted charging.

```bash
steamosctl get-tdp-limit
steamosctl get-tdp-limit-min
steamosctl get-tdp-limit-max
steamosctl get-max-charge-level
```

Check the logs for the fix you selected.

```bash
sudo journalctl -b -u ayaneo-air1s-speaker-route.service -u ayaneo-air1s-speaker-repair.service
sudo journalctl -b -u ayaneo-air1s-tdp.service -u ayaneo-air1s-tdp-rebuild.service
sudo journalctl -b -u ayaneo-air1s-battery.service
sudo journalctl -b -u inputplumber.service -u ayaneo-air1s-gyro-rebuild.service
sudo journalctl -b -u ayaneo-air1s-led.service -u ayaneo-air1s-led-rebuild.service
```

</details>

## Credits

<details>
<summary><strong>Upstream projects, tools, and licenses</strong></summary>

- **Audio** uses Awinic's AW87xxx driver as carried by ChimeraOS and OpenGamingCollective, including the Air 1S Realtek pin fix. The upstream discussion credits the original contributors and the Air 1S hardware test. [OpenGamingCollective audio patch](https://github.com/OpenGamingCollective/linux/pull/102) · [Driver provenance](driver/UPSTREAM.md) · [Linux HD Audio documentation](https://docs.kernel.org/sound/hd-audio/notes.html)
- **Firmware** comes from AYANEO's Windows driver package. The Handheld Daemon community documented the device-specific firmware and checksum. [AYANEO driver guidance](https://ayaneo.com/article/821) · [Handheld Daemon firmware notes](https://github.com/hhd-dev/hwfirm)
- **TDP** uses FlyGoat's RyzenAdj and the Ryzen SMU kernel driver started by Leonardo Gates and maintained in the `amkillam` fork. [RyzenAdj v0.19.0](https://github.com/FlyGoat/RyzenAdj/releases/tag/v0.19.0) · [Ryzen SMU source revision](tdp/driver/UPSTREAM) · [Ryzen SMU license](tdp/driver/LICENSE)
- **Battery Charging Limit** uses the charge control provided by Antheas Kapenekakis's `ayaneo_ec` Linux driver and the Linux power supply interface for charge and power readings. [AYANEO EC driver](https://github.com/torvalds/linux/blob/master/drivers/platform/x86/ayaneo-ec.c) · [Linux power supply interface](https://github.com/torvalds/linux/blob/master/Documentation/ABI/testing/sysfs-class-power)
- **Gyro Controls and Controller Buttons** build on ShadowBlip's InputPlumber. The gyro backport follows its Steam Deck HID motion conversions and SDL's report layout. The button fix follows bl1nk's Air 1S key mapping. [InputPlumber](https://github.com/ShadowBlip/InputPlumber) · [Upstream motion conversion](https://github.com/ShadowBlip/InputPlumber/commit/8a47f61) · [Air 1S button mapping](https://github.com/ShadowBlip/InputPlumber/pull/637) · [SDL's Steam Deck motion decoding](https://github.com/libsdl-org/SDL/blob/main/src/joystick/hidapi/SDL_hidapi_steamdeck.c) · [Valve's Steam Input guide](https://store.steampowered.com/news/group/45479024/view/508485755865138098)
- **Joystick Lights** builds on Tiago Silva's `ayaneo-leds` driver and ShadowBlip's `ayaneo-platform` LED protocol work. The stock menu integration follows the compatibility work documented by kndclark and the Legion Go S LED interface. [Driver provenance](led/driver/UPSTREAM.md) · [SteamOS compatibility report](https://github.com/ValveSoftware/SteamOS/issues/2371) · [Kernel LED interface](https://mjmwired.net/kernel/Documentation/ABI/testing/sysfs-driver-hid-lenovo-go-s)
- **SteamOS integration** uses Valve's SteamOS Manager and signed packages, Python's dbus-next for the TDP and battery bridges, and systemd for boot and recovery. [SteamOS Manager extension documentation](https://github.com/OpenGamingCollective/steamos-manager#interoperability) · [Valve's update preservation notes](https://store.steampowered.com/news/app/1675200/view/4676514574283544994) · [dbus-next](https://github.com/altdesktop/python-dbus-next) · [systemd](https://systemd.io/)
- **Thrustmaster Wheels** uses Kimplul and contributors’ force-feedback driver, its HID and USB wheel initializers, and its Steam Deck hidraw access rules. [Pinned hid-tmff2 source](https://github.com/Kimplul/hid-tmff2/tree/de19c2c3a18e9d1d3dc4e89eae13d8413e3353d2) · [Pinned hid-tminit source](https://github.com/Kimplul/hid-tminit/tree/8c4547288a6c182ed4ff131e36f710f11a76c4a9)
- **Installer and verification** use Python curses for the checklist, pacman and GnuPG for package selection and signatures, and Linux's AMDGPU sensor to check power draw. Podman and the official Rust image provide the build environment for the InputPlumber backport. [Python curses](https://docs.python.org/3/library/curses.html) · [pacman](https://archlinux.org/pacman/) · [GnuPG](https://gnupg.org/) · [AMDGPU sensor documentation](https://docs.kernel.org/gpu/amdgpu/thermal.html) · [Podman](https://podman.io/) · [Official Rust container image](https://hub.docker.com/_/rust)

The project scripts use [GPL version 2](LICENSE). The vendored drivers retain their upstream notices. RyzenAdj is downloaded from its pinned upstream release and built locally under its upstream license. The InputPlumber source and gyro patch use [InputPlumber's GPL-3.0-or-later license](https://github.com/ShadowBlip/InputPlumber/blob/v0.78.0/LICENSE).

</details>
