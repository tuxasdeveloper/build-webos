# webOS OSE on QEMU x86-64

## Build

```bash
source oe-init-build-env
MACHINE=qemux86-64 bitbake webos-image
ls -lh BUILD/deploy/images/qemux86-64/webos-image-qemux86-64*.wic.vmdk
```

A WSL2 build in the same checkout uses its own `BUILD-wsl2` folder, so it does not delete this image.

## Run with GPU acceleration (virgl)

The image uses QEMU's `virtio-vga-gl` device. The guest's Mesa `virgl` driver sends OpenGL calls to the host, and QEMU draws them on a host GPU. The guest kernel shows `features: +virgl` in `dmesg` when this works.

Start QEMU with an SDL window:

```bash
runqemu BUILD/deploy/images/qemux86-64/webos-image-qemux86-64.qemuboot.conf \
    kvm slirp sdl gl snapshot
```

SSH reaches the guest at `ssh -p 2222 root@127.0.0.1` (no password). The home screen appears about 30 seconds after boot.

## Choose the host GPU

QEMU draws virgl on a host GPU, and the web apps work only on some GPUs. On a host with more than one GPU, check which one QEMU uses.

- **`sdl gl` or `gtk gl`:** QEMU draws through a desktop window, so it uses the GPU that drives your desktop.
- **`egl-headless`:** QEMU opens a render node itself. Without a `rendernode=` option it takes the first `renderD*` node it can open, in directory order (`ls -U /dev/dri`), not in number order. That may not be the desktop GPU.

When QEMU draws on an unsupported GPU, the compositor and Flutter apps still render, but every web app (home screen, launcher, notifications, volume) stays black. The WebAppMgr log (`journalctl -u webapp-mgr`) shows:

```
Failed to load GLES library: /usr/lib/libGLESv2.so: cannot open shared object file: No such file or directory
ContextResult::kFatalFailure: Failed to create shared context for virtualization.
GpuChannel: Failed to create SharedImageStub
```

The missing library is not the cause. On a working GPU the same image logs no GL errors. The section below explains why.

To see which GPU each render node belongs to:

```bash
for n in /sys/class/drm/renderD*; do
    echo "$(basename $n) $(basename $(readlink -f $n/device)) $(basename $(readlink $n/device/driver))"
done
```

To see which GPU your desktop uses, list the `/dev/dri` files that the compositor (`gnome-shell`, `kwin_wayland` or `Xwayland`) has open:

```bash
ls -l /proc/$(pgrep -x gnome-shell)/fd | grep /dev/dri
```

### Tested GPUs

| Host GPU | Kernel driver | Web apps |
| --- | --- | --- |
| Intel Arrow Lake | `i915` | Work |
| NVIDIA GeForce RTX 5060 Ti | `nvidia` (proprietary) | Black |
| AMD Radeon AI PRO R9700 (Navi 48) | `amdgpu` | Not tested: the card was in a failed state |

### Why the host GPU matters with virgl

virgl hides the host GPU from the guest: the guest always sees a `virtio-gpu` device and uses Mesa's `virgl` driver. The host still does the drawing. QEMU's `virglrenderer` turns the guest's commands back into OpenGL calls and runs them on a host OpenGL driver, so the guest can only use what that driver provides.

That host driver comes from the Mesa that the build makes (`mesa-native`), because `runqemu` runs the build's own QEMU. It does not use the host's Mesa or the NVIDIA EGL library. `mesa-native` has drivers for Intel, AMD and software rendering, but none for the proprietary NVIDIA driver. On an NVIDIA node QEMU's log shows `pci id for fd …: 10de:…, driver (null)` and `kmsro: driver missing`, and Mesa falls back to `llvmpipe`, which renders on the host CPU.

The GL renderer string in the guest shows which host driver is behind virgl:

| Host GPU | Guest `GL_RENDERER` | Guest `GL_VERSION` |
| --- | --- | --- |
| Intel | `virgl (Mesa Intel(R) Graphics (ARL))` | OpenGL ES 3.2 Mesa 26.0.5 |
| NVIDIA | `virgl (LLVMPIPE (LLVM 22.1.8, 256 bits))` | OpenGL ES 3.2 Mesa 26.0.5 |

Both offer OpenGL ES 3.2, and GLES2 and GLES3 contexts can be created on both. The difference is in Chromium: it treats an `llvmpipe` renderer as software rendering and turns GPU acceleration off. On NVIDIA the web app renderers run with `--disable-gpu-compositing`. Chromium's software fallback then looks for `/usr/lib/libGLESv2.so`, which the image does not have, and the GPU channel fails. On Intel no renderer has that flag and no GL error is logged.

Adding a `/usr/lib/libGLESv2.so` link does not help: Chromium then loads Mesa through its software path and context creation fails with `EGL_BAD_ATTRIBUTE`.

AMD should work through Mesa's `radeonsi` driver, which `mesa-native` includes, but this has not been tested. If opening the AMD node fails with `Invalid argument` and the kernel log (`journalctl -k`) shows `Failed to exit BACO state` or `PSP resume failed`, the card did not wake from power saving and needs a host reboot.

## Run headless on a chosen GPU

`runqemu ... egl-headless` has no option for the render node, so QEMU picks one itself. To pick the GPU, start QEMU yourself:

1. Run `runqemu` once with `egl-headless` and copy the `qemu-system-x86_64` command it prints.
2. In that command, change `-display egl-headless,show-cursor=on` to `-display egl-headless,rendernode=/dev/dri/renderD129,show-cursor=on`, using the render node of a GPU that works. Add `-vnc 127.0.0.1:7` to view the screen with a VNC client on port 5907.
3. Before running it, set the two Mesa paths that `runqemu` normally sets. Without them QEMU stops with `egl: gbm_create_device failed`.

```bash
L=BUILD/work/x86_64-linux/qemu-helper-native/1.0/recipe-sysroot-native/usr/lib
export LIBGL_DRIVERS_PATH=$PWD/$L/dri GBM_BACKENDS_PATH=$PWD/$L/gbm
```

## Restarting WebAppMgr

`systemctl restart webapp-mgr` closes the running web apps, and nothing launches them again, so the screen goes black. Reboot the guest instead, or launch the apps again.
