# Phoenix NPU scaler for the AYANEO Air 1S

For the installer-managed version, choose **Experimental → NPU Scaling** in the main installer. It selects Decky Loader, prepares the NPU boot entry and keeps the session launcher across reboots. Apply and reboot. **Optional → NPU Autosuspend** lets the worker release the XRT context after ten idle seconds and reconnect on demand. The standalone trial instructions below use a one-boot launcher. [Installer instructions](../../README.md#install)


The **Air 1S NPU Scaler** Decky panel adds two system-wide filters for **1280×720 SDR** games on the **1920×1080** display.

| Decky selection | What you see |
| --- | --- |
| **Steam** | Returns control to Steam’s stock filter, including Sharp or Pixel. This is the default each session. |
| **FSR 1** | Edge-adaptive upscaling and sharpening. The Phoenix NPU analyzes edges in the source image. Gamescope’s GPU shaders reconstruct the 1080p image and sharpen it with AMD RCAS. |
| **Nearest** | Sharp-edged, nearest-neighbor scaling on the NPU. |

This single-boot trial targets SteamOS 3.9 beta with `gamescope 3.16.30.2-2`. The main fixes installer is separate. FSR 1 works from the completed game image and needs no changes to the game. The stock SDR Sharp path in this Gamescope version uses SGSR with RCAS. The filters give you a choice of image treatment. Any FPS or battery advantage under a game workload is unmeasured.

## Try it on a prepared handheld

1. Open Konsole in Desktop Mode. From the built trial directory, run `bash trial-qam.sh`. Enter your sudo password to install the Decky plugin and the temporary Gaming Mode launcher.
2. Choose **Return to Gaming Mode**. In a game, select **1280×720**, disable HDR, and set Steam’s scaling mode to **Fit** on the built-in 1080p display.
3. Open **Quick Access → Decky → Air 1S NPU Scaler → Scaling filter** and use left or right on the D-pad. Each stop takes effect immediately. **Steam** uses your usual filter, **Nearest** selects NPU Nearest, and **FSR 1** selects NPU-assisted FSR. Close Quick Access to return focus to the game.

If the FSR trial is already installed, run `bash trial-qam.sh --update-picker` from the updated bundle to install just the slider and reload Decky while Gaming Mode and the NPU worker keep running.

If the NPU result for the current game frame is late or the worker is offline, both filters present the original 720p image across the full 1080p display. Gamescope keeps the destination rectangle and skips FSR reconstruction and sharpening on that frame. On the handheld, FSR uses GPU composition for both paths so switching between a sharpened frame and a linear stretch takes the same display route. Nearest can also use display-plane scaling for its fallback. Detail can briefly look softer on a missed frame. The picture size, cursor and touch coordinates stay the same.

<details>
<summary>Check NPU use and frame pacing</summary>

After playing, run this as `deck`. The journal counts eligible presentations, completed NPU results used and basic stretches. The counters are cumulative for each compositor process. To measure a play session, subtract the starting totals from the ending totals for the same filter and divide the increase in NPU hits by the increase in eligible presentations. Repeated presentations of the same game frame can count separately.

```bash
journalctl --user -b -u gamescope-session.service --grep='Air 1S NPU (FSR|Nearest): frames'
```

Before starting the Gaming Mode worker, `./try-scaler.sh --fsr` in the built trial directory checks all four edge values at every pixel on the physical NPU. Run `./try-scaler.sh --slots` to exercise all three DMA-BUF pairs with fresh images, switch between FSR and Nearest, and reconnect. FSR uses all three available columns, so run hardware and private-worker benchmarks with the Gaming Mode worker stopped. `python3 test-pacing.py --fsr` runs a 720p animation on a private 60 Hz display and compares stock SDR Sharp, GPU FSR, NPU-assisted FSR and its disconnected fallback. `python3 test-pacing.py` exercises NPU Nearest. `python3 test-fullscreen.py` checks the four corners and compares the full 1080p images from both disconnected modes with the stock linear filter. It uses ffplay, ffmpeg and Bubblewrap. These tests use a private display.

</details>

A reboot restores the distro compositor. The plugin remains installed and reports that it needs the trial session. To remove the plugin and undo the launcher before rebooting, run `bash trial-qam.sh --restore` and re-enter Gaming Mode. The boot option for the accelerator has its own restore command below.

<a id="prepare-the-npu-on-this-steamos-image"></a>

<details>
<summary>Prepare the NPU on this SteamOS image</summary>

**Standalone trial only.** Skip this section when using `install.sh`. The installer manages a separate entry for either NPU option and preserves the original boot configuration. Remove both managed options before using the standalone helper to change or restore the default entry.

The tested 7840U has a Phoenix accelerator with PCI ID `1022:1502`. This image already supplies AMD firmware, the `amdxdna` driver and user access to the accelerator. Its default `amd_iommu=off` boot argument prevents the driver from binding.

For the first boot, open the SteamOS boot menu, choose the current image’s GRUB editor, remove just `amd_iommu=off` from the Linux command line, and boot the edited entry. From the prepared trial directory run the following commands.

```bash
./check-npu.sh
sudo python3 ./npu-boot.py enable
./try-scaler.sh --packed --frames 20
```

The boot helper verifies the Air 1S model and active EFI partition, saves the original GRUB file beside `grub.cfg`, and changes the default entry on the current image. It also enables direct commands on the running driver. The stock command-list path aborted the test workload on the tested kernel. The helper only recognizes the tested configuration. SteamOS image updates can replace it.

To restore the saved boot configuration, stop the trial first, run `sudo python3 ./npu-boot.py restore`, then reboot.

</details>

<a id="build-the-trial-and-copy-it-to-the-handheld"></a>

<details>
<summary>Build the trial and copy it to the handheld</summary>

Use an x86-64 Linux build computer with Docker, Git, a C compiler with static libc, pnpm, curl, GnuPG, rsync and SSH. The handheld needs Decky Loader, Podman and a configured sudo password. The commands below assume `air1s` is your SSH alias for the handheld's `deck` account. Run them from this directory.

```bash
out=$(mktemp -d)
keys=$(mktemp -d)
scp 'air1s:/usr/share/pacman/keyrings/holo*' "$keys/"
./build.sh "$out"
./build-gamescope.sh "$out" "$keys"

docker save air1s-npu-trial-runtime:local | ssh air1s 'podman load'
ssh air1s 'mkdir -p ~/air1s-npu-trial'
rsync -a "$out"/{query-npu,check-npu.sh,npu-boot.py,try-scaler.sh,frame-trial.py,fast.xclbin,fast.insts,fsr.xclbin,fsr.insts,test-fsr.py,test-slots.py,stripe.xclbin,stripe.insts,air1s_buffers.so,npu-worker.py,start-worker.sh,session-gamescope,gamescope-npu,trial-qam.sh,test-pacing.py,test-fullscreen.py,decky} air1s:air1s-npu-trial/
```

The final rsync command uses Bash or Zsh brace expansion. On the handheld, run `cd ~/air1s-npu-trial`, then follow the NPU preparation and trial instructions above. Keep that directory available while the trial runs. Signed packages from Valve’s SteamOS 3.9 mirrors supply the Gamescope SDK. The compiler and runtime containers are local build products. No proprietary firmware is bundled here.

</details>

<details>
<summary>GPU reconstruction and Castlevania frame pacing</summary>

At 1280×720 to 1920×1080, each GPU workgroup caches source pixels and NPU edge values for a 16×16 output tile. The original six-tile NPU worker provides the guide for the current game frame. The sharpening and color-management passes use their original shaders.

In two alternating comparisons with Castlevania focused at 60 Hz, each path had 2,400 eligible presentations and a concurrent sample of 2,400 game frame intervals.

| GPU reconstruction | Current-frame FSR hits | Full-screen stretches | 99th-percentile interval | Intervals over 25 ms | Mean GPU time per FSR composite |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 1,557 (64.9%) | 843 | 16.67 ms | 6 | 3.61 ms |
| Tiled | 1,840 (76.7%) | 560 | 16.67 ms | 5 | 3.74 ms |

Coverage rose from 67.8% to 79.7% in the first comparison and from 61.9% to 73.7% in the repeat. The GPU took about 0.13 ms longer per FSR composite. These timings establish higher coverage in this game and leave the cause of that change open. All three 1080p test patterns on the handheld matched the original reconstruction pixel for pixel. Input-to-display latency was not instrumented. The current-frame lookup and immediate full-screen fallback use the same code in both paths.

To compare the original reconstruction in an active trial, run `GAMESCOPE_WAYLAND_DISPLAY=gamescope-0 gamescopectl air1s_reconstruct_mode 0`. Use `1` to return to tiled reconstruction.

</details>

<details>
<summary>Experimental faster worker and the frame-pacing trade-off</summary>

The default build uses the six-tile worker. A tested twelve-tile variant reuses each slot’s XRT command, avoids per-frame CPU cache operations for buffers owned entirely by the GPU and NPU, and splits luminance conversion and edge detection across separate tiles. It produces the same 1080p RGB output on the changing test patterns.

On the 7840U, guide computation fell from 2.62 ms median to 1.70 ms (p95 from 2.98 to 1.74 ms). In a same-boot Castlevania comparison, its guide was used on 4,148/4,800 eligible presentations (86.4%), compared with 3,821/4,800 (79.6%) for the default. Frame intervals longer than 25 ms also rose from 218/4,800 to 306/4,800.

A stationary camera in the same animated 720p room made the pacing cost easier to see. Each row covers 1,200 eligible presentations and a concurrent sample of 1,200 game frame intervals.

| Worker | NPU-assisted FSR | Full-screen stretches | Intervals over 25 ms |
| --- | ---: | ---: | ---: |
| Default six tiles | 576 (48.0%) | 624 | 72 (6.0%) |
| Six tiles with command and cache optimizations | 978 (81.5%) | 222 | 156 (13.0%) |
| Twelve tiles with both optimizations | 1,024 (85.3%) | 176 | 170 (14.2%) |

Gamescope’s Vulkan timestamps in a separate sample measured 3.60–3.86 ms average GPU time per FSR composite and 1.96–2.19 ms per linear stretch. The FSR reconstruction pass accounted for 1.39–1.55 ms. The faster worker still uses the same-frame deadline and full-screen fallback. The default keeps the version with better observed gameplay pacing.

The optional source is saved in `experiments/npu-scaler/experimental-fast-worker.patch`. To reproduce it in a spare checkout, run `git apply experiments/npu-scaler/experimental-fast-worker.patch` from the repository root, then build the trial as documented above. The Gamescope binary is identical for both workers.

</details>

<details>
<summary>Implementation and test results</summary>

- The Gamescope patch adds `-F npu-nearest` (ID 6) and `-F npu-fsr` (ID 7). The plugin writes mode 0, 1 or 2 to a separate root-window property on the primary Gaming Mode display. Steam can keep updating its own saved scaling preference while the NPU is selected.
- When a supported game frame is ready, Gamescope copies it on the GPU into a linear image shared with the NPU. A background thread waits for GPU completion and requests the edge guide or scaled image from XRT. The GPU can read the NPU output directly. At presentation, Gamescope checks once for the exact game commit and filter. A late result triggers a full-screen stretch of that same game frame. Three pairs of images let the compositor keep using completed results while the worker prepares another. Each pair becomes reusable after GPU use finishes.
- FSR splits the 720p source into six 120-row bands. Two compute tiles in each of three Phoenix columns process the bands in parallel. Each tile reads its neighboring rows so the edge calculation agrees at band boundaries. The NPU writes four 16-bit edge values per pixel. Gamescope uses them for AMD EASU reconstruction, then applies RCAS sharpening.
- The worker allocates three input/output buffer pairs on the Phoenix NPU. It passes six Linux DMA-BUF descriptors to Gamescope over a private Unix socket, and Vulkan imports them as linear images. This removes both CPU frame copies. The worker runs in a rootless container with access to the Phoenix accelerator and a 128 MiB locked-memory limit. Only the selected kernel reserves tiles. The older shared-memory worker protocol remains available for comparisons. The launcher and session override live under `/run`. The Decky plugin lives under `~/homebrew/plugins/air1s-npu-scaler`.
- Three 21-frame runs on the 7840U matched the independent reference at every pixel, including band seams. From input in shared memory to a readable edge guide, median latency was 2.74–2.75 ms and p95 was 3.01–3.18 ms. The original two-tile implementation measured 7.18 ms median and 7.30 ms p95, including its staging copies. Neither measurement includes the compositor readback, final GPU work or scanout.
- With *Castlevania: Belmont’s Curse* focused at 720p on the built-in 60 Hz display, the original worker contributed to 132 of 2,400 eligible presentations (5.5%). The six-tile shared-buffer worker and consistent GPU composition supplied 436 of 3,000 (14.5%). Gamescope stretched the remaining 2,564. The output interval at p99 went from 66.66 ms to 16.67 ms. Intervals above 25 ms fell from 39/2,400 to 10/3,000. These windows sampled the running game and exclude worker startup. This mode adds no frame queue or wait for a late guide.
- Profiling the shared-memory transport found two compositor-side CPU copies costing 0.89 ms and 1.49 ms at the median. We tested the new DMA-BUF transport twice during one Castlevania session, switching back to the older transport between direct-buffer samples each time. Across both comparisons the NPU supplied 4,913/6,000 eligible presentations (81.9%) with direct buffers and 2,038/3,000 (67.9%) with CPU copies. Both had 16.67 ms p95 and 33.33 ms p99 presentation intervals. Intervals over 25 ms occurred on 69/6,000 (1.15%) and 68/3,000 (2.27%), respectively.
- In the first comparison, confirmed during active gameplay, successive hit rates were 67.4% (direct), 57.3% (copy) and 98.2% (direct). In the second they were 100%, 83.9% and 61.0%. The game moved between rooms during the session. An additional 3,000-presentation direct-buffer sample reached 99.2%, with four intervals above 25 ms. These counter windows measure eligible presentations in a running game, so neither a single window nor the pooled average predicts coverage in every scene. End-to-end input latency was not measured.
- On the private 60 Hz display the direct transport supplied 594/600 eligible FSR presentations, with no intervals above 25 ms among 766 measured. A 720p OpenGL pattern rendered through the direct and older transports produced identical 1080p RGB output, distinguishable from the stock linear stretch.
- Earlier private 60 Hz display tests counted 587 NPU results among 600 eligible presentations in each mode. Adding 50 ms to real worker replies gave 600 full-screen stretches with a 16.67 ms p95 interval. These tests exercise the deadline fallback. The hit rate in a game depends on when the game supplies its frame.
- In the offscreen EASU/RCAS image comparison, at least 99.12% of RGB channel values matched the FP32 reference exactly in each fixture. The largest difference was 3 levels on an 8-bit channel.
- In a 60 Hz virtual display on the Air 1S, the original synchronous scaler had a 33.33 ms p95 presentation interval. With background scaling, p95 was 16.67 ms and the NPU supplied 498 of the first 600 eligible composites. Stock nearest and a disconnected NPU also measured 16.67 ms p95. Game workload and the time available before each refresh determine NPU coverage.
- On one Air 1S, 60 packed frames matched the OpenCV nearest-neighbor reference pixel for pixel. Host-buffer to host-buffer time was 7.08 ms median and 7.50 ms p95. A separate live Gamescope test on a virtual display confirmed that the plugin backend enabled NPU scaling and returned to Pixel. These timings exclude final presentation. The bilinear reference design took 223.79 ms median and is available as a diagnostic.

The image test on the build host uses NumPy, PyOpenGL and Mesa EGL. Run `EGL_PLATFORM=surfaceless LIBGL_ALWAYS_SOFTWARE=1 python3 test-fsr-render.py /path/to/patched/gamescope` from this source directory. It compares 1080p RGB output against AMD’s FP32 EASU and RCAS shaders using random imagery and an edge-and-ramp pattern. The test uses the independent integer guide checked separately on the handheld.

</details>

## Credits

- AMD’s spatial FSR 1 reference supplies Edge-Adaptive Spatial Upsampling (EASU) and Robust Contrast-Adaptive Sharpening (RCAS). [AMD GPUOpen](https://gpuopen.com/fidelityfx-superresolution/) · [FSR source and license](https://github.com/GPUOpen-Effects/FidelityFX-FSR)
- Valve’s compositor, session interfaces and upstream source. [Gamescope](https://github.com/ValveSoftware/gamescope/tree/aa1b5879624dcc26efc21f57229ccca8e7809ae7)
- AMD and Xilinx’s Phoenix kernel interface, userspace runtime, compiler, IRON API and validation assets. [XDNA driver](https://github.com/amd/xdna-driver) · [XRT](https://github.com/Xilinx/XRT) · [MLIR-AIE](https://github.com/Xilinx/mlir-aie/tree/c0d1d98a97cc87e7571b0a931c118074e19410ed) · [LLVM-AIE](https://github.com/Xilinx/llvm-aie) · [VTD](https://github.com/Xilinx/VTD)
- The Decky community’s loader, plugin template, UI controls and build tools. [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader) · [Plugin template](https://github.com/SteamDeckHomebrew/decky-plugin-template)
- OpenCV and NumPy provide the pixel reference and host-side buffer checks. The small native adapter uses pybind11 to register the Python worker’s frame buffers with XRT. Podman runs the worker on SteamOS. [OpenCV](https://opencv.org/) · [NumPy](https://numpy.org/) · [Podman](https://podman.io/) · [pybind11](https://github.com/pybind/pybind11)
