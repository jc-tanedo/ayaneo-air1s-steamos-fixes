# AYANEO Air 1S fixes for SteamOS

| Fix | What it enables |
| --- | --- |
| **Audio** | Sound from the built-in speakers. Requires a one-time firmware download from AYANEO. |
| **TDP Controls** | Steam's native power-limit slider in Gaming Mode for the Ryzen 7 7840U model. |

Tested on the AYANEO Air 1S 7840U with SteamOS 3.9.8.

## Install

1. In **Desktop Mode**, open Konsole and clone this repo.

   ```bash
   git clone https://github.com/jc-tanedo/ayaneo-air1s-steamos-fixes.git
   cd ayaneo-air1s-steamos-fixes
   ```

2. For Audio, follow **Get the audio firmware** below. For TDP Controls alone, continue to the installer. Keep the handheld online for any first-time builds.

3. Run `bash install.sh`. Both fixes start selected. Use the arrow keys and **Space** to change the selection, then press **Enter** to install. Konsole will ask for your SteamOS sudo password. If you need to set one, run `passwd` first.

4. Reboot, then return to Gaming Mode. Test the speakers and find the slider under **Quick Access → Performance → Thermal Power (TDP) Limit**.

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

The TDP service publishes the `TdpLimit1` interface through SteamOS Manager and applies the requested limit using RyzenAdj and `ryzen_smu`. Its range is 5–20 W on battery and 5–25 W plugged in. When AC is disconnected, the service caps an active request at 20 W. The range follows AYANEO's published limits for this model. [AYANEO power specifications](https://www.ayaneo.com/article/773)

On the tested handheld, measured APU draw under the same CPU workload followed the selected cap at both 8 W and 15 W.

Both fixes cache modules by kernel version. After a SteamOS update, they reuse a matching cache entry or rebuild from Valve's signed headers and tools. A rebuild needs internet access and available headers for the new kernel. If the slider has yet to appear after a TDP rebuild, re-enter Gaming Mode to refresh Steam's controls.

</details>

<details>
<summary><strong>System changes and troubleshooting</strong></summary>

| Fix | System changes |
| --- | --- |
| Audio | Installs the `snd-soc-aw87xxx` module when needed, adds `aw87xxx_acf_air1s.bin` to `/usr/lib/firmware/`, and sets the Realtek ALC269VB speaker pin `0x1a` to `0x90170110` at boot. The audio recovery files live in `/etc/ayaneo-air1s-audio/`. |
| TDP Controls | Builds RyzenAdj and `ryzen_smu`, installs the bridge in `/etc/ayaneo-air1s-tdp/`, and adds a SteamOS Manager remote, a system D-Bus policy, and systemd services for TDP control and rebuilding. |
| Both | Register their recovery files under `/etc/atomic-update.conf.d/` and cache compiled modules by kernel under `/home/.steamos/`. Audio recovery restores read-only mode after updating the system image if it was enabled beforehand. |

View the current TDP range and limit.

```bash
steamosctl get-tdp-limit
steamosctl get-tdp-limit-min
steamosctl get-tdp-limit-max
```

Check the logs for the fix you selected.

```bash
sudo journalctl -b -u ayaneo-air1s-speaker-route.service -u ayaneo-air1s-speaker-repair.service
sudo journalctl -b -u ayaneo-air1s-tdp.service -u ayaneo-air1s-tdp-rebuild.service
```

</details>

## Credits

<details>
<summary><strong>Upstream projects, tools, and licenses</strong></summary>

- **Audio** uses Awinic's AW87xxx driver as carried by ChimeraOS and OpenGamingCollective, including the Air 1S Realtek pin fix. The upstream discussion credits the original contributors and the Air 1S hardware test. [OpenGamingCollective audio patch](https://github.com/OpenGamingCollective/linux/pull/102) · [Driver provenance](driver/UPSTREAM.md) · [Linux HD Audio documentation](https://docs.kernel.org/sound/hd-audio/notes.html)
- **Firmware** comes from AYANEO's Windows driver package. The Handheld Daemon community documented the device-specific firmware and checksum. [AYANEO driver guidance](https://ayaneo.com/article/821) · [Handheld Daemon firmware notes](https://github.com/hhd-dev/hwfirm)
- **TDP** uses FlyGoat's RyzenAdj and the Ryzen SMU kernel driver started by Leonardo Gates and maintained in the `amkillam` fork. [RyzenAdj v0.19.0](https://github.com/FlyGoat/RyzenAdj/releases/tag/v0.19.0) · [Ryzen SMU source revision](tdp/driver/UPSTREAM) · [Ryzen SMU license](tdp/driver/LICENSE)
- **SteamOS integration** uses Valve's SteamOS Manager and signed packages, Python's dbus-next for the bridge, and systemd for boot and recovery. [SteamOS Manager extension documentation](https://github.com/OpenGamingCollective/steamos-manager#interoperability) · [Valve's update preservation notes](https://store.steampowered.com/news/app/1675200/view/4676514574283544994) · [dbus-next](https://github.com/altdesktop/python-dbus-next) · [systemd](https://systemd.io/)
- **Installer and verification** use Newt's `whiptail` for the menu, pacman and GnuPG for package selection and signatures, and Linux's AMDGPU sensor to check power draw. [Newt](https://pagure.io/newt) · [pacman](https://archlinux.org/pacman/) · [GnuPG](https://gnupg.org/) · [AMDGPU sensor documentation](https://docs.kernel.org/gpu/amdgpu/thermal.html)

The project scripts use [GPL version 2](LICENSE). The vendored drivers retain their upstream notices. RyzenAdj is downloaded from its pinned upstream release and built locally under its upstream license.

</details>
