# Building and running webOS OSE on Yocto 6.0 "Wrynose"

This checkout builds webOS OSE for two machines:

| Machine | Use |
|---|---|
| `qemux86-64` | Test in QEMU on a PC (KVM + virgl GPU) |
| `raspberrypi5` | Raspberry Pi 5 |

The layers come from `weboslayers.py`. `meta-webosose` is taken from the
`wrynose` branch of `github.com/tuxasdeveloper/meta-webosose`.

## 1. Prerequisites

- Ubuntu with the Yocto host packages: `sudo scripts/prerequisites.sh`
- Hundreds of GB of free disk (this checkout, with downloads and shared state for two machines,
  uses about 390 GB) and plenty of RAM. Chromium (`webruntime-clang`)
  is the slowest and heaviest recipe. A first full build of one machine takes
  several hours.
- For the QEMU GUI: KVM (`/dev/kvm`) and a desktop session with GL.

## 2. Get the sources

```bash
git clone https://github.com/tuxasdeveloper/build-webos.git
cd build-webos
git checkout wrynose             # the default branch
./mcf -p 0 -b 0 qemux86-64      # fetches and configures the layers
```

`mcf` is run once for the first machine. The same checkout builds both machines.

## 3. Local build settings

Put machine-specific limits in `webos-local.conf` (top of the repo, not committed).
To build with layers of your own, list them in `weboslayers-local.py` (same place and format as `weboslayers.py`,
not committed) and run `./mcf` again.
Example for a 24-core, 30 GB host:

```
BB_NUMBER_THREADS = "6"
PARALLEL_MAKE = "-j 8"
BB_PRESSURE_MAX_MEMORY = "10000"
INHERIT += "rm_work"            # delete each recipe's work dir once built
```

Higher parallelism ran this 30 GB host out of memory while linking Chromium.

## 4. Build

Choose the machine with `MACHINE` and build the image:

```bash
source oe-init-build-env
MACHINE=qemux86-64 bitbake webos-image      # QEMU image
MACHINE=raspberrypi5 bitbake webos-image    # Raspberry Pi 5 image
```

If you build both, run them one after the other: one bitbake server per build directory.
Do not edit recipes in the layers while a build is running, or bitbake stops with
basehash errors. Edit in a separate checkout and copy the files in afterwards.

Output:

- `BUILD/deploy/images/qemux86-64/webos-image-qemux86-64-master-<date>.wic.vmdk`
- `BUILD/deploy/images/raspberrypi5/webos-image-raspberrypi5-master-<date>.wic.bz2` and `.wic.bmap`
  (flash to an SD card). Each build rewrites the files in the deploy folder; copy the image
  elsewhere if you want to keep it.

## 5. Run in QEMU

The QEMU defaults are set in `meta-webos/classes/webos_image.bbclass`: 2 GB of RAM,
a SCSI disk, a USB tablet and keyboard, and a 1920x1080 virtio-vga GPU.

```bash
source oe-init-build-env
MACHINE=qemux86-64 runqemu \
  BUILD/deploy/images/qemux86-64/webos-image-qemux86-64-master-<date>.wic.vmdk \
  kvm slirp sdl gl snapshot
```

- Name the `.wic.vmdk` file explicitly. With only the `.qemuboot.conf` file,
  `runqemu` can pick an older disk image left in the deploy folder.
- `sdl gl` uses virgl through the host GPU. `snapshot` leaves the image unchanged.
- SSH: `ssh -p 2222 root@127.0.0.1` (the port is forwarded by `slirp`; no password).
- Boot takes about 15 seconds to the home launcher on KVM.

Using the UI in QEMU:

- Open the launcher: swipe up from the bottom edge of the screen, or press the Super key.
- Settings: F1.

## 6. Raspberry Pi 5

Write the image to an SD card. Check the device name with `lsblk` first, and unmount its partitions:

```bash
cd BUILD/deploy/images/raspberrypi5
sudo bmaptool copy webos-image-raspberrypi5-master-<date>.wic.bz2 /dev/sdX
# without bmap-tools:
bzcat webos-image-raspberrypi5-master-<date>.wic.bz2 | sudo dd of=/dev/sdX bs=4M conv=fsync status=progress
```

Tested on a Raspberry Pi 5 (8 GB) with an HDMI monitor: boot to the home launcher in about
25 seconds (about 7 seconds to `multi-user.target`), video and YouTube play, Ethernet works.
The first boot takes longer, because webOS creates the var, db and media partitions.

- SSH: `ssh root@<pi-address>` (no password). It answers about a minute after the UI on the first boot.
- The UI runs at 1920x1080 on any monitor that offers that mode.
- Boot messages on HDMI: add `console=tty1` to `cmdline.txt` on the boot partition. The screen
  freezes for a moment when vc4 takes over from the firmware framebuffer, then the UI starts.
- The root partition is mounted with `rootflags=noload` (no ext4 journal replay): changes made to
  `/` on a running board can be lost at the next boot. `/etc` is an overlay on the media partition
  that is mounted after early boot, so files in `/etc/modules-load.d` are not seen by
  `systemd-modules-load`; use `/usr/lib/modules-load.d`.

Pi 5 settings in `meta-webos-raspberrypi` (why each is needed):

| Setting | Why |
|---|---|
| `VC4DTBO = "vc4-kms-v3d"` | The Pi 5 has no firmware KMS; `vc4-fkms-v3d` (used for older Pis) gives no display. |
| `[pi5]` in `config.txt`: `max_framebuffers=2`, `disable_fw_kms_setup=1` | As in Raspberry Pi OS. |
| `CONFIG_DRM_VC4=m` (`vc4-module.cfg`) | Built-in vc4 binds before the BCM2712 IOMMU is ready and the boot hangs ("late IOMMU probe"). |
| 4 KB pages (`pagesize-4k.cfg`, kernel `6.18.33-v8`) | DB8 preloads jemalloc, which crashes with SIGBUS on the default 16 KB-page Pi 5 kernel. |
| Modules `vc4`, `v3d`, `i2c-brcmstb`, `snd-soc-hdmi-codec`, `brcmfmac-cyw` | `webos-rpi.inc` installs modules one by one. Without `i2c-brcmstb` (HDMI DDC) vc4 never finishes and `surface-manager-daemon` waits 90 s for a display; without `brcmfmac-cyw` there is no `wlan0`. |
| `i2c-brcmstb` in `KERNEL_MODULE_AUTOLOAD` | Loaded with vc4 from `/usr/lib/modules-load.d`; udev did not load it in time. |
| `WEBOS_COMPOSITOR_MODE_FROM_GEOMETRY=1` (`auto-luna-surface-manager.bbappend`) | Sets the HDMI mode to the 1920x1080 UI size instead of the monitor's native mode (for example 2560x1080), which left a seam. |
| Wi-Fi firmware links | Left to meta-raspberrypi, which points them at `cypress/cyfmac43455-sdio-standard.bin`. |

## 7. Changes in this branch that matter when running

- Updated components: node-red 5.0.10, telegraf 1.39.3, pulseaudio 17.0, tensorflow-lite 2.22.0
  (XNNPACK is built in; the separate `xnnpack` recipe is removed), ComputeLibrary 53.3.3,
  armnn 26.12 and others. See `git log` in `meta-webosose`.
- QEMU display fixes: XRGB framebuffer format (virtio-gpu rejects ARGB) and a fixed screen mode
  taken from the configured geometry, so the screen no longer follows the QEMU window size.
  `luna-surfacemanager`'s `eglfs_kms_webos.env` reads `WEBOS_COMPOSITOR_OUTPUT_FORMAT` and
  `WEBOS_COMPOSITOR_MODE_FROM_GEOMETRY`; on QEMU machines `auto-luna-surface-manager` sets both
  in `/etc/surface-manager.d/product.env`, and on the Raspberry Pi 5 it sets `WEBOS_COMPOSITOR_MODE_FROM_GEOMETRY`.
- protobuf no longer depends on jsoncpp (only its conformance tests used it), which fixes the
  `wam-clang` sysroot clash with `jsoncpp-clang`.
- Swipe-up-to-home fix: `TouchHotspot.qml` checks the swipe distance on release, because the
  QEMU USB tablet does not deliver move events while the button is held.

## 8. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| Only boot text, no UI | Not using the new image or no GL: use `sdl gl`, 1920x1080, and check `journalctl -b` for page-flip errors. |
| Emergency mode at boot | The disk must be SCSI/SATA (`/dev/sda`); the image's fstab expects it. |
| Swipe from the bottom does nothing | The screen size differs from the UI size. Check `journalctl -b | grep "apply output geometry"`. |
| `basehash` errors | A recipe changed while bitbake was running. Re-run the build. |
| Pi 5: only the four Raspberry Pi logos | Boot messages go to serial only. Add `console=tty1` to `cmdline.txt` to see them on HDMI. |
| Pi 5: screen freezes at about 2 s, UI after 90 s or never | vc4 is waiting for HDMI DDC: check `lsmod | grep i2c_brcmstb` and `cat /sys/kernel/debug/devices_deferred` (mount debugfs first). |
| Pi 5: DB8 services fail with `status=7/BUS` | The kernel uses 16 KB pages. The 4 KB-page kernel reports `6.18.33-v8` in `uname -r`. |
| Pi 5: no `wlan0` | `dmesg | grep brcmf`: firmware error -2 means a broken firmware link; `mod=cyw: failed` means `brcmfmac-cyw` is missing. |
