# YouTube on webOS OSE with Cobalt 27 and Starboard 18

Implementation handoff · 22 December 2026 · Planning only

Use Google's [Starboard porting guide](https://developers.google.com/youtube/cobalt/docs/starboard/porting) as the implementation checklist. Sections 2–4 below follow its platform setup, module sequence and verification steps. The commands describe future work. No port, build or device test has been performed for this plan.

## 1. Outcome and boundaries

Build a native webOS OSE TV app that SAM (System and Application Manager) launches from Home. The app runs the YouTube TV experience in Cobalt, owns a webOS Wayland card, accepts remote input and plays video with synchronized HDMI audio. Prove the first end-to-end stream on Raspberry Pi 5. Use QEMU for fast regression checks. This targets this Yocto distribution, outside the scope of installing apps on retail LG TVs.

Proposed defaults to keep the change reversible

- Use app ID and recipe name `com.webos.app.youtube.cobalt`, title **YouTube (Cobalt)** for development and a neutral development icon. Check ID availability and permitted branding before distribution.
- Opt in per machine. Preserve `com.webos.app.test.youtube`, Home, WAM and the current media stack. Do not redirect the old icon or remove the old recipe. Verify the new process and window belong to the new ID.
- First milestone is signed-out navigation and public, unencrypted playback where the service permits it. Keep separate results for local media, a real YouTube session and distribution readiness. A working test clip alone does not complete the request.
- Use the official Evergreen core with a webOS-built loader and Starboard. Confirm YouTube device eligibility, approved endpoint, identity, redistribution terms and partner access early. Track sign-in, protected content, production updates, certification and branding separately. Never fabricate device credentials, copy another device's identity or disable TLS checks. If service access is denied, retain the exact sanitized error and continue platform tests.

### Baseline to reproduce

| Item | Starting point |
|---|---|
| Build repository | Wrynose, Yocto 6.0. Read [BUILD-AND-RUN.md](../BUILD-AND-RUN.md). `weboslayers.py` currently selects `meta-webosose` at `0d6948f4`. Check actual revisions before editing. |
| Targets | `qemux86-64` → GN x64, `raspberrypi5` → expected arm64. Confirm ELF class, endianness, libc and ABI on both. |
| Cobalt source | `git@github.com:youtube/cobalt.git`, [27.lts.30](https://github.com/youtube/cobalt/releases/tag/27.lts.30), commit `bfcce9d91fc7c9da5083a071314d27be49874031`. Treat as a reproducible candidate. Verify support before release. |
| Core | Evergreen 7.30.2, SB18. Start with the uncompressed QA CRX for each ABI. Verify the release manifest, integrity and authorization before packaging. |
| App examples | Relative to `meta-webosose/meta-webos/`, inspect `recipes-webos/test-apps/com.webos.app.test.youtube.bb`, `recipes-core/packagegroups/packagegroup-webos-testapps.bb`, `classes/webos_lvgl_app.bbclass` and `recipes-webos/lvgl-webos/lvgl-webos_1.0.0.bb`. The test app depends on the prerelease and webos-media selections. The LVGL class adds an LVGL dependency, so use its metadata patterns independently. |

### Preflight and protection of existing builds

- [ ] Record both repositories' status and revisions, machine configuration, WEBOS_SLIM, DISTRO_FEATURES, image manifest, free disk and RAM. Check for active builds before editing. Keep the port checkout outside the build tree. Use separate Yocto output directories for experiments where possible.
- [ ] From the build root run the following for each machine in turn. Local configuration can redirect TMPDIR to SSD storage. Locate artifacts from the resolved variables.

```bash
source oe-init-build-env
export MACHINE=raspberrypi5
for name in TARGET_ARCH TUNE_FEATURES TCLIBC TMPDIR DEPLOY_DIR_IMAGE DISTRO_FEATURES WEBOS_SLIM; do
    bitbake-getvar "$name"
done
bitbake-getvar -r webos-image IMAGE_INSTALL
```

- [ ] Copy known-good images, manifests, boot metadata and matching bmap files outside deploy storage before rebuilding. Avoid `bitbake -n webos-image` and `bitbake -g webos-image` here. Stale task cleanup can remove prior deploy outputs. Use getvar or `bitbake -e` for inspection. Serialize builds, avoid editing layers during BitBake and start with conservative compile/link concurrency.
- [ ] Boot the existing Pi image. Capture a working native app's process identity, surface properties, compositor globals, audio route, network, time and available memory. Record current test-app behavior if installed. Prefer wired networking for repeatable media tests.

## 2. Establish the port and toolchain (guide steps 1–4)

### 2.1 Isolate upstream behavior

Follow [Linux setup and Evergreen instructions](https://developers.google.com/youtube/cobalt/docs/development/setup-linux) for host prerequisites and depot_tools. Record its revision and disable automatic drift for repeat builds. In a new empty directory with authorized GitHub SSH access run

```bash
git clone --single-branch --branch 27.lts.30 git@github.com:youtube/cobalt.git src
gclient config --name=src https://github.com/youtube/cobalt.git
cd src
test "$(git rev-parse HEAD)" = bfcce9d91fc7c9da5083a071314d27be49874031 || exit 1
gclient sync --no-history --revision "src@$(git rev-parse HEAD)"
git rev-parse HEAD
gclient revinfo -a > ../cobalt-dependencies.txt
cobalt/build/gn.py -p evergreen-x64 -c qa --no-rbe
autoninja -C out/evergreen-x64_qa loader_app
```

Verify the final SHA again. Fetch `cobalt_evergreen_7.30.2_x64_sbversion-18_qa.crx` from the linked release. Follow the matching unpack and staging procedure. Inspect generated `cobalt_loader.py` for library paths, switches, data files, crash handler and working directory. Launch it on a supported Linux desktop with a controlled HTTPS page and record a baseline. Repeat with the approved TV endpoint. The desktop X11 result only establishes upstream behavior. Keep Python and depot_tools on the host.

### 2.2 Source ownership and registration

Keep port sources in a versioned downstream fork or patch series against the pinned checkout. Keep the cross-build recipe and app packaging in meta-webosose. Prefer a small registration patch and a separately reviewable platform directory. Proposed Cobalt tree

```text
third_party/starboard/webos/
  shared/                         Application, Wayland, EGL, input, audio, media, paths, LS2
  x64/                            QEMU configuration
  arm64/                          Pi configuration
cobalt/build/configs/webos-x64/args.gn
cobalt/build/configs/webos-arm64/args.gn
starboard/build/platforms.py      register both names and relative paths
cobalt/build/gn.py                extend _COBALT_STARBOARD_PLATFORMS
```

- [ ] Map `webos-x64` to `third_party/starboard/webos/x64` and similarly for arm64. Use one variant per distinct ABI/binary. Compare `starboard/stub`, [Linux shared](https://github.com/youtube/cobalt/blob/27.lts.30/starboard/linux/shared/BUILD.gn), and the pinned Evergreen and RDK configurations. Reuse POSIX and pthread code. Exclude X11 session, X input and desktop window dependencies.
- [ ] Base GN settings on `cobalt/build/configs/evergreen_common.gn`. Trace imported defaults, platform selection, loader toolchain and Starboard implementation separately. The stock [arm64 args](https://github.com/youtube/cobalt/blob/27.lts.30/cobalt/build/configs/evergreen-arm64/args.gn) select `starboard/no_platform`. Provide the actual webOS path and target CPU. Inspect `cobalt/app/cobalt_switch_defaults_starboard.cc`. Preserve the Starboard Ozone path and implement Wayland beneath it. Verify generated dependencies instead of assuming a Chromium Wayland flag implements Starboard.
- [ ] Create every file below in **both** variant directories. Share bodies where practical.

| File | Implementation and check |
|---|---|
| `atomic_public.h` | Include compatible shared atomic definitions. Exercise pointer-width operations. |
| `configuration_public.h` | Set API, CPU, byte order, word size, alignment and platform capabilities consistently with headers and target compiler. |
| `BUILD.gn` | Select shared and architecture sources, generated protocol code, platform libraries, test targets and exports. Resolve every required symbol exactly once. |
| `platform_configuration/BUILD.gn` | Wire architecture-specific compiler definitions, includes and dependencies to the correct GN targets. |
| `platform_configuration/configuration.gni` | Select supported features, toolchains, fonts and `sabi_path`. Compare with `starboard/build/config/base_configuration.gni`. |
| `toolchain/BUILD.gn` | Define target Clang and linker, archiver and sysroot. Keep host generators native. |
| SABI reference | Locate matching v18 JSON under `starboard/sabi` for x64 SysV and ARM64. Check the actual ABI against [Starboard ABI guidance](https://github.com/youtube/cobalt/blob/27.lts.30/starboard/doc/starboard_abi.md). Stop on mismatch and resolve compatibility before loading a core. |

### 2.3 Cross-build proof

- [ ] Start with the image SDK or a recipe devshell. Compare `recipes-webos/chromium/webruntime-clang_120.bb` and its includes for Yocto integration. Keep Cobalt's own dependency revisions. Map target triple, tune, sysroot, compiler runtime, C++ ABI, linker and pkg-config paths explicitly. Separate native GN, Ninja, Python, wayland-scanner and host snapshot tools from target binaries.
- [ ] Use the following as **post-registration** commands. The stock [GN wrapper](https://github.com/youtube/cobalt/blob/27.lts.30/cobalt/build/gn.py) regenerates args.gn and ignores inline --args. Generate reproducible settings through checked-in configs and recipe inputs.

```bash
platform=webos-arm64    # repeat for webos-x64
cobalt/build/gn.py -p "$platform" -c qa --no-rbe
out="out/${platform}_qa"
gn args "$out" --list --short
ninja -C "$out" -t targets all | grep -E 'loader_app|crashpad_handler|starboard|nplb'
```

Build the discovered loader, crash handler, platform library and NPLB targets. Confirm actual output names and runtime dependencies with GN and `readelf -h -l -d`. Reject host RPATHs, unintended X11 dependencies, wrong ELF interpreters and missing symbols. Inspect a verbose cross-compile line per architecture. Run a minimal platform test on each target before packaging the full core.

## 3. Implement Starboard in dependency order (guide step 5)

Maintain a function inventory from the pinned headers, `starboard/shared/stub` and selected GN sources. For every module record upstream reuse, webOS implementation, optional unsupported feature or outstanding stub. Run focused NPLB tests after each row. Keep startup and media paths free of dummy success returns.

| Guide order | Work | Acceptance evidence |
|---|---|---|
| 1–2 | Configuration, main, Application and event pump. Adapt the stub Application framework in shared code. Route startup, wakeups, timed work and lifecycle to the pinned event mechanism including SbEventHandle. | Timers fire without input, clean quit, no idle spin or duplicate startup. |
| 3–10 | Memory, byte order, clocks, strings/characters/doubles, logging, files, directories and system properties. Reuse shared implementations and provide actual webOS paths, locale, memory and device data. | Monotonic timers, bounded allocations, writable private paths and useful logs on a read-only rootfs. |
| 11–15 | Atomics, threads and thread types, mutexes, condition variables and once initialization. | Multithreaded stress, timed waits and shutdown pass on ARM64 too. |
| 16–17 | Sockets and socket waiter. Handle DNS, wakeup, cancellation, disconnect and reconnect. | Local and HTTPS loads, network loss and recovery without restart. |
| 18–20 | Window, input and blitter if required. Implement the display contract below. | Visible focused card, correct scaling and remote navigation. |
| 21–23 | Audio sink, media/player and DRM capability reporting. Implement the playback contract below. | Known clear stream advances with sound and video. Unsupported formats fail cleanly. |
| 24–26 | Time zone, user and storage. Map profile changes and clear-data behavior. | Reboot persistence, isolated profiles and successful reset. |

### 3.1 Application, shell and input

1. Inspect the pinned `lvgl-webos` source for the working shell handshake and LS2 lifecycle. Generate client bindings from `${STAGING_DATADIR}/wayland-webos/webos-shell.xml` and the appropriate xdg-shell XML. Query registry versions, bind only supported versions, assign the correct single base surface role and apply webOS shell metadata as the working client does. Set app ID before mapping and use `_WEBOS_WINDOW_TYPE_CARD`. Confirm SAM associates the window with its launching process.
2. Own the Wayland connection on one dispatch thread. Integrate its FD, LS2/GLib work, Starboard timers and a wakeup FD without blocking the renderer. Drain pending events, pair prepare-read with read or cancel, flush writes and bound dispatch time. Marshal callbacks across threads and guard shutdown against late events.
3. Implement the native display and window handles expected by the selected EGL implementation. Create and resize the Wayland EGL window after configure, acknowledge shell events, handle scale, focus, context loss and surface recreation. Tear down in reverse ownership order. Prove color bars, text, input overlay and animated rendering before media. Confirm accelerated renderer on Pi.
4. Use xkbcommon and the compositor's keymap. Translate arrows, OK/Enter, Back, play/pause, seek, text and repeat into Starboard events. Cancel repeats on focus loss. Test actual remote codes and keyboard equivalents. Let the system own Home and volume. Back should dismiss overlays and navigate in-app before exit. Avoid two handlers consuming the same key.
5. Use SAM lifecycle v2 only with real handlers. Map launch, relaunch, foreground, hidden, suspend, resume and close to legal transitions in the pinned API. Pause playback and release audio focus on hide, restore surfaces on resume, persist state and acknowledge shutdown. Prevent duplicate processes on repeated launch. Test SIGTERM and compositor disconnect.

### 3.2 Audio and player

1. **Prove the audio clock first.** Inspect `recipes-multimedia/pulseaudio/pulseaudio/0002-palm-policy-play-to-IEC958-only-devices-through-ALSA.patch` and confirm it applies in the selected image. Pi 5 HDMI may expose only IEC958 subframes. A raw hw sink can leave playback at zero. Capture `pactl list sinks` and `pactl list sink-inputs` while playing 44.1 and 48 kHz PCM through policy. Check the resolved HDMI route after suspend/resume and hotplug. Avoid hard-coded card indexes or permanent test sinks.
2. Audit the Linux Starboard audio sink against webOS PulseAudio stream properties and media policy. Reuse it if compatible. Implement buffer consumption, latency, pause, flush, underflow, device changes and callback teardown. Verify sample counters stop on pause and restart on resume.
3. Trace the pinned player factory and media support queries through decoder selection to output. Inventory actual codec libraries, GStreamer elements if available, V4L2 devices and EGL extensions on each image. Start with a measured clear VP9/Opus WebM sample if supported. Use the shared software decoder path for bring-up where available. Avoid promising hardware VP9, AV1, H.264 or 4K from board specifications.
4. Feed compressed samples through SbPlayer. Preserve PTS, initialization data, keyframes and seek generations. Bound queues, handle backpressure, discard stale callbacks after seek, drain EOS and propagate errors. Start with decode-to-texture and verified YUV conversion, crop, aspect ratio and synchronization. Check subtitles and controls overlay video. If CPU decode misses budget, evaluate a GStreamer appsrc/appsink decoder or platform decoder behind the same interface. Prove buffer lifetime and fences before enabling DMA-BUF imports. Keep one owner of playback timing and audio output.
5. Advertise only tested MIME types, profiles, levels, resolutions, frame rates and key systems. Start conservatively and record the format actually selected by YouTube. When encrypted playback is unavailable return the supported API's negative result. Track an authorized CDM, provisioning, secure storage, output protection and conformance tests as a separate dependency for protected streams.

### 3.3 Data, service access and Evergreen

- Resolve the writable app data root under the actual SAM identity. Separate profile, cache, logs, crash reports and writable Evergreen slots from the immutable factory installation. Set ownership, quota and cleanup. Preserve the user's profile on update rollback. Redact cookies, pairing codes, user identifiers and signed URLs.
- Match the release's loader layout using the generated host launcher as a reference. Package all required resources including ICU data, locale packs, fonts, libraries and helpers. Use `cobalt_evergreen_7.30.2_arm64_sbversion-18_qa.crx` for Pi after ABI validation. Exercise missing data, incompatible version, interrupted update, low disk and last-known-good recovery. Keep update policy explicit and use upstream verification and rollback mechanisms.
- Validate DNS, clock synchronization, CA trust and persistent storage in the launched app. Test a controlled HTTPS page, then the approved YouTube TV URL (candidate `https://www.youtube.com/tv`). Use fixed configuration, never arbitrary URLs or command-line flags from launch parameters. Distinguish endpoint rejection, unsupported user agent, media negotiation and DRM errors. Follow [Google's Evergreen requirements](https://developers.google.com/youtube/cobalt/docs/development/setup-linux) for partner testing and certification.

## 4. Package for Wrynose and integrate with Home

Proposed paths under `meta-webosose/meta-webos/`

| File | Responsibility |
|---|---|
| `recipes-webos/cobalt/cobalt-starboard_27.lts.30.bb` and the `cobalt-webos` repository | Cross-build the loader, webOS port, helpers and separate test package. Include registration patches and dependency lock information. |
| `recipes-webos/cobalt/cobalt-evergreen_7.30.2.bb` | Select approved per-architecture artifact, pin SHA-256, verify source and stage matching core and data. Guard restricted packaging and feeds. |
| `recipes-webos/cobalt/com.webos.app.youtube.cobalt_1.0.0.bb` and the `cobalt-webos` repository | Native entry point, metadata, icon, policy and runtime dependencies. |
| `recipes-core/packagegroups/packagegroup-webos-systemapps.bb` | Optional app selection after testing. Verify this packagegroup is present for the selected image, including slim configurations. |

1. Freeze gclient DEPS, CIPD packages, generated inputs and tools. Use a reproducible source preparation script producing a versioned, checksummed mirror archive or explicit BitBake fetch entries. Record upstream SHA, patch hashes, licenses and source provenance. Keep private inputs in authorized storage. No network fetches during configure, compile or install. Prove a clean offline rebuild after populating downloads. Keep source and output paths compatible with GN's expected src layout.
2. Restrict supported machines and map architecture explicitly. Declare native and target dependencies from actual GN inputs. Check providers for EGL/GLES, wayland, wayland-native, wayland-protocols, webos-wayland-extensions, libxkbcommon, luna-service2, glib-2.0, pulseaudio and selected codecs. Add runtime dependencies for dynamically loaded libraries, data, fonts and CA certificates. Use appropriate package architecture for machine-specific builds. Keep tests, debug symbols and development flags out of production.
3. Install the app under `${webos_applicationsdir}/com.webos.app.youtube.cobalt` using `webos_filesystem_paths`. Generate appinfo.json with matching id, semantic version, title, vendor, icon, type native, visible true, lifecycle version and a relative main executable. Prefer direct loader execution or a small exec launcher that preserves PID and signals. Ensure resources resolve from any working directory. Inspect process sandbox and helper execution under SAM. Keep isolation enabled.
4. Generate only necessary LS2 roles, permissions and manifests using the class's directory variables. Match the registered service name and executable actually seen by LS2 after exec. Validate lifecycle permissions and denied calls. Do not inherit Home's launcher or database privileges. Check package file ownership and rootfs QA.
5. For initial trials add `IMAGE_INSTALL:append:raspberrypi5 = " com.webos.app.youtube.cobalt"` to an isolated local config and likewise for QEMU. For maintained integration replace trial lines with a default-off `WEBOS_YOUTUBE_COBALT` switch and conditional packagegroup dependency, respecting machine and distribution eligibility. Verify disabled images stay unchanged. After review, update the parent `weboslayers.py` pin to the published layer commit so fresh checkouts reproduce it.

### Build and launch runbook after implementation

```bash
# In the initialized build environment, one machine at a time
export MACHINE=qemux86-64
bitbake-layers show-recipes | grep cobalt
bitbake cobalt-starboard
bitbake cobalt-evergreen com.webos.app.youtube.cobalt
oe-pkgdata-util list-pkg-files com.webos.app.youtube.cobalt
bitbake-getvar -r webos-image IMAGE_INSTALL
bitbake webos-image
bitbake-getvar DEPLOY_DIR_IMAGE
# Repeat with MACHINE=raspberrypi5 after the QEMU build finishes.
```

Inspect the new manifest for all three runtime packages and the existing test app where previously present. Boot via the repository's QEMU or Pi instructions. Test the launch tile and the following command on target. The redirections are deliberate for noninteractive SSH on these images.

```sh
luna-send -w 8000 -i -n 1 luna://com.webos.applicationManager/launch \
  '{"id":"com.webos.app.youtube.cobalt"}' > /tmp/cobalt-launch.out 2>&1 </dev/null
cat /tmp/cobalt-launch.out
pactl list short sinks
pactl list short sink-inputs
```

Check SAM's response, actual loader process, mapped core, visible surface and focus together. Save sanitized SAM, compositor, LS2, Cobalt and audio logs with synchronized timestamps. When shell launch works but Home fails compare identity, environment, current directory, writable paths and policy denials.

## 5. Verification and completion gates

Use [upstream test runner](https://github.com/youtube/cobalt/blob/27.lts.30/cobalt/tools/build_and_run_tests.sh) for supported native runs. For cross targets build NPLB, deploy its runtime data and run on-device with the correct session environment. Collect XML or raw output and exit codes. Track each failed or skipped test with rationale, owner and retest condition in `cobalt/testing/filters/` where appropriate. Never hide startup, input, playback or storage failures.

The thresholds below are proposed engineering targets for this project. Record actual results separately from certification requirements.

| Gate | Required result and evidence |
|---|---|
| A. Upstream and ABI | Desktop QA core loads. Both target binaries show correct ABI, resolve runtime dependencies and pass applicable basic NPLB tests. |
| B. Native shell | Both machines show one tile for the new ID and one focused card. Ten launch, Home, resume and close cycles without duplicate processes, stuck keys, background sound or accumulating surfaces. Test keyboard in QEMU and remote on Pi. |
| C. Controlled media | On both machines render a known page and play a clear clip with audio. Verify pause, seek, EOS, resolution change and recovery from network interruption. Record CPU, RSS, frames dropped, audio underruns and decoder path. QEMU throughput is diagnostic. |
| D. Real YouTube | On Pi navigate Home → Search → result → playback → Back. Verify captions, pause/resume, seek, second video and return to webOS Home. Target 30 minutes of 720p30 with under 1% dropped frames after startup, A/V skew within 100 ms on a measurable sync clip and no crash or sustained memory growth. Record actual negotiated quality, network conditions and measurement method. Report any lower ceiling explicitly. |
| E. Persistence and recovery | Reboot, verify profile behavior and reset, cold start offline, restore connectivity, repeat HDMI suspend/resume and unplug/replug, exercise update rollback. Confirm baseline Home, old test app and unrelated audio still work. |
| F. Reproducibility and release | Clean build from recorded pins, opt-out build, package QA, license review, official release core, verified update channel and required partner approvals. Keep public distribution disabled until applicable checks pass. |

### Troubleshooting order

| Symptom | First isolation steps |
|---|---|
| Unknown platform or wrong architecture | Check both platform registries, generated args, imported toolchains, SABI and the selected CRX. |
| Immediate exit | Check loader paths, executable permissions, ELF interpreter, missing resources, writable slots and crash handler logs. |
| Process alive but black card | Check app ID, role, configure/ack, EGL renderer, frame callbacks and whether a simple test surface renders. |
| UI works but video stays at 0:00 | Check PulseAudio sink creation, HDMI PCM format, first consumed audio samples and clock, then network and demux queues. |
| Audio plays but video is black | Trace capability query, decoder output, texture lifetime, fences, crop and compositor presentation. |
| Local tests pass but YouTube refuses playback | Capture sanitized status and selected codecs, verify device eligibility, TLS and service requirements. Record a service blocker separately from platform defects. |

### Suggested review sequence and rollback

1. Submit the source lock, baseline results and platform/toolchain registrations.
2. Add core OS modules, tests and the webOS surface, input and lifecycle implementation.
3. Add audio, player, capability tests and measured Pi results.
4. Add the Evergreen staging recipe, native app and opt-in image selection. Include a clean-build report for each target.
5. Deliver a runbook with exact revisions, checksums, test logs, known limitations and release decisions. Update the parent layer pin only when the layer revision is available to other builders.

To roll back, disable the option, remove local trial additions and rebuild the affected image or boot the preserved known-good image. Restore the former layer pin if necessary. Keep user data intact. Verify the original Home and test-app launch paths and HDMI playback. Do not mark YouTube working until gate D has direct device evidence.
