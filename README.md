# AYANEO Air 1S speakers on SteamOS

This installs the Awinic AW87xxx speaker amplifier driver and applies the Realtek ALC269VB speaker pin override. It was tested on an AIR 1S with a Ryzen 7 7840U running SteamOS 3.9.8 and kernel `7.2.15-valve1-nofrl-1-neptune-72-g904927b2f2ed`.

## Install

1. In Desktop Mode, open Konsole and clone the repo.

   ```bash
   git clone https://github.com/jc-tanedo/ayaneo-air1s-steamos-fixes.git
   cd ayaneo-air1s-steamos-fixes
   ```

2. Download AYANEO's Windows driver ZIP. Open it with Archive Manager and extract the file at the path below. [Download AYANEO_AIR_1S.zip](https://ayaneo-1305909189.cos.accelerate.myqcloud.com/ayaneo_com/download/2024/AYANEO_AIR_1S.zip)

   ```text
   AYANEO_AIR_1S/07_Audio/AW87XXX_Driver_X64_Windows_V8.0.1.10/Driver/Signed/awinic_smartk_acf.bin
   ```

3. Put the extracted file in this clone as `firmware/awinic_smartk_acf.bin`. If the ZIP is in your Downloads folder, you can do this directly from Konsole.

   ```bash
   bsdtar -xOf "$HOME/Downloads/AYANEO_AIR_1S.zip" \
     'AYANEO_AIR_1S/07_Audio/AW87XXX_Driver_X64_Windows_V8.0.1.10/Driver/Signed/awinic_smartk_acf.bin' \
     > firmware/awinic_smartk_acf.bin
   ```

4. If you have not set a sudo password, run `passwd` in Konsole. Run the installer as your normal SteamOS user, enter the password when prompted, and reboot.

   ```bash
   bash install.sh
   ```

The installer checks the firmware against SHA-256 `d29703932b73a6588c131ea20d0f2d2cf76221018aa179984a758da2982dab15`. Keep the handheld online when it needs to build a new module. The build uses Valve's signed kernel headers and toolchain for the running SteamOS release. The recovery service reuses a cached module for a matching kernel.

## What the installer changes

| Location | Purpose |
| --- | --- |
| `/usr/lib/modules/<kernel>/updates/snd-soc-aw87xxx.ko` | Installs the amplifier module when SteamOS has no driver for `AWDZ8830`. Runs `depmod` to register it. |
| `/usr/lib/firmware/aw87xxx_acf_air1s.bin` | Installs the local Awinic firmware under the filename the Linux driver requests. |
| `/etc/ayaneo-air1s-audio/` | Stores the verified firmware, driver source, build script, and recovery script. |
| `/etc/systemd/system/ayaneo-air1s-speaker-route.service` | Sets pin `0x1a` to `0x90170110` on the Air 1S Realtek codec before login. |
| `/etc/systemd/system/ayaneo-air1s-speaker-repair.service` and `ayaneo-air1s-speaker-repair.timer` | Check for the driver and firmware shortly after boot and retry every ten minutes. |
| `/etc/atomic-update.conf.d/60-ayaneo-air1s-audio.conf` | Preserves the recovery files and timer across SteamOS image updates. |
| `/home/.steamos/ayaneo-air1s-audio/<kernel>/` | Caches the compiled module on the shared home partition. |

The recovery service temporarily makes the system image writable when it needs to install the firmware or module, then restores read-only mode if it was enabled.

After a SteamOS update, the first build on a new kernel can take a few minutes. Check its progress or diagnose a failed build with the command below.

```bash
sudo journalctl -b -u ayaneo-air1s-speaker-route.service -u ayaneo-air1s-speaker-repair.service
```

## Source and firmware

The project scripts use [GPL version 2](LICENSE). The vendored driver retains its upstream license notices. [Driver provenance](driver/UPSTREAM.md)

The firmware is supplied separately by AYANEO. The clone ignores the extracted file so it can stay local.
