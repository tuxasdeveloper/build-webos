# Changelog

Changes in the `wrynose` branch of this build-webos fork and of the
`wrynose` branch of
[tuxasdeveloper/meta-webosose](https://github.com/tuxasdeveloper/meta-webosose),
relative to upstream webOS OSE (build 843, Yocto 5.0 Scarthgap).
See [BUILD-AND-RUN.md](BUILD-AND-RUN.md) for how to build and flash.

## Unreleased

### Raspberry Pi (3, 4 and 5)
- Settings has new **Sound** and **System** tabs, from
  [tuxasdeveloper/com.webos.app.settings](https://github.com/tuxasdeveloper/com.webos.app.settings).
  Sound lets you choose the audio output and input and set the volume and mute.
  System has Reboot and Shut Down.
- The Wi-Fi list and the IP address in Settings work again. The network
  adapter service no longer stops in a restart loop when the USB Ethernet
  driver (`cdc_ether`) is missing. USB Ethernet adapters are supported on
  every Pi, not only the Pi 4.
- Kernel modules for Wi-Fi (`brcmfmac-cyw`), USB Ethernet and HDMI audio are
  installed on every Pi.
- HDMI audio works with the full KMS driver: audiod knows the vc4 HDMI sound
  cards.
- The screen mode follows the UI size (1920x1080) instead of the monitor's
  preferred mode. This fixes a seam and slow drawing on ultrawide monitors.

### Raspberry Pi 5
- New `raspberrypi5` machine that boots to the webOS home screen in about
  25 seconds, with video and YouTube playback, Wi-Fi, Ethernet and HDMI sound.
- Full KMS display driver (`vc4-kms-v3d`), with vc4 and v3d built as modules.
- The HDMI DDC driver (`i2c-brcmstb`) is installed and loaded at boot. Without
  it there was no display, and every boot waited 90 seconds for one.
- 4 KiB kernel pages, so DB8 no longer crashes.
- Sound follows the HDMI port the monitor is plugged into (HDMI0 first).

### QEMU (qemux86-64)
- The UI boots on QEMU with virgl: fixed output format, mode and display
  settings.
- Swipe-to-home works over apps.

### Port to Yocto 6.0 (Wrynose)
- Layer pins moved to Yocto 6.0 (Wrynose) and BitBake 2.18. meta-qt6 uses the
  public 6.8 branch.
- Removed the backports and meta-acrn layers. Updated the mcf templates for
  Wrynose.
- Recipes ported to Wrynose: renames, UNPACKDIR, patch refreshes, GCC 15,
  Clang 22, CMake 4, Boost 1.90 and Qt 6.8.
- npm dependencies are fetched as checksum-pinned tarballs.
- Upgrades: pulseaudio 17.0, tensorflow-lite 2.22.0, armnn 26.12,
  arm-compute-library 53.3.3, node-red 5.0.10, telegraf 1.39.3, fluentbit
  5.0.2 and others.
- Fixes for crashes and errors found while testing:
  - Settings closed with a SyntaxError at launch
  - WebAppMgr aborted at start
  - ntp crashed
  - video playback stopped
- Cleared build warnings: missing whitespace in assignments, GStreamer
  version and clock group warnings.
