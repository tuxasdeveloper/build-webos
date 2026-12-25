# build-webos

This repository contains the top level code that aggregates the various [OpenEmbedded](http://openembedded.org) layers into a whole from which [webOS Open Source Edition (OSE)](https://www.webosose.org/) images can be built.

## Build and run webOS OSE on Windows with WSL2

webOS OSE also runs as a native WSL2 distribution, with no QEMU or virtual machine image. The webOS compositor is a WSLg window, Chromium and the UI draw on the Windows GPU through Mesa's Direct3D 12 driver, systemd manages the services and audio plays through the default Windows output. The distribution is built from the same layers as the Raspberry Pi 5 and QEMU images, with the `wsl2` machine.

<table>
  <tr>
    <td><img src="docs/images/webos-wsl/webos-home.png" alt="webOS OSE home screen in a WSLg window"></td>
    <td><img src="docs/images/webos-wsl/webos-apps.png" alt="webOS OSE app launcher"></td>
  </tr>
  <tr>
    <td><img src="docs/images/webos-wsl/webos-settings.png" alt="webOS OSE Settings"></td>
    <td><img src="docs/images/webos-wsl/webos-youtube.png" alt="YouTube playing in webOS OSE"></td>
  </tr>
</table>

### What you need

- **To build:** a Linux x86-64 host that meets the [System Requirements](https://www.webosose.org/docs/guides/setup/system-requirements/). Chromium is built from source, so the first build takes many hours and a lot of disk space.
- **To run:** Windows with WSL 2.4.4 or newer (`wsl --version`), WSLg, and a GPU driver with WSL support. The image has been run on an Intel HD Graphics 630.

### 1. Build the image on Linux

``` bash
$ git clone https://github.com/tuxasdeveloper/build-webos.git
$ cd build-webos
$ git checkout -t origin/Wrynose

$ sudo scripts/prerequisites.sh
$ ./mcf -p 0 -b 0 wsl2

$ source oe-init-build-env
$ MACHINE=wsl2 bitbake webos-image
```

The `wsl2` machine builds on top of `qemux86-64`, so the image keeps that name. It builds in its own `BUILD-wsl2` folder, so a QEMU build in the same checkout keeps its image in `BUILD`. When the build finishes, `BUILD-wsl2/deploy/images/wsl2/` contains the two files you need:

- `webos-image-qemux86-64.tar.gz`: the root file system of the distribution
- `setup-webos-wsl.ps1`: the Windows installer

### 2. Install on Windows

Copy both files into one folder on the Windows machine and run, in PowerShell:

``` powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\setup-webos-wsl.ps1
```

The script installs the distribution as `webOS` with systemd, adds a webOS OSE icon to the Start menu and Windows Terminal, and creates the **webOS OSE (GUI)** shortcut. Use that shortcut to start the GUI. To replace an existing installation, add `-Force`.

### 3. Use it

- Press **F11** to toggle fullscreen. The webOS screen scales to the window, so the Home gesture (drag up from the bottom edge) stays at the visible bottom in a window, maximized or fullscreen.
- Sound plays through the default Windows audio device, and the webOS volume and mute controls work.
- SSH (port 2222) and the `ares` CLI work from Windows; see the guide below.

The [WSL2 guide](docs/WSL.md) covers the installer options, SSH keys, the `ares` CLI, the browser and YouTube, and troubleshooting.

## YouTube TV

The image for `raspberrypi5` and `qemux86-64` includes YouTube TV as a native app, built from [Cobalt](https://github.com/youtube/cobalt) with the webOS port in [cobalt-webos](https://github.com/tuxasdeveloper/cobalt-webos). The [build steps below](#how-to-build-a-webos-ose-image) include it, with nothing to prepare by hand. The first build needs the network to fetch Cobalt's source and its prebuilt core.

| App list | Account page | Video |
|---|---|---|
| ![webOS app list with YouTube (Cobalt)](https://raw.githubusercontent.com/tuxasdeveloper/cobalt-webos/main/docs/images/app-list.jpg) | ![YouTube TV account page](https://raw.githubusercontent.com/tuxasdeveloper/cobalt-webos/main/docs/images/account.jpg) | ![A video playing full screen](https://raw.githubusercontent.com/tuxasdeveloper/cobalt-webos/main/docs/images/video.jpg) |

Screenshots from a QEMU virtual machine. The video is [Big Buck Bunny](https://peach.blender.org), © Blender Foundation, CC BY 3.0.

- It plays H.264, VP8, VP9, AAC and Opus, decoded on the CPU: up to 1080p at 60 fps on the Raspberry Pi 5 and 720p at 30 fps on x86-64. There is no DRM.
- To leave it out, set `WEBOS_YOUTUBE_COBALT = "0"` in `webos-local.conf`.
- The core is Cobalt's QA build. Check its redistribution terms before you ship an image with it.

How it works and what was measured: [YouTube TV on webOS OSE](docs/YOUTUBE-COBALT.md).

## Prerequisites

Before you begin, make sure that you prepare the target device and systems that meet the [System Requirements](https://www.webosose.org/docs/guides/setup/system-requirements/).

## How to Build a webOS OSE Image

To build a webOS OSE image, refer to [Building webOS OSE](https://www.webosose.org/docs/guides/setup/building-webos-ose/)

If you are already familiar with building webOS OSE, check the following quick summary:

``` bash
# Download this repository
$ git clone https://github.com/tuxasdeveloper/build-webos.git
$ cd build-webos
$ git checkout -t origin/<branch of the latest webOS OSE version>

# Install and configure the build
$ sudo scripts/prerequisites.sh
$ ./mcf -p 0 -b 0 qemux86-64

# Start to build
$ source oe-init-build-env
$ bitbake webos-image
```

> **Note**: See also [Flashing webOS OSE](https://www.webosose.org/docs/guides/setup/flashing-webos-ose/).

To run the `qemux86-64` image with GPU acceleration, see the [QEMU guide](docs/QEMU.md). On a host with more than one GPU, web apps stay black unless QEMU draws on a supported GPU.

## Copyright and License Information

Unless otherwise specified, all content, including all source code files and documentation files in this repository are:

Copyright (c) 2008-2024 LG Electronics, Inc.

All content, including all source code files and documentation files in this repository except otherwise noted are: Licensed under the Apache License, Version 2.0 (the "License"); you may not use this content except in compliance with the License. You may obtain a copy of the License at

http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software distributed under the License is distributed on an "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied. See the License for the specific language governing permissions and limitations under the License.

SPDX-License-Identifier: Apache-2.0

## How to Download Source Codes and Licenses

If you *ONLY* want to check the source codes and those license information, enter the following commands:

``` bash
# Download this repository
$ git clone https://github.com/tuxasdeveloper/build-webos.git
$ cd build-webos
$ git checkout -t origin/<branch of the latest webOS OSE version>

# Install and configure the build
$ sudo scripts/prerequisites.sh
$ ./mcf -p 0 -b 0 qemux86-64

# Download source codes and licenses
$ source oe-init-build-env
$ bitbake --runall=patch webos-image
```

You can check the source codes and licenses under the `BUILD/work` directory.
