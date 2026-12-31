<h1 align="center">Handheld SteamOS Fixes · AYANEO Air 1S &amp; Xbox Ally X</h1>
<p align="center">Device-specific fixes and optional Gaming Mode tools.</p>
<p align="center"><strong>AYANEO Air 1S: tested fixes · ROG Xbox Ally X: experimental shared-feature support</strong></p>

## Device support

**Xbox Ally X support is experimental.** Device detection and the read-only
feature list were verified on an RC73XA running SteamOS 3.10.3. The shared
installers are enabled for testing; this does not mean their installation,
kernel-update recovery or physical wheel operation has been validated on this
device. The original hardware fixes were tested on a Ryzen 7 7840U Air 1S with
SteamOS 3.9.x, as documented in their sections below.

The installer detects the device and offers only its applicable options. Xbox
Ally X support is an initial installer profile for the observed ASUS DMI model
`ROG Xbox Ally X RC73XA_RC73XA`; it does not enable the original ROG Ally X or
other ASUS models. Driver installation on the Xbox Ally X still needs validation.

### Available to test on the Xbox Ally X

| Option | Support and limits |
| --- | --- |
| **Thrustmaster Wheels** | Reuses the pinned `hid-tmff2` driver sources, matching-kernel builds and rebuild timer. It is a USB wheel driver rather than an AIR 1S hardware fix. Existing independent module installations block replacement. Building on the Ally kernel and testing force feedback with a physical wheel remain unverified. |
| **Decky Loader** | Existing external installations are detected. Leave **Keep external** selected to retain their current management. Selecting a managed mode explicitly hands updates and removal to this installer. |
| **CSS Loader / Obsidian theme** | Optional Decky theme support. External CSS Loader ownership is preserved. Obsidian is a visual preference and does not require an OLED panel; its Steam UI rules may need updates for newer clients. |
| **960×540 Game Resolution** | Adds a resolution-menu choice for 2× integer scaling on the Ally's 1920×1080 panel. Requires Decky; does not enable scaling or change game resolutions automatically. Its panel is titled **540p Resolution**; the historical **Air 1S 540p** plugin identity is retained for updates and removal. |
| **LAVD CPU Scheduler** | Optional rather than recommended by default. The inspected Ally already runs LAVD 1.1.4 with `--pinned-slice-us 500 --dd-max-wait-us 0`. Its independently managed `scx.service` blocks the installer's `--autopilot` override. Leave the existing setup in place. |
| **Battery & Sleep Monitor** | Optional local diagnostics using battery, kernel and session information. Does not change charging or suspend policy. AIR 1S-specific sensor values can be absent on ASUS hardware. |

### Excluded on the Xbox Ally X

| AIR 1S option | Why it is not offered |
| --- | --- |
| **Audio** | Targets the AIR 1S Awinic amplifier, Realtek routing and AYANEO firmware, not the Ally's audio hardware. No AYANEO firmware download is needed on the Ally. |
| **TDP Controls** | The driver and bridge target the Ryzen 7 7840U with AIR 1S limits. They must not be reused for the AI Z2 Extreme. The queried SteamOS TDP interface was unavailable on the inspected Ally; adding an ASUS backend is separate work. |
| **Battery Charging Limit** | The AIR 1S service emulates a limit using charge inhibition. The inspected Ally already exposes a native charge threshold, set to 90%, so the service is unnecessary. |
| **Gyro Controls / Controller Buttons** | Applies AIR 1S InputPlumber backports and device mappings. These do not describe the ASUS controller. |
| **Joystick Lights** | Uses the AYANEO controller/lighting driver and firmware behavior. It is not an ASUS lighting backend. |
| **Hostname** | This option sets the name to `air1s`. The Ally's existing hostname is retained. |
| **NPU Autosuspend / NPU Scaling** | Phoenix-specific boot handling and compiled workloads are not portable to Strix by removing a device guard. Support is deferred; details below. |

On the Xbox Ally X, optional tweaks start unchecked unless detected as installed.
Existing external Decky/CSS Loader installations keep their existing ownership
rules. The project retains its historical `ayaneo-air1s-*` service paths and plugin
names for shared tweaks; those names are installation identifiers, not device detection.

For a read-only list that works over SSH without opening the menu:

```bash
bash install.sh --list-fixes
```

**NPU scaling is not portable just by allowing the new device.** The existing
scaler builds Phoenix `NPU1Col1`/`NPU1Col3` workloads for PCI `1022:1502` and patches
Gamescope `3.16.30.2-2`. The inspected Xbox Ally X has a Strix-family NPU
(`1022:17f0`) and Gamescope `3.17.2-1`; its driver was not bound during inspection.
A port needs Strix-compatible workloads, runtime/driver validation, a matching
Gamescope patch, and frame-correctness and pacing tests. The Phoenix boot helper
keeps its AIR 1S guard. Do not copy its IOMMU or direct-command workarounds to ASUS.
This experiment implements nearest-neighbor and NPU-assisted **FSR 1** scaling;
it does not accelerate FSR 4.1.2 Lite, MAKO or Lossless Scaling.

Run the device-selection tests with `python3 scripts/test_device_profile.py`.

### Running on the Xbox Ally X

Use the same repository and installer; no device override flag is needed:

```bash
git clone https://github.com/jc-tanedo/ayaneo-air1s-steamos-fixes.git
cd ayaneo-air1s-steamos-fixes
bash install.sh --list-fixes
bash install.sh
```

The interactive menu requires a terminal. Run it in Konsole, or from another
computer using `ssh -t xax 'cd ~/ayaneo-air1s-steamos-fixes && bash install.sh'`.
Run as the regular SteamOS user; Apply requests sudo when needed. Review the
selection before applying. For a wheel-driver test, unplug the wheel first and
reboot with it unplugged before reconnecting it. Consult the Thrustmaster section
below for model compatibility and recovery logs.

## Contents

[Device support](#device-support) · [Install](#install) · [Gaming Mode controls](#gaming-mode-controls) · [Optional and experimental fixes](#optional-and-experimental-fixes) · [Debug monitor](#debug-monitor) · [Updates and removal](#updates-and-removal) · [Troubleshooting](#troubleshooting) · [Credits](#credits)

## Install

**1. Open Konsole in Desktop Mode** and clone the repository.

```bash
git clone https://github.com/jc-tanedo/ayaneo-air1s-steamos-fixes.git
cd ayaneo-air1s-steamos-fixes
```

**2. AIR 1S only: get the firmware if you want speaker audio.** Skip this step on the Xbox Ally X. The installer can reuse a verified copy already on your Air 1S. For a fresh install, extract the file from AYANEO’s driver package before continuing.

<details>
<summary><strong>Audio firmware download and extraction</strong></summary>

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

The installer verifies SHA-256 `d29703932b73a6588c131ea20d0f2d2cf76221018aa179984a758da2982dab15`. Git ignores the locally extracted firmware.

</details>

**3. Run the installer** as your usual SteamOS user. First-time driver and gyro backport builds need internet access. Have your sudo password ready for Apply. You can set one in Konsole with `passwd`.

```bash
bash install.sh
```

Each focused fix shows its description and keyboard controls. **Joystick Lights** and **Decky Loader** show their current mode beside the name, or underneath it in narrow windows. With the fix checked, use <kbd>←</kbd> / <kbd>→</kbd> to change its mode.

Use <kbd>↑</kbd> / <kbd>↓</kbd> to move, <kbd>Enter</kbd> or <kbd>Space</kbd> to toggle, and <kbd>Tab</kbd> to reach **Apply selection**. <kbd>Esc</kbd> cancels.

> [!IMPORTANT]
> Review the checkboxes before applying. On a fresh AIR 1S install, the seven **Recommended** fixes start checked. The Xbox Ally X has no preselected new tweaks. Later runs preselect detected fixes. Apply installs or refreshes checked fixes and removes previously installed, utility-managed fixes you uncheck.

**4. Return to Gaming Mode.** Reboot first if you installed Audio or changed either NPU option. The controller briefly reconnects when Gyro Controls or Controller Buttons are installed.

## Gaming Mode controls

These are the seven **Recommended** fixes for the **AYANEO Air 1S**. The Xbox Ally X uses the experimental selection described under [Device support](#device-support).

| Fix | Where to use it |
| --- | --- |
| **Audio** | Play a game through the built-in speakers after reboot. |
| **TDP Controls** | **Quick Access → Performance → Thermal Power (TDP) Limit** sets the APU limit from 5 to 20 W on battery or AC. |
| **Battery Charging Limit** | **Settings → Power** sets the maximum charge percentage. |
| **Gyro Controls** | Open a game’s **controller icon → Edit Layout → Gyro** and select **Gyro to Mouse**. |
| **Controller Buttons** | The AYANEO button opens Steam. Map the extra left and right top buttons as **L4** and **R4** under **Edit Layout → Buttons → Back Grips**. |
| **Joystick Lights** | **Settings → Customization → Joystick Lights** sets ring color and brightness. Active charging turns both rings red. |
| **LAVD CPU Scheduler** | Uses SteamOS’s native scheduler selection to run `scx_lavd` in autopilot mode. |

<details>
<summary><strong>Battery charging thresholds during use and sleep</strong></summary>

Select a maximum charge level in Gaming Mode. Charging stays unrestricted until you pick a percentage. The service remembers your setting across reboots and SteamOS updates. Battery Charging Limit can be installed by itself and needs no firmware download or driver build.

While SteamOS is awake and the charger is plugged in, the service pauses charging at or above your target and resumes it when the battery drops two percentage points below it. The battery may charge past the target during sleep or shutdown. On the tested Air 1S, measured charging power dropped to zero when the limit took effect, even though the battery still reported `Charging`.

</details>

<details>
<summary><strong>Gyro filtering, trigger dampening and button testing</strong></summary>

Open a game in your Gaming Mode Library and select the **controller icon → Edit Layout**.

- Under **Gyro**, choose **Gyro to Mouse**. Its settings include **Gyro Precision Speed** for small shakes and **Trigger Press Mouse Dampening** for movement from pulling a trigger.
- Under **Buttons → Back Grips**, bind **L4** to the left extra top button and **R4** to the right one. The AYANEO button opens the Steam menu. You can check the buttons under **Steam → Settings → Controller → Test Device Inputs**.

Both fixes use SteamOS's existing InputPlumber setup and are tested on the Air 1S 7840U. The button fix applies the upstream key mapping when the stock profile still needs it. The gyro fix corrects how the built-in BMI260's motion data is reported to Steam.

On affected InputPlumber versions, the gyro installer builds the backport in a Podman container. The first build can take several minutes. The installed build is reused after reboots and updates that keep the same InputPlumber version. If an update installs a different supported version, a timer rebuilds the backport when the handheld can reach the build sources. InputPlumber 0.82.0 and later use the packaged gyro support directly. The controller stays available through stock InputPlumber while a rebuild is pending.

</details>

<details>
<summary><strong>Joystick lighting during charging, sleep and after reboot</strong></summary>

Open **Steam → Settings → Customization → Joystick Lights** in Gaming Mode to set a solid color, brightness, or on/off for both rings. While awake, the rings turn red during active charging and return to your selected settings when charging pauses or stops, including at your charge limit.

To change sleep behavior, leave **Joystick Lights** checked in the installer, highlight it, press <kbd>←</kbd> or <kbd>→</kbd>, then choose **Apply selection**. Later runs show your saved choice.

| Sleep lights | When the Air 1S is asleep |
| --- | --- |
| **Firmware** (default) | The rings breathe on battery and turn red when charging. |
| **Dark when Off** | If Joystick Lights is **Off** in Gaming Mode and you go to sleep unplugged, both rings stay dark until wake, even if you plug in. Going to sleep already plugged in or with the lights enabled uses the firmware behavior. |

The installer remembers your lighting settings across reboots. After a SteamOS update, it loads a matching driver or rebuilds from Valve's signed kernel headers when those headers are available. If the menu is missing after a rebuild, re-enter Gaming Mode to refresh it.

</details>

<details>
<summary><strong>Enable LAVD and verify the active scheduler</strong></summary>

Check **Recommended → LAVD CPU Scheduler** and apply. The installer migrates its earlier standalone service to SteamOS Manager’s native scheduler selector, enables the packaged `scx.service` at boot and supplies `--autopilot` in a service drop-in. An independently managed scheduler is preserved. Check the selection with `steamosctl get-cpu-scheduler` and the attached scheduler with `cat /sys/kernel/sched_ext/root/ops`. Unchecking LAVD removes the managed override and returns to stock scheduling.

</details>

## Optional and experimental fixes

These start unchecked on a fresh install. The installer detects existing Decky and CSS Loader installations, the Air 1S scaler plugin and its own 540p plugin.

| Installer option | What it adds |
| --- | --- |
| **Hostname** | Names the handheld `air1s` on the network and in Konsole. |
| **Thrustmaster Wheels** | USB racing wheel force feedback through `hid-tmff2`. |
| **Decky Loader** | Adds the Decky plugin menu to Quick Access. |
| **CSS Loader** | Adds the Decky plugin for Gaming Mode themes. Requires Decky Loader. |
| **Obsidian OLED Theme** | Sets Home, Recent Games, Library, Settings, and Quick Access backgrounds to black. Selects both CSS Loader and Decky Loader. |
| **960x540 Game Resolution** | Adds 960×540 to both Maximum Game Resolution menus for exact 2× scaling on the 1080p screen. Requires Decky Loader. |
| **NPU Autosuspend** | Lets the Phoenix NPU sleep between workloads. Works on its own or alongside NPU Scaling. Reboot after applying. |
| **NPU Scaling** · Experimental | Adds Nearest and NPU-assisted FSR 1 for 720p SDR games. Currently offers little practical benefit over stock GPU scaling. Requires Decky Loader and a reboot. |

<details>
<summary><strong>Set the hostname or show Restart Steam in the Power menu</strong></summary>

Turn on **Steam → Settings → System → Enable Developer Mode** to make **Restart Steam** available in the stock **Steam → Power** menu. Restart Steam reloads the client without rebooting SteamOS. [Valve's Developer Mode instructions](https://partner.steamgames.com/doc/steamhardware/loadgames)

Select **Hostname** in the installer to set the system name to `air1s` and preserve it across SteamOS updates. Open a new Konsole window to see the updated prompt. The previous name may remain in other devices' network caches until they refresh.

</details>

<details>
<summary><strong>Connect, configure or remove a Thrustmaster wheel</strong></summary>

1. Unplug the wheel. In the installer, check **Optional → Thrustmaster Wheels** and activate **Apply selection**. The first install downloads pinned driver sources and Valve’s signed build packages.
2. Reboot, then plug the wheel into the dock or handheld. In a game with wheel support, select the wheel and enable force feedback. If the game ignores wheel input, try disabling Steam Input for that game.
3. To remove the driver, uncheck **Thrustmaster Wheels**, apply and reboot.

Upstream supports the T300RS and T248 and lists several other models as experimental. The force-feedback module and both wheel initializers compiled against the tested Air 1S SteamOS kernel. Physical wheel operation on the handheld still needs verification. [Upstream compatibility and troubleshooting](https://github.com/Kimplul/hid-tmff2#readme)

After a SteamOS update, the rebuild timer restores the modules for the running kernel. A new kernel needs internet access and matching Valve headers. If the wheel was connected during recovery, reboot with it unplugged, then reconnect. Check recovery with `journalctl -u ayaneo-air1s-wheel-rebuild.service -b`.

</details>

<details>
<summary><strong>Install or remove the Obsidian OLED theme</strong></summary>

Select **Optional → Obsidian OLED Theme** and apply. On a fresh install, this also installs CSS Loader 2.1.3 from the Decky Plugin Store and Obsidian v4.2 from DeckThemes. The installer verifies both downloads. Existing CSS Loader installations and Obsidian v4.2 themes can be reused.

In Gaming Mode, open **Quick Access → Decky → CSS Loader → Obsidian**. Apply enables the theme and sets **Main Color** and **Recent Games Background** to **Black**. The standard layout's decorative backdrop is black; Steam's **Big Art** layout keeps its hero artwork visible and uses normal blending so the black backdrop does not blank the image. Big Art's hero image uses 50% brightness, 110% contrast and 30% saturation for dark artwork, deeper blacks and muted colors. The filter also covers crossfades and leaves game tiles and UI untouched. Big Art's lower content section stays below the initial viewport so the Store banner appears only after moving down. The original compatibility rules were verified on Steam client build `1796769581` on the Air 1S. Game covers, focus highlights, and switch indicators retain their normal appearance. Later Steam builds may change the class names used by the theme. Run `python3 obsidian/test_layout.py` with Chromium and Pillow installed to check rendered artwork colors, Store banner positioning and the standard black backdrop; `obsidian/test-layout.html` also opens as a standalone browser fixture.

Uncheck **Obsidian OLED Theme** and apply to remove the installer’s rules and restore the previous color and activation choices. Removal preserves subsequent color choices, other theme edits, and an identical manually applied trial. A stock theme installed by this utility is removed if its files and settings still match the defaults after restoration. CSS Loader has its own checkbox. Unchecking it clears Obsidian and removes a utility-installed plugin on Apply. An externally installed plugin remains installed. Applying theme changes restarts Decky to reload the styles.

</details>

<details>
<summary><strong>Decky Loader ownership and release channels</strong></summary>

Select **Optional → Decky Loader** to add the plugin menu to Quick Access. Selecting **960x540 Game Resolution**, **NPU Scaling** or **CSS Loader** checks Decky automatically. Clearing a plugin keeps Decky selected. Clearing Decky also clears 960x540 Game Resolution, NPU Scaling, CSS Loader and Obsidian. Review the changes and choose **Apply selection**.

Highlight the checked **Decky Loader** row and use **← / →** to choose how Apply handles it.

| Mode | What Apply does |
| --- | --- |
| **Install once** | Installs stable Decky on a handheld without it. Future installer runs treat it as external. |
| **Keep external** | Uses the existing loader for selected plugins. Unchecking Decky or choosing **Uninstall all** keeps the external loader, its settings and independently installed plugins. This installer removes its own deselected plugins. This is the default for existing copies without an installer receipt. |
| **Manage stable** | Installs or updates to the latest stable Decky release. This is the default for a new Decky installation. |
| **Manage prerelease** | Follows Decky’s preview channel, including stable releases published on that channel. |

Choosing a managed mode for an external copy hands its updates and removal to this installer. Each Apply checks GitHub for the selected channel. If the installed release matches, Decky keeps running. Switching back to stable can install an earlier stable version.

To hand management back, leave Decky checked, choose **Keep external**, and apply. To remove a managed loader, uncheck **Decky Loader** and apply. Your plugins and settings stay in `~/homebrew`.

</details>

<details>
<summary><strong>960×540 and 2× integer scaling</strong></summary>

1. In Desktop Mode, select **Optional → 960x540 Game Resolution** and **Apply selection**. This installs the bundled Decky plugin with the **540p Resolution** panel title. It needs neither CSS Loader nor NPU Scaling.
2. In Gaming Mode, open a game’s **Properties → General → Maximum Game Resolution**. Choose **960x540** between 1024x576 and 800x450. Enable the internal display override if Steam shows that checkbox. To set the default for all games, use **Steam → Settings → Display → Maximum Game Resolution** instead.
3. Launch or restart the game. If the game offers its own resolution setting, choose 960×540 there too. In **Quick Access → Performance**, use a per-game profile and choose **Scaling Mode → Integer** and **Scaling Filter → Pixel**.

Each 540p pixel fills a 2×2 block on the Air 1S display. Steam sets a maximum, so individual games may still use a different resolution. We verified a 960×540 game window and 1920×1080 output in *Castlevania: Belmont’s Curse*.

The plugin only adds a menu choice. It leaves resolution and scaling settings under your control. If the choice disappears after a Steam update, check that Decky is running and the plugin is enabled, then reopen the menu. Decky's plugin management list retains the internal name **Air 1S 540p**. Changes to Steam’s dropdown can require a plugin update.

**Removal.** Switch any games or global settings you want to reset back to **Default**. Uncheck **960x540 Game Resolution** and apply. Steam retains saved overrides and can still show 960x540 for a game that already uses it.

</details>

<details>
<summary><strong>NPU Autosuspend, boot recovery and status checks</strong></summary>

Select **Optional → NPU Autosuspend**, choose **Apply selection** and reboot. Tested on SteamOS 3.9.10 with the 7840U Phoenix accelerator (`1022:1502`). Autosuspend alone needs no Decky, Podman or downloads.

SteamOS on this model ships with `amd_iommu=off`, which prevents the AMD XDNA driver from binding. The installer prepares a separate **SteamOS (Air 1S NPU)** entry without that argument and lets the driver manage power with `power/control=auto`. After a workload ends, the NPU can enter **D3hot** while the handheld stays awake. The battery benefit was small in our idle test, about 0.1 W between active and suspended runs, within normal variation.

**Using both options** also lets the scaler release its hardware context after 10 seconds without a frame request. The NPU can then sleep after the driver's idle delay, about five more seconds on the tested kernel. The worker accepts new connections when scaling resumes. The first frames may use the normal full-screen fallback while the NPU wakes.

**Check after reboot.** Leave the scaler idle for about 20 seconds, then run these commands in Konsole. Look for `auto`, `suspended` and `D3hot`. Repeat to see the suspended time increase.

```bash
for npu in /sys/bus/pci/drivers/amdxdna/????:??:??.?; do
    grep -H . "$npu"/power/{control,runtime_status,runtime_suspended_time} "$npu/power_state"
done
sudo journalctl -b -u ayaneo-air1s-npu.service
```

**After a SteamOS update**, the preserved service checks the running image and prepares its next boot using that image's kernel and initrd. If the update reset the boot arguments, reboot once more. The service never reboots the handheld itself.

**Recovery.** The original SteamOS and recovery entries remain available. GRUB consumes the NPU selection before booting. If startup fails before the service runs, the next normal start uses SteamOS's original entry. The helper refuses to overwrite an unfamiliar or edited `custom.cfg`, conflicting boot options or an unsupported menu layout.

</details>

<details>
<summary><strong>NPU Scaling setup, controls and removal</strong></summary>

**For everyday play, use Steam’s stock GPU scaling.** The NPU scaler needs more work to finish frames consistently before presentation. When it misses a frame, Gamescope stretches that frame to fill the screen, so detail can vary from frame to frame. [Castlevania frame-pacing results](experiments/npu-scaler/README.md)

**Select Experimental → NPU Scaling** on the 7840U with Gamescope `3.16.30.2-2`. The installer selects Decky and prepares the boot entry with `amdxdna.force_cmdlist=0` for direct commands. **NPU Autosuspend** remains optional. Skip the standalone trial's manual GRUB instructions.

**Apply NPU Scaling in Desktop Mode.** The first build needs internet, Podman and space for the compiler and Gamescope SDK images. Subsequent runs reuse the prepared bundle. To use a build made on another computer, load its runtime image into the deck user’s Podman storage and run `AIR1S_NPU_BUNDLE=/path/to/built-bundle bash install.sh`. [Build instructions](experiments/npu-scaler/README.md#build-the-trial-and-copy-it-to-the-handheld)

Reboot into Gaming Mode, launch a 1280×720 SDR game on the built-in 1080p display, and open **Quick Access → Decky → Air 1S NPU Scaler**. The slider offers **Steam**, **Nearest** and **FSR 1**. A late NPU result falls back to a full-screen stretch of the current frame.

The installer’s session launcher persists across reboots and starts stock Gamescope if its package version changes or the accelerator is unavailable. To remove the scaler, uncheck **NPU Scaling**, apply and reboot. This removes the plugin, managed bundle and launcher. Podman images remain available. If Autosuspend stays selected, the installer keeps the NPU entry and drops the direct-command option it added.

</details>

## Debug monitor

Select **Debug → Battery & Sleep Monitor** to collect a local history for the Air 1S. This option starts unchecked. It runs in the SteamOS user session, samples every five minutes while awake, and takes readings immediately before sleep, after wake, and again about 30 seconds later. You can read the report in Konsole or over SSH.

```bash
~/.local/bin/air1s-health report --days 7
```

<details>
<summary><strong>Measurements, interpretation, export and removal</strong></summary>

- **Battery and thermals.** The recorder samples battery percentage, remaining and full energy, design capacity, cycle count, charge mode, AC state, power, CPU/GPU temperatures and fan speed where available. The report shows daily charge ranges and sampled awake draw. An instantaneous reading averages neither a whole game nor a whole day.
- **Sleep and wake.** Each pair is tied to one boot and one sleep request. The monitor saves the requester or nearby button/lid evidence when logind reports it, the kernel’s suspend success/failure counters, the first reported wake IRQ, and changes in per-device wake counters. Candidates can share an interrupt. A missing IRQ or a zero hardware-sleep reading leaves the physical wake source or hardware residency uncertain.
- **Standby drain.** For a confirmed sleep with AC disconnected at both ends, the report shows the energy change. For intervals of at least ten minutes with nonnegative loss, it also shows average watts and percent of full capacity per hour. An overnight unplugged interval gives the gauge more time to resolve small changes. AC changes during sleep can affect the estimate. Wi-Fi link state, internal panel power and sound/input device counts give post-wake recovery clues. Visible output, audio playback and controller response still need a hands-on check.
- **Storage.** A private SQLite database under `~/.local/state/ayaneo-air1s-health/` (or `$XDG_STATE_HOME`) keeps up to 30 days and about 12,000 records. Nothing is uploaded. Logging pauses across logout or shutdown. Each service start records the boot ID, SteamOS build and kernel; unmatched transitions appear in the report.

```bash
systemctl --user status ayaneo-air1s-health.service
~/.local/bin/air1s-health export --days 7 > air1s-health.jsonl
```

Uncheck the monitor and apply to stop and remove it. The database stays on the handheld for later review or reinstallation.

</details>

## Updates and removal

To update, open Konsole in the existing clone and run these commands. Review your selected fixes before applying.

```bash
git pull --ff-only
bash install.sh
```

To remove a managed fix, uncheck it and apply. **Uninstall all** clears the checkboxes. Choose **Apply selection** to carry out the removals.

<details>
<summary><strong>TDP range, kernel rebuilds and SteamOS updates</strong></summary>

The TDP service publishes the `TdpLimit1` interface through SteamOS Manager and applies the requested limit using RyzenAdj and `ryzen_smu`. The range is 5–20 W on battery and on AC. If a game used a higher limit with an older version, reopen Gaming Mode after updating and adjust that game's profile within the new range.

On the tested handheld, measured APU draw under the same CPU workload followed the selected cap at both 8 W and 15 W.

Audio and TDP Controls cache modules by kernel version. After a SteamOS update, they reuse a matching cache entry or rebuild from Valve's signed headers and tools. A rebuild needs internet access and available headers for the new kernel. If the slider has yet to appear after a TDP rebuild, re-enter Gaming Mode to refresh Steam's controls.

</details>

<details>
<summary><strong>What uninstall removes and what it keeps</strong></summary>

Uninstalling a fix removes its boot services, rebuild timers, update rules and project-owned files. Gyro Controls and Controller Buttons can be removed independently. Removing Battery Charging Limit releases a charging pause owned by the fix and clears its saved limit. Removing Joystick Lights clears its saved color and returns control to the handheld firmware.

Reboot after removing Audio to clear the running speaker route. The installer keeps your original firmware download and leaves pre-existing or untracked firmware under `/usr/lib/firmware/` in place. Removing Hostname restores the previous name if the current name is still `air1s`. Older installer versions did not save the previous name, so those installations use `steamdeck` as the fallback.

Uncheck either NPU option independently and reboot. Keeping Scaling retains the boot settings it needs and the driver can still use its own default power policy. Removing both clears the managed entry and service. If you used the older [standalone boot helper](experiments/npu-scaler/README.md#prepare-the-npu-on-this-steamos-image), its settings and backup remain yours to restore separately on the matching image.

After you apply an empty selection, managed fixes start unchecked on later runs. External Decky and CSS Loader installations are detected again.

</details>

## Troubleshooting

If a TDP slider or Joystick Lights menu is missing after a driver rebuild, re-enter Gaming Mode. A first build for a new kernel needs internet access and matching headers from Valve.

<details>
<summary><strong>Check power limits and service logs</strong></summary>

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

<details>
<summary><strong>Files, services and update rules installed by each fix</strong></summary>

| Fix | System changes |
| --- | --- |
| Audio | Installs the `snd-soc-aw87xxx` module when needed, adds `aw87xxx_acf_air1s.bin` to `/usr/lib/firmware/`, and sets the Realtek ALC269VB speaker pin `0x1a` to `0x90170110` at boot. The audio recovery files live in `/etc/ayaneo-air1s-audio/`. |
| TDP Controls | Builds RyzenAdj and `ryzen_smu`, installs the bridge in `/etc/ayaneo-air1s-tdp/`, and adds a SteamOS Manager remote, a system D-Bus policy, and systemd services for TDP control and rebuilding. |
| Battery Charging Limit | Installs the `BatteryChargeLimit1` bridge and saved setting under `/etc/ayaneo-air1s-battery/`, plus a SteamOS Manager remote, a system D-Bus policy, and `ayaneo-air1s-battery.service`. The service uses the existing `ayaneo_ec` driver's `charge_behaviour` control. |
| Gyro Controls and Controller Buttons | Installs the selected input fixes under `/etc/ayaneo-air1s-input/` and adds an InputPlumber service override. Gyro builds are cached by InputPlumber version and refreshed by `ayaneo-air1s-gyro-rebuild.timer`. The button profile is generated from the stock profile at service startup. An existing custom Air 1S profile takes precedence. |
| Joystick Lights | Installs the LED module, saved color and brightness, and rebuild tools under `/etc/ayaneo-air1s-led/`. Registers a Steam-compatible, three-channel LED device and starts a kernel rebuild timer. |
| Hostname | Updates `/etc/hostname` through systemd's `hostnamectl`. |
| Thrustmaster Wheels | Keeps pinned source and a per-kernel build cache in `/etc/ayaneo-air1s-wheel/`. Installs three modules in the kernel’s `updates/ayaneo-air1s-wheel/` directory, a wheel-specific hidraw access rule, module-loading rules, and a rebuild timer. The worker temporarily unlocks the OS image when needed and restores its read-only setting. |
| LAVD CPU Scheduler | Uses SteamOS Manager and an autopilot drop-in for the distribution’s `scx.service`. Preserves the drop-in and boot enablement across OS updates. |
| 960x540 Game Resolution | Installs a frontend-only Decky plugin in `~/homebrew/plugins/air1s-540p/`. It extends the dropdown in memory and leaves Steam’s files untouched. |
| NPU Autosuspend and NPU Scaling | Share `/etc/ayaneo-air1s-npu/`, `ayaneo-air1s-npu.service` and the update rule `68-ayaneo-air1s-npu.conf`. When needed, the service manages `custom.cfg` and `ayaneo-air1s-npu.env` under `/efi/EFI/steamos/` on the active image. It leaves Valve’s `grub.cfg` intact. |
| System-level fixes | Register their files for preservation under `/etc/atomic-update.conf.d/`. Audio and TDP Controls cache compiled modules by kernel under `/home/.steamos/`. Audio recovery restores read-only mode after updating the system image if it was enabled beforehand. |

</details>

For handheld efficiency measurements and the status of features outside the installer, see the [performance guide](docs/air1s-performance.md) and [SteamOS feature gap report](docs/steamos-feature-gaps.md). The report includes the fingerprint reader and suspend/resume trial.

## Credits

<details>
<summary><strong>Upstream projects, contributors and licenses</strong></summary>

- **Audio** uses Awinic's AW87xxx driver as carried by ChimeraOS and OpenGamingCollective, including the Air 1S Realtek pin fix. The upstream discussion credits the original contributors and the Air 1S hardware test. [OpenGamingCollective audio patch](https://github.com/OpenGamingCollective/linux/pull/102) · [Driver provenance](driver/UPSTREAM.md) · [Linux HD Audio documentation](https://docs.kernel.org/sound/hd-audio/notes.html)
- **Firmware** comes from AYANEO's Windows driver package. The Handheld Daemon community documented the device-specific firmware and checksum. [AYANEO driver guidance](https://ayaneo.com/article/821) · [Handheld Daemon firmware notes](https://github.com/hhd-dev/hwfirm)
- **TDP** uses FlyGoat's RyzenAdj and the Ryzen SMU kernel driver started by Leonardo Gates and maintained in the `amkillam` fork. [RyzenAdj v0.19.0](https://github.com/FlyGoat/RyzenAdj/releases/tag/v0.19.0) · [Ryzen SMU source revision](tdp/driver/UPSTREAM) · [Ryzen SMU license](tdp/driver/LICENSE)
- **Battery Charging Limit** uses the charge control provided by Antheas Kapenekakis's `ayaneo_ec` Linux driver and the Linux power supply interface for charge and power readings. [AYANEO EC driver](https://github.com/torvalds/linux/blob/master/drivers/platform/x86/ayaneo-ec.c) · [Linux power supply interface](https://github.com/torvalds/linux/blob/master/Documentation/ABI/testing/sysfs-class-power)
- **Gyro Controls and Controller Buttons** build on ShadowBlip's InputPlumber. The gyro backport follows its Steam Deck HID motion conversions and SDL's report layout. The button fix follows bl1nk's Air 1S key mapping. [InputPlumber](https://github.com/ShadowBlip/InputPlumber) · [Upstream motion conversion](https://github.com/ShadowBlip/InputPlumber/commit/8a47f61) · [Air 1S button mapping](https://github.com/ShadowBlip/InputPlumber/pull/637) · [SDL's Steam Deck motion decoding](https://github.com/libsdl-org/SDL/blob/main/src/joystick/hidapi/SDL_hidapi_steamdeck.c) · [Valve's Steam Input guide](https://store.steampowered.com/news/group/45479024/view/508485755865138098)
- **Joystick Lights** builds on Tiago Silva's `ayaneo-leds` driver and ShadowBlip's `ayaneo-platform` LED protocol work. The stock menu integration follows the compatibility work documented by kndclark and the Legion Go S LED interface. [Driver provenance](led/driver/UPSTREAM.md) · [SteamOS compatibility report](https://github.com/ValveSoftware/SteamOS/issues/2371) · [Kernel LED interface](https://mjmwired.net/kernel/Documentation/ABI/testing/sysfs-driver-hid-lenovo-go-s)
- **SteamOS integration** uses Valve's SteamOS Manager and signed packages, Python's dbus-next for the TDP and battery bridges, and systemd for boot and recovery. [SteamOS Manager extension documentation](https://github.com/OpenGamingCollective/steamos-manager#interoperability) · [Valve's update preservation notes](https://store.steampowered.com/news/app/1675200/view/4676514574283544994) · [dbus-next](https://github.com/altdesktop/python-dbus-next) · [systemd](https://systemd.io/)
- **LAVD CPU Scheduler** uses the sched-ext project’s LAVD scheduler and the Linux kernel’s extensible scheduler class. [LAVD upstream](https://github.com/sched-ext/scx/tree/main/scheds/rust/scx_lavd) · [Linux sched_ext](https://docs.kernel.org/scheduler/sched-ext.html)
- **Thrustmaster Wheels** uses Kimplul and contributors’ force-feedback driver, its HID and USB wheel initializers, and its Steam Deck hidraw access rules. [Pinned hid-tmff2 source](https://github.com/Kimplul/hid-tmff2/tree/de19c2c3a18e9d1d3dc4e89eae13d8413e3353d2) · [Pinned hid-tminit source](https://github.com/Kimplul/hid-tminit/tree/8c4547288a6c182ed4ff131e36f710f11a76c4a9)
- **Obsidian OLED Theme** builds on EMERALD0874’s MIT-licensed Obsidian v4.2. DeckThemes distributes the theme and maintains CSS Loader, and the Decky Plugin Store distributes the plugin. The Air 1S rules adapt the theme to the tested Steam build. [Obsidian source revision](https://github.com/EMERALD0874/Steam-Deck-Themes/tree/8cd3e3c) · [Obsidian on DeckThemes](https://deckthemes.com/themes/view?themeId=f16cf40d-7ccc-4981-95bf-77b28e8d101e) · [CSS Loader](https://github.com/DeckThemes/SDH-CssLoader) · [Decky Plugin Store](https://plugins.deckbrew.xyz/)
- **960x540 Game Resolution** uses SteamDeckHomebrew’s [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader), [Decky UI library](https://github.com/SteamDeckHomebrew/decky-frontend-lib) and [plugin format](https://github.com/SteamDeckHomebrew/decky-plugin-template). Valve’s Steam client handles the override and [Gamescope](https://github.com/ValveSoftware/gamescope) performs integer scaling.
- **NPU Autosuspend** uses AMD's Linux XDNA driver, Linux PCI runtime power management and GNU GRUB's environment block for the next boot. [AMD XDNA power management](https://github.com/torvalds/linux/blob/master/drivers/accel/amdxdna/amdxdna_pm.c) · [Linux PCI power management](https://docs.kernel.org/power/pci.html) · [GNU GRUB manual](https://www.gnu.org/software/grub/manual/grub/grub.html)

- **Decky Loader and NPU Scaling** use the SteamDeckHomebrew stable installer and plugin tools, Valve’s Gamescope, AMD FidelityFX FSR 1, and the AMD/Xilinx XDNA and XRT stack. [Decky installer](https://github.com/SteamDeckHomebrew/decky-installer) · [Scaler credits and pinned sources](experiments/npu-scaler/README.md#credits)
- **Battery & Sleep Monitor** uses systemd-logind sleep notifications and Linux power-supply, hwmon and suspend statistics. [systemd sleep inhibitor protocol](https://github.com/systemd/systemd/blob/main/docs/INHIBITOR_LOCKS.md) · [Kernel power statistics](https://github.com/torvalds/linux/blob/master/Documentation/ABI/testing/sysfs-power)
- **Installer and verification** use Python curses for the checklist, pacman and GnuPG for package selection and signatures, and Linux's AMDGPU sensor to check power draw. Podman and the official Rust image provide the build environment for the InputPlumber backport. [Python curses](https://docs.python.org/3/library/curses.html) · [pacman](https://archlinux.org/pacman/) · [GnuPG](https://gnupg.org/) · [AMDGPU sensor documentation](https://docs.kernel.org/gpu/amdgpu/thermal.html) · [Podman](https://podman.io/) · [Official Rust container image](https://hub.docker.com/_/rust)

The project scripts use [GPL version 2](LICENSE). The vendored drivers retain their upstream notices. RyzenAdj is downloaded from its pinned upstream release and built locally under its upstream license. The InputPlumber source and gyro patch use [InputPlumber's GPL-3.0-or-later license](https://github.com/ShadowBlip/InputPlumber/blob/v0.78.0/LICENSE).

</details>
