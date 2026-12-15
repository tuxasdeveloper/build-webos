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
git checkout Wrynose
./mcf -p 0 -b 0 qemux86-64      # fetches and configures the layers
```

`mcf` is run once for the first machine. The same checkout builds both machines.

## 3. Local build settings

Put machine-specific limits in `webos-local.conf` (top of the repo, not committed).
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
- `BUILD/deploy/images/raspberrypi5/webos-image-raspberrypi5-*.wic.*` (flash to an SD card).
  The Pi 5 build was paused part-way through Chromium when this was written, so no Pi 5 image exists yet.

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

Write the `.wic.*` image to an SD card (for example with `bmaptool` or Raspberry Pi Imager) and boot.
Hardware testing of this image has not been done from this checkout.

## 7. Changes in this branch that matter when running

- Updated components: node-red 5.0.10, telegraf 1.39.3, pulseaudio 17.0, tensorflow-lite 2.22.0
  (XNNPACK is built in; the separate `xnnpack` recipe is removed), ComputeLibrary 53.3.3,
  armnn 26.12 and others. See `git log` in `meta-webosose`.
- QEMU display fixes: XRGB framebuffer format (virtio-gpu rejects ARGB) and a fixed screen mode
  taken from the configured geometry, so the screen no longer follows the QEMU window size.
  `luna-surfacemanager`'s `eglfs_kms_webos.env` reads `WEBOS_COMPOSITOR_OUTPUT_FORMAT` and
  `WEBOS_COMPOSITOR_MODE_FROM_GEOMETRY`; on QEMU machines only, `auto-luna-surface-manager` sets
  them in `/etc/surface-manager.d/product.env`. Other machines (Raspberry Pi 5) are unchanged.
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
