# Gaming efficiency on the AYANEO Air 1S (Ryzen 7 7840U)

**Start with a per-game frame target, render resolution and TDP limit.** The Air 1S already has the controls for this. The first new software feature worth testing is a reversible CPU energy-preference option. Published Air 1S game benchmarks give useful starting points, but the controlled measurements I found used Windows. One Bazzite owner reported good results at low TDP after also changing firmware. That comparison does not isolate the benefit of an individual setting on stock SteamOS. [Air 1S game tests](https://steamdeckhq.com/news/ayaneo-air-1s-review-an-amazing-handheld/) · [First-hand Bazzite report](https://www.reddit.com/r/ayaneo/comments/1lkb4uq/my_experience_dual_booting_windows_and_bazzite_on/)

## What the test handheld already has

Read-only inspection on December 11, 2026, with AC connected. These are observations of one 7840U / Radeon 780M Air 1S running SteamOS 3.9.8, build 20261208.2.

| Control | Observation |
| --- | --- |
| Package power | SteamOS reported a 20 W setting and a 5–20 W range. The existing bridge previously demonstrated a change in measured APU draw at 8 W and 15 W. [Project verification](../README.md) |
| CPU policy | Active `amd-pstate-epp`, `powersave` governor, all 16 policies at `balance_performance`, boost enabled, dynamic EPP disabled. `balance_power` is available. In active mode the firmware varies clocks with load, even with the powersave governor. [Kernel driver documentation](https://docs.kernel.org/7.2/admin-guide/pm/amd-pstate.html) |
| Graphics and panel | Automatic GPU clocks. The internal OLED’s preferred timing is 1080×1920 at 60 Hz in panel orientation. Its EDID lists other resolutions near 59 Hz. At native output, 30 and 60 FPS give even display cadence. |
| Memory | SMBIOS reports 32 GiB configured at 6400 MT/s, BIOS `2.22_S20`. |
| Battery | The gauge reports 38.08 Wh full capacity. With AC connected it read zero battery watts, so this inspection provides no gaming discharge baseline. |

## Settings to try now

In Gaming Mode, open **Quick Access → Performance**, enable the per-game profile and use the existing TDP slider. For a demanding game start at **14 W, 30 FPS**. If the GPU struggles at native resolution, use the game’s upscaler or render at **1280×720** and scale to the panel. Keep the panel at its native output timing. For light games try **6–8 W** and **60 FPS**. Reduce the cap in 1 W steps until demanding scenes start missing the frame target, then return to the last stable setting. Leave GPU clocks on auto for this comparison. [Valve Gamescope scaling and frame limiting](https://github.com/ValveSoftware/gamescope#options) · [Air 1S game tests](https://steamdeckhq.com/news/ayaneo-air-1s-review-an-amazing-handheld/)

| First-hand Windows test on the Air 1S | What it suggests testing on SteamOS |
| --- | --- |
| Stardew Valley ran well at a 6 W limit. Armored Core VI held 30 FPS at 720p Medium and 14 W. Starfield needed roughly 20 W for a similar target in the reviewer’s test. [Steam Deck HQ](https://steamdeckhq.com/news/ayaneo-air-1s-review-an-amazing-handheld/) | Save a limit per title. A light game and a demanding game can justify very different caps on this handheld. |
| Far Cry 5 on Low at a 20 W limit measured 42 FPS average / 32 minimum at 1080p and 47 average / 41 minimum at 720p. [Notebookcheck](https://www.notebookcheck.net/Ayaneo-Air-1S-Retro-Power-gaming-handheld-in-test-Zen4-Power-for-your-pocket.761047.0.html) | Lower rendering cost can improve the slowest frames. To turn the extra headroom into battery runtime, cap FPS and re-test at a lower TDP. The benchmark measured FPS at a fixed power limit. |

## New features worth testing

1. **CPU energy preference on battery.** At 12 W or 14 W run the same GPU-heavy scene with `balance_performance` and then `balance_power`, changing only EPP and keeping boost enabled. A lower CPU preference could free package power for the GPU or reduce total draw in a frame-capped game. Repeat in a CPU-heavy game or emulator to catch slower frames. Both preferences are already supported on this kernel. If results justify an installer option, make it opt-in and restore the previous per-policy values when leaving the profile. [AMD P-State EPP semantics](https://docs.kernel.org/7.2/admin-guide/pm/amd-pstate.html#energy-performance-preference-epp-rw)
2. **CPU boost as a separate per-game experiment.** Compare on/off at identical EPP and TDP. A GPU-bound game at a low cap is the best candidate. CPU-limited workloads may need boost to meet their frame deadlines. Linux handheld tools expose these settings separately, and SimpleDeckyTDP’s specific advice about disabling boost concerns the ROG Ally family. The Air 1S needs its own measurements. [SimpleDeckyTDP](https://github.com/aarron-lee/SimpleDeckyTDP#are-there-cpu-boost-controls) · [Linux CPU frequency controls](https://docs.kernel.org/admin-guide/pm/cpufreq.html)
3. **Memory speed for a GPU-bound title.** AYANEO documents a 6400/7500 memory option on its 7840U Air 1S BIOS. If the existing BIOS already offers it, compare 7500 MT/s against the current 6400 MT/s at the same TDP, unplugged. Include battery draw and frame times. The higher rate offers more theoretical bandwidth, while the energy cost and SteamOS FPS benefit remain unmeasured on this machine. The vendor’s D3D11 fix refers to Windows. Keep firmware changes out of the installer. [AYANEO’s Air 1S firmware notes](https://ayaneo.com/article/821)

**Standby is a separate battery question.** ChimeraOS flags suspend for this model. This handheld already exposes `[s2idle]` and had recorded zero successful suspends during the inspected boot. If overnight drain is a concern, record battery energy before and after a timed unplugged suspend and read `/sys/power/suspend_stats/last_hw_sleep` immediately after wake. That tells us whether it actually spent time in hardware sleep before considering firmware changes. [ChimeraOS hardware table](https://github.com/ChimeraOS/chimeraos/wiki/Supported-Hardware) · [Linux AMD suspend diagnostics](https://docs.kernel.org/7.2/arch/x86/amd-debugging.html)

## How to decide whether a tweak earns a place in the installer

Use a repeatable game benchmark or the same save and camera route. Warm the shader cache and let temperature settle. Unplug, hold brightness, frame cap, game settings and GPU policy fixed, and alternate the baseline and candidate over at least three runs each. Record average FPS, 99th-percentile frame time and mean whole-device battery watts. MangoHud is installed on the test handheld. The battery gauge also exposes `BAT0/power_now` in microwatts. [MangoHud logging and battery telemetry](https://github.com/flightlessmango/MangoHud#hud-configuration) · [Linux power supply units](https://docs.kernel.org/power/power_supply_class.html)

For an efficiency win, look for lower mean battery watts at the same frame target with comparable slow frames. For a performance win, look for better frame times at comparable whole-device watts. A fixed 30 FPS budget is 33.3 ms per frame. For scale, 38.08 Wh at a measured 15 W total draw projects roughly 2 h 32 min from full, compared with 1 h 54 min at 20 W total. Those examples assume constant discharge. Use measured battery watts for this calculation.
