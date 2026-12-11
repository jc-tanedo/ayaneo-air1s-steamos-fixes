# SteamOS handheld feature gaps on the AYANEO Air 1S

Read-only audit of a Ryzen 7 7840U Air 1S on 11 December 2026, running SteamOS 3.9.8 (build `20261208.2`) with the project’s fixes. SteamOS Manager identifies the device as `ayaneo_air_1s`. Valve lists Steam Deck and Lenovo Legion Go S as officially supported handhelds. Their features differ, so the comparison identifies the reference device for each opportunity. [Valve support matrix](https://help.steampowered.com/en/faqs/view/65B4-2AA3-5F37-4227)

## Display-off downloads — parked on 11 December 2026

**Verified on the Air 1S.** Starting at 20 W, opening two native SteamOS download handles lowered the reported TDP to 5 W. Closing one kept it at 5 W. Closing the last restored 20 W. The firmware continued to manage the fan.

**Stock client limitation.** After a Gaming Mode restart, Steam recorded these lines in `~/.local/share/Steam/logs/steamui_system.txt`:

```text
Current device doesn't support low power mode temperature monitoring: 541
CSleepController: supports low power downloads: 0
```

The tested client selects its thermal monitor by device ID and has no matching case for the Air 1S (541). This blocks the stock sleep prompt even with the working backend. End-to-end screen-off downloading and automatic sleep remain unverified. Valve distributes the client as a binary and maintains a public issue tracker. A local change to the ID check alone would leave the thermal response unvalidated. [Steam for Linux](https://github.com/ValveSoftware/steam-for-linux)

**When to revisit.** Resume if Valve adds Air 1S thermal monitoring or exposes a supported way to supply the handheld’s temperature readings. On that build, check the client log after restart, then verify the stock prompt, thermal handling, sleep after completion, and TDP restoration on cancellation.

## Gaming Mode fingerprint unlock — parked on 11 December 2026

**Reader verified.** The Air 1S’s Chipsailing CS9711 (`2541:0236`) completed a 15-touch enrollment in an isolated trial using a community libfprint driver. The enrolled finger matched and a different finger was rejected. After a confirmed suspend and resume, the reader reopened and passed both checks using the same pre-sleep template. The trial held the template in memory and discarded it on exit. [CS9711 driver revision used in the trial](https://github.com/archeYR/libfprint-CS9711/commit/3c93fc2da6347624fc9c2d2f36a38fec64f99835)

**When to revisit.** Resume work when Valve provides a supported way for the stock Gaming Mode lock screen to accept a fingerprint match. The tested configuration uses Steam’s PIN. The community Decky approach delegates the unlock decision to a plugin. Once Valve supports fingerprint authentication, verify that a match unlocks after wake, a mismatch keeps the device locked, and PIN entry works when the reader is unavailable. [Valve’s lock-screen documentation](https://www.steamdeck.com/en/news?p=149)

## Native LAVD follow-up

Both SteamOS Manager and the kernel report LAVD. The packaged `scx.service` runs `scx_lavd --autopilot` and is enabled at boot.

## Original audit priorities

| Opportunity | Evidence on this Air 1S | Next useful test or change |
| --- | --- | --- |
| Display-off downloads (Steam Deck) | SteamOS Manager returns `UnknownInterface` for `LowPowerMode1`. The packaged Deck profile provides a download-specific power limit and fan target. The Air profile has neither. | Prototype an Air-specific low-power backend. Check the stock Power menu, complete a download on AC, and verify automatic sleep and restoration of the previous TDP and fan policy on exit or cancellation. A Steam client model check could still gate the menu. [Valve’s feature announcement](https://store.steampowered.com/news/app/1675200/view/771930569635267921) |
| OS-controlled fan curve (Steam Deck) | SteamOS reports BIOS control. The bound `ayaneo-ec` driver exposes RPM, PWM duty and mode. The fan was turning at 2,655 RPM when sampled. The packaged Jupiter fan service only dispatches configurations for Valve boards and exits on other boards. | Develop a model-specific curve with temperature feedback and return to firmware control on stop, sensor failure and suspend. Verify thermals, acoustics and recovery before exposing the toggle. AYANEO also documents fan adjustment on this model. [Valve fan behavior](https://store.steampowered.com/news/app/1675180?emclan=103582791470732252&emgid=3113681800616502472) · [AYANEO Air 1S](https://store.ayaneo.com/article/773) |
| Native CPU scheduler reporting | SteamOS Manager advertises `none` and `lavd` but reports `none`. Kernel sched_ext reports `lavd_1.1.3_x86_64_unknown_linux_gnu`. The project’s LAVD service is active and the distribution’s `scx.service` is inactive. | Evaluate using SteamOS Manager as the single owner. Check boot persistence, autopilot arguments, uninstall and migration from the project service before switching. Current LAVD operation is verified. [Installer implementation](../scripts/install-lavd) |
| Device performance presets (Legion Go S) | The packaged Go S profile declares a Lenovo platform-profile backend. The Air 1S has no registered platform profile and SteamOS Manager exposes no `PerformanceProfile1`. Its working TDP range is 5–20 W. | If quiet, balanced and performance presets are desired, define what each changes and how it interacts with per-game TDP and firmware cooling. The Lenovo backend is specific to its firmware. |
| In-game suspend, standby drain and controller wake (Steam Deck OLED) | The Air exposes s2idle and has the AMD PMC driver bound. This boot recorded one successful suspend, zero kernel failures and zero reported hardware sleep time. The Bluetooth adapter’s USB wake setting was disabled. | Measure battery energy over a timed unplugged sleep. Verify game, input, gyro, audio and Wi-Fi recovery, then test wake with a paired controller separately. The existing counters cannot establish overnight drain or wake reliability. [Valve’s suspend and Bluetooth wake features](https://www.steamdeck.com/en/oled) |

## Display, firmware and peripherals

- **Refresh rate.** The internal `AYA / AYANEO-OLED` connector advertises a single native-resolution timing of 60.00 Hz and reports `vrr_capable=0`. Its other DRM modes use lower resolutions around 59 Hz. The package includes Deck and Legion Go S Gamescope display scripts and no named Air 1S script. A lower game frame cap is already possible at 60 Hz. A selectable native 40 or 48 Hz mode would require validated panel timings. The Go S’s 48–120 Hz VRR range is specific to that panel. [Legion Go S specifications](https://psref.lenovo.com/syspool/Sys/PDF/Legion/Legion_Go_S_8ARP1/Legion_Go_S_8ARP1_Spec.pdf#page=3)
- **Automatic brightness.** Manual backlight control is exposed. The only IIO device found was the BMI260 motion sensor, and SteamOS returned no ambient-light interface. Establish whether this revision contains an accessible light sensor before pursuing automatic brightness. [Legion Go S sensor specifications](https://psref.lenovo.com/syspool/Sys/PDF/Legion/Legion_Go_S_8ARP1/Legion_Go_S_8ARP1_Spec.pdf)
- **GPU profiles.** The configured GPU power-profile query fails because the driver’s `pp_power_profile_mode` file is absent. Separately, SteamOS and AMDGPU agree on an 800–2700 MHz manual clock range. The audit did not write a clock or verify the slider under load.
- **BIOS delivery.** fwupd identifies updatable System Firmware, but the configured local metadata returned no releases for it. AYANEO documents a Windows update workflow for the AIR 1S. An integrated update path would require suitable vendor firmware and distribution support. [AYANEO’s BIOS instructions](https://ayaneo.com/article/821)
- **Docking and audio.** AYANEO specifies video output through both USB-C ports. The external connectors were disconnected during this audit. External video, HDMI audio, hot-plug recovery and controller wake need a physical dock and monitor test. The earlier speaker, gyro, charge-limit and joystick-light work is documented in the project. [AYANEO hardware description](https://store.ayaneo.com/article/773) · [Existing fixes](../README.md)

## Reproduce the main read-only checks

Run these on the handheld as the deck user. Unsupported SteamOS Manager queries may report an unknown interface.

```bash
steamosctl get-device-model
steamosctl list-low-power-download-mode-handles
steamosctl get-fan-control-state
steamosctl get-available-performance-profiles
steamosctl get-available-cpu-schedulers
steamosctl get-cpu-scheduler
cat /sys/kernel/sched_ext/root/ops
cat /sys/power/mem_sleep /sys/power/suspend_stats/{success,fail,last_hw_sleep}
modetest -M amdgpu -c
```

The local device profiles used in the comparison are under `/usr/share/steamos-manager/devices/`. The fan service’s board selection is in `/usr/share/jupiter-fan-control/fancontrol.py`. The audit sampled current state over SSH and did not trigger sleep, change clocks or fan duty, or exercise the Steam UI.
