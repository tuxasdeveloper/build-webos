# YouTube TV on webOS OSE

This development app uses Cobalt 27.lts.30 at `bfcce9d91fc7c9da5083a071314d27be49874031`, Starboard 18 and the uncompressed Evergreen 7.30.2 QA core. It is a separate native card with ID `com.webos.app.youtube.cobalt`. The existing web test app retains its own ID. The new package is disabled by default.

## Build

The webOS port has its own repository, [cobalt-webos](https://github.com/tuxasdeveloper/cobalt-webos): the platform code, the patch that registers it in Cobalt's build, the app files and the scripts. The recipes in `meta-webos/recipes-webos/cobalt` of `meta-webosose` download it at the commit named in `cobalt-webos.inc`. The package group append is in `meta-webos/recipes-core/packagegroups`. To change the port, commit and push it there, then set the new commit in `cobalt-webos.inc`.

On the Linux x86-64 build host, prepare a clean source directory with room for the gclient checkout of about 20 GB. The tar made from it has only what the loader needs, about 1 GB, and BitBake unpacks a second copy of that. Use a filesystem that supports executable files and symlinks. The script pins depot_tools and Cobalt and runs the DEPS hooks. It stops if a source file differs from the pinned commit, also when git does not report the change because the file is marked "assume unchanged".

```bash
git clone https://github.com/tuxasdeveloper/cobalt-webos.git
cobalt-webos/scripts/prepare-cobalt-source.sh "$HOME/cobalt-source-build"
```

Copy the two settings printed at the end into the isolated build's `webos-local.conf`. The checksum identifies the local archive. Do not reuse a checksum from another checkout. Add the opt-in and set concurrency according to available memory.

```bitbake
WEBOS_YOUTUBE_COBALT = "1"
PARALLEL_MAKE:pn-cobalt-starboard = "-j 6"
```

From the initialized build environment, use one machine at a time.

```bash
export MACHINE=raspberrypi5  # or qemux86-64
bitbake com.webos.app.youtube.cobalt
bitbake-getvar -r packagegroup-webos-systemapps RDEPENDS:packagegroup-webos-systemapps
```

### Player backend

Video and audio play through g-media-pipeline by default. To let Cobalt decode by itself and play the audio through PulseAudio, remove the option in `webos-local.conf`:

```bitbake
PACKAGECONFIG:remove:pn-cobalt-starboard = "gmp"
```

In a GN build outside BitBake the option is `webos_use_gmp`.

### Device information

YouTube gets the brand, model, chipset and firmware version of the device in the user agent. By default the brand, the model and the chipset come from the device tree (the brand and the model from DMI on a PC), and the firmware version from `VERSION_ID` in `/etc/os-release`. A product sets its own values in `webos-local.conf`:

```bitbake
COBALT_DEVICE_BRAND = "Example"
COBALT_DEVICE_MODEL = "EX100"
COBALT_DEVICE_MODEL_YEAR = "2026"
COBALT_DEVICE_INTEGRATOR = "Example Corp"
```

The year and the integrator, the company that certifies the device, are not reported unless set. The device type is `OTT`.

After preserving any known-good deployed image, build `bitbake webos-image` in the intended output directory. Check the manifest for `cobalt-starboard`, `cobalt-evergreen` and `com.webos.app.youtube.cobalt`. Boot the new image and choose **YouTube (Cobalt)** in Home. LVGL Home reads SAM's launch points dynamically. It needs no separate hardcoded tile.

## Runtime

- The launcher keeps an app-specific profile and runs `/usr/lib/cobalt/loader_app --evergreen_lite --url=https://www.youtube.com/tv`. The system core resides under `/usr/lib/cobalt/app/cobalt`. The QA build relies on image updates.
- SAM supplies the LS2 instance name. The Wayland shell uses the stable app ID and card type. Keyboard arrows, Enter, Back and media keys are handled through Wayland and xkbcommon. Wayland pointer motion and the left and middle buttons become Starboard mouse events, which Cobalt passes to the page. YouTube TV has no on-screen Back in places such as the Shorts player, so the right button and the thumb back button send the remote's Back key. Its grids follow arrow keys and ignore wheel events: on the Pi, wheel steps moved between Shorts but did not scroll the home screen. Each wheel notch therefore sends one arrow key (vertical Up or Down, horizontal Left or Right) instead of a wheel event. The loader asks Luna Surface Manager for its system arrow, as LVGL Home does. Hiding the card releases held buttons but keeps pointer focus, since the compositor sends no new enter if the pointer stayed on the surface. With developer package 1.0.6 on the Pi, injected input showed two wheel notches moving down two rows on the home screen, one notch moving back up, and a right-click opening the guide menu, as Back does.
- A launch parameter opens a video. See [Deep links](#deep-links).
- The app hides, and playback stops, when another app or Home covers it. A pop-up message or another window on top takes only the keyboard focus, and the video goes on. `foreground_webos.cc` tells the two apart with `getForegroundAppInfo` of the application manager.
- YouTube uses the language of the webOS user interface. At start the loader reads `localeInfo` from the settings service (`locale_webos.cc`) and sets `LANG`, which Cobalt's locale comes from. A change of the language applies the next time the app starts. The app needs the `settings.query` permission. If the service does not answer within a second, `LANG` stays as it was.
- With the `gmp` option, `starboard/webos/shared/player_worker_handler_gmp.cc` plays through g-media-pipeline. See [g-media-pipeline backend](#g-media-pipeline-backend). The next points on PulseAudio and on YUV composition describe the build without it.
- The Pi uses Mesa Wayland EGL and OpenGL ES 3. The EGL filter avoids the 16-bit ABGR window format that QtWayland 6.8.5 mapped to an empty shader on the tested image. Cobalt draws its UI to an EGL pbuffer. A GLES shader composites that UI and the player's YUV planes onto one native Wayland surface. A separate subsurface took focus away from the card on this compositor.
- With g-media-pipeline the app plays H.264 (Baseline, Main, Extended and High profile), VP8, VP9 profile 0, AAC and Opus. The PulseAudio backend plays only VP9 and Opus. Video is 8-bit SDR, up to 1920×1080 at 60 fps on the Raspberry Pi 5 (ARM64) and 1280×720 at 30 fps on x86-64, with both backends. Both decode on the CPU. The Pi 5 has a hardware decoder for HEVC only, which this port does not use. On a Pi 5, GStreamer decoded and color converted a synthetic 1080p clip at about 145 fps. The GPU handles rendering and color conversion. No HDMI device is hardcoded.
- Audio plays into the `pmedia` stream category. The launcher exports `PULSE_SINK=pmedia`, and the loader sets the same default when started without the launcher. palm-policy moves the stream from the `pmedia` null sink to the output device that audiod assigns to it. audiod assigns one output device to a contiguous range of virtual sinks per display. The display1 range in `audiod_sink_volume_policy_config.json` runs from `palerts` to `voipcall1` and contains both `pmedia` and `pdefaultapp`, so both get the same output (audiod-pro 127c6cd6, `set_sink_outputdevice_on_range` in pulseaudio-webos). Without a sink name, palm-policy would file the stream under `pdefaultapp` instead. That was the route in the device evidence below.
- The PulseAudio sink is the webOS port's own, `starboard/webos/shared/audio_sink_pulse_webos.cc`, in place of `starboard/shared/pulse` and the Linux audio sink dispatcher. It links libpulse instead of loading it at run time. Cobalt's shared sink opened the stream with a `prebuf` of 0 and unpaused it after the first write. PulseAudio then keeps its clock running through an underrun and drops the audio written after it. On the Pi HDMI sink, which holds about 85 ms, the stream sat empty for seconds at a time during the first minute of a video. Audio crackled and parts were missing, and the video renderer logged media time jumps of about 140 ms in 10 ms and dropped frames. The webOS sink gives the stream a `prebuf` of 3072 frames, so an underrun waits for audio instead of skipping it. It triggers the stream at the end so a shorter tail still plays, and logs the stream start and underflows. `audio_sink_get_min_buffer_size_in_frames.cc` raises the renderer cache from 8192 to 15360 frames (320 ms at 48 kHz), since that cache includes the frames the device holds. The stream holds 16384 frames. With developer package 1.0.7 (prebuf only) four underflows remained in the first 0.7 s. With 1.0.8 the stream started with 14400 frames written. No underflow or dropped video frame was logged, and the queued audio stayed between 90 and 320 ms during playback.
- Playback is reported to `com.webos.service.mediacontroller` through Cobalt's media session extension. See [Media ownership](#media-ownership).
- Low memory, audio focus, speech and the microphone use webOS services too. See [System services](#system-services).
- Network status comes from `com.webos.service.connectionmanager/getStatus`, in place of Starboard's Linux netlink notifier. See [Network status](#network-status).

## Device evidence and limits

On a Raspberry Pi 5 with webOS OSE 2.28.0.g, a directly launched ARM64 build displayed the local MediaSource VP9 and Opus clip, then the signed-out YouTube TV guest flow and a public video (Big Buck Bunny, `aqz-KE-bpKQ`). The player reported VP9 1280×720, Opus stereo and the presenting state. The video renderer reported V3D 7.1.7.0. Compositor captures showed changing frames and YouTube controls over video. PulseAudio showed a stereo 48 kHz stream on sink 21, `pcm_output1`. Some frame drops were logged. Audible output and lip sync require physical confirmation.

For device checks, use the following from a target shell. Over noninteractive SSH, `luna-send` needs `-i -w` and redirected output, or it can return 0 without printing anything.

```sh
lsc() { luna-send -i -w 8000 -n 1 "$@" > /tmp/ls.out 2>&1 </dev/null; cat /tmp/ls.out; }
lsc luna://com.webos.service.applicationmanager/launch '{"id":"com.webos.app.youtube.cobalt"}'
lsc luna://com.webos.surfacemanager/getForegroundAppInfo '{}'
pactl list short sinks
pactl list sink-inputs | grep -E 'Sink Input|Sink:|media.type|application.name'
```

Use the [implementation checklist](YOUTUBE-COBALT-PLAN.md) for longer playback, suspend, recovery, QEMU and release gates. No partner credentials or production DRM are supplied. To roll back an image build, remove the opt-in and rebuild or boot the preserved image.

## Developer Mode package

The developer build uses `com.sample.youtube.cobalt` because the developer installer reserves the `com.webos.*` namespace. It registers the loader executable as the app entry point so the generated LS2 role matches the process. It uses the same QA core, URL, rendering path and `pmedia` audio category. On the Pi the installer wrote a role with `trustLevel` `oem` and `outbound` `*`, and copied `requiredPermissions` from `appinfo.json` into the client permissions. The appinfo therefore requests `mediacontroller.query`, `mediacontroller.management`, `networkconnection.query`, since 1.0.12 `settings.query`, and since 1.0.14 `memorymanager.query`, `audiofocus.operation` and `tts.operation`. Package 1.0.1 requested only `application.operation`. With 1.0.4 the client permissions file listed all four groups, the loader logged no refusal, and `getActiveMediaSessions` listed `com.sample.youtube.cobalt-<pid>`. If a group is refused, the loader logs one warning and playback continues without that feature.

On the tested Pi image, appinstalld's `/etc/palm/appinstalld/opkg.conf` names no architecture, and opkg then accepts only `all`, `noarch` and `x86_64`. Installing an `aarch64` package through `appInstallService/dev/install` fails with `FAILED_IPKG_INSTALL`. The appinstalld cleanup that follows can leave the previous version's files with an `unpacked` status. Until the image is fixed, bind-mount a copy of that file with `arch aarch64 16` appended for the install, then unmount it:

```sh
{ cat /etc/palm/appinstalld/opkg.conf; echo 'arch aarch64 16'; } > /tmp/opkg.conf
mount --bind /tmp/opkg.conf /etc/palm/appinstalld/opkg.conf
luna-send -i -w 120000 luna://com.webos.appInstallService/dev/install '{"id":"com.sample.youtube.cobalt","ipkUrl":"/media/developer/temp/<package>.ipk","subscribe":true}'
umount /etc/palm/appinstalld/opkg.conf
```

To package from the staged installation directories, run the script of `cobalt-webos` with the appropriate architecture's files.

```bash
cobalt-webos/scripts/package-cobalt-developer.sh /path/to/loader/image/usr/lib/cobalt /path/to/core/image/usr/lib/cobalt/app/cobalt 1.0.1
```

The script checks that the three ELF files use the same architecture. Install the resulting IPK through the developer installer. On the tested Pi, the installer-specific opkg configuration defaulted to x86_64 even though system opkg recognized aarch64. The device trial used the system architecture list temporarily with the installer configuration. The original configuration was restored after installation. If an install fails, compare `opkg print-architecture` with `opkg -f /etc/palm/appinstalld/opkg.conf print-architecture`.

On the Pi, the LVGL Home app showed the developer tile on page two alongside the existing YouTube tile. Opening it registered a SAM instance, displayed YouTube, accepted guest selection and keyboard search, and played the public video. Opening Home removed the PulseAudio stream. Tapping the running app in Home restored video and stereo output with the same process ID. Closing through SAM ended the loader and audio stream.

In a separate QEMU x86-64 snapshot the developer package also registered, displayed the guest interface, accepted search and played the same public video. Its PulseAudio stream used the virtual pdefaultapp null sink. This run provides no physical audio evidence.

## Deep links

`launch_link_webos.cc` takes the link from the parameter `contentTarget`, or else from `target`. The value is a web URL, or only a query such as `v=<video id>`, which is added to `https://www.youtube.com/tv?`. Do not use the form `https://www.youtube.com/tv#/watch?v=<video id>`: YouTube's page ignored it when it was sent to the running app.

```sh
luna-send -n 1 luna://com.webos.service.applicationmanager/launch \
  '{"id":"com.webos.app.youtube.cobalt","params":{"contentTarget":"https://www.youtube.com/watch?v=aqz-KE-bpKQ"}}'
```

When the app is not running, SAM passes the parameters to the process as a JSON argument, and the link becomes Cobalt's start link. When it is running, they come with SAM's `relaunch` event, and the link is sent as a Starboard link event. Without an account, YouTube shows its account selection first and opens the video after **Watch as guest**. With developer package 1.0.12 on the Pi, a link at start, a link to the running app and the query form each opened their video.

YouTube sometimes shows a "Welcome back" page at start instead of the account selection. When **Watch as guest** is chosen there, YouTube's page drops the start link and opens its home page. A link that arrives while the page is up is kept. The loader therefore sends the start link once more after 10 s if nothing has played by then and the app is visible. A newer link cancels this. If the user chooses **Watch as guest** on "Welcome back" within those 10 s, YouTube shows its home page or account selection first, until the link is sent again.

## g-media-pipeline backend

The loader links `libgmp-player-client` and runs its buffer player in its own process. `player_create_webos.cc` compiles Cobalt's `player_create.cc` with the webOS handler in place of the filter-based one, so upstream's parameter checks stay in use without a patch.

- The pipeline loads on the first seek, which gives the start position. Later seeks use the running pipeline. A seek before the pipeline finished loading loads it again.
- g-media-pipeline keeps one flag for all seeks in flight. Two seeks in quick succession give one `NOTIFY_SEEK_DONE`, which can be the first seek's, and none for the second. The handler takes a seek as done only once GStreamer reports that the pipeline's state change is no longer asynchronous. It ignores an earlier seek's notification, and its 100 ms update notices the preroll if no notification comes. An end of stream reported before the last seek is ignored as well.
- The handler records a play or pause only once the pipeline took it. `BufferPlayer::Play()` returns true even when the pipeline refused the state, so the handler also asks GStreamer whether the last state change failed. A refused change is tried again at the next update. After 10 refusals in a row the handler reports a player error, and Cobalt creates a new player. If the pause before a seek is refused, the pipeline is loaded again.
- g-media-pipeline attaches its bus watch, timers and Luna client to the default GLib main context. One thread runs that context and makes all calls except `Feed()`.
- The handler takes samples up to 8 s ahead of the media time. It starts playback with 500 ms buffered. It pauses when a stream has less than 200 ms left, because g-media-pipeline does not handle underruns.
- Each player exports a window with `wl_webos_foreign`. The compositor shows the pipeline's surface there, below the app's transparent UI. The compositor offers waylandsink no scaling, so it stretches the frame to the exported window, which takes Cobalt's video rectangle.
- YouTube's volume, which evens out the loudness of its videos, sets the `volume` element of the pipeline. `MediaPlayerClient::SetVolume()` would change the audio service's track volume in whole percents.
- A playback speed goes to `MediaPlayerClient::SetPlaybackRate()`. g-media-pipeline puts a segment with the new rate into the audio and the video stream at the same media time, without a flush. `scaletempo` keeps the pitch. The change is heard once the audio sink has played what it holds, about 0.2 s.
- YouTube's "Stats for nerds" gets its dropped frames from the video sink. The sink starts that count again at every seek and speed change, so the handler adds the counts up. The total counts frames handed to the player, which run up to 8 s ahead of the picture.
- If the resource manager takes the decoder away, the handler reports a capability change, and Cobalt creates a new player.

It needs these platform changes, all in this layer:

| Component | Change |
|---|---|
| g-media-pipeline 0003 | Opus in the buffer player, decoded by GStreamer's opusdec |
| g-media-pipeline 0004 | VP8 and VP9 caps set on the app source. Set on its pad they were dropped, and VP9 failed with "negotiation problem". |
| g-media-pipeline 0005 | videoconvert on the Pi 5. The compositor does not take I420 in shared memory. |
| g-media-pipeline 0006 | The playback speed set with a segment. Before, it was set with an event that upstream GStreamer's sinks do not know. |
| g-media-pipeline 0007 | FFmpeg decoders for VP8 and VP9 on QEMU. The QEMU settings named none, and every video stayed black. |
| g-media-pipeline 0008 | The caps of a raw AAC stream set on the app source, for the same reason as in 0004 |
| gstreamer1.0-plugins-base | The `opus` option |
| umediaserver-configs 0001 | The Pi 4 resource configuration on the Pi 5. The Pi 5 had the desktop one with 2 VDEC units, and a 720p stream asks for 8. |

Results with developer package 1.0.11 (1.0.10 for the recording) and those packages on the Pi:

- A pure 440 Hz Opus tone fed to g-media-pipeline came out of the HDMI sink's monitor as 8.000 s of unbroken sine. An 89 s recording from the start of a YouTube video had no gap inside the sound and no clipped sample. No session logged a buffer underrun.
- Players that ran up to 82 s dropped 0 to 3 frames each. The loader used about a quarter of one core for 720p.
- Pause, resume, seek, end of stream, Shorts, 2.39:1 video and advertisements worked. A seek took about 0.2 s. Home stopped the stream, and returning resumed the video at its position.

Results for the playback speed, with 1.0.12 and 1.0.13:

- At 2x the media time advanced 60.2 s in 30 s. A 720p30 video dropped 11 of about 1800 frames in that time.
- A 440 Hz tone stayed at 440 Hz at 2x, 0.5x and normal speed, and played to its end at a changed speed. A seek and a new video kept the speed.

Results for rapid seeks and play and pause, with 1.0.17 on the Pi. The video was `aqz-KE-bpKQ`. Seeks came from `fastForward` and `rewind` keys sent with `injectMediaKeyEvent`, about 8 ms apart:

- 11 seeks in 85 ms ended prerolled at the last target, 111.8 s, and playback continued from there. A compositor capture showed the video at the new position.
- In 3 of the bursts an earlier seek's notification came after the next seek. The handler logged `Ignoring the end of an earlier seek`, and the preroll followed 100 to 200 ms later. No seek stayed in prerolling.
- Six `pause` and `play` keys each changed Cobalt's playback rate between 1 and 0. The HDMI sink stayed running, and no refused play or pause was logged. A refusal could not be caused on purpose, so the retry and the error after 10 refusals have only been reviewed in the code.

Limits:

- Changing from 0.5x back to normal speed left 70 ms of silence, because scaletempo drops what it holds when it stops working.
- Encrypted streams are refused.
- A Developer Mode package plays, but cannot register its audio track with the audio service. appinstalld's generated role allows `com.webos.pipeline.*`, and g-media-pipeline registers `com.webos.pipeline<time>`, which the hub logs as `LSHUB_NO_NAME_PERMS`. The role in the image recipe allows it.
- Lip sync has not been measured.

### Codec results

Measured on the Raspberry Pi 5 on 2026-12-25 with a local MediaSource page. The clips had a test picture and a 440 Hz tone. The sound was recorded from the monitor of the HDMI sink.

| Video | Sound | Dropped frames | Sound output |
|---|---|---|---|
| H.264 1080p30 | AAC 48 kHz | 0 of 643 | 440 Hz tone |
| VP8 1080p30 | Opus | 0 of 647 | 440 Hz tone |
| VP8 1080p30 | AAC 48 kHz | 0 of 647 | 440 Hz tone |
| H.264 1080p30 | Opus | 0 of 643 | 440 Hz tone |
| H.264 1080p60, 8 Mbit/s | AAC 44.1 kHz | 3 of 1284 | 440 Hz tone |
| VP8 1080p60, 8 Mbit/s | Opus | 1 of 1281 | 440 Hz tone |

- After five seeks in a row, H.264 and VP8, both with AAC, went on without a dropped frame and with the same tone.
- YouTube still chose VP9 for the test video `aqz-KE-bpKQ`.
- In a QEMU VM on the same day, 720p30 clips in H.264 and VP8, each with AAC and with Opus, played without a dropped frame and with the same tone.

## Media ownership

| Stage | With `gmp` (default) | Without `gmp` |
|---|---|---|
| MediaSource, demux | Cobalt | Cobalt |
| Video and audio decode | GStreamer in g-media-pipeline, avdec_h264, avdec_vp8, avdec_vp9, avdec_aac and opusdec, on the CPU | libvpx and libopus bundled in Cobalt, on the CPU |
| Video output | waylandsink, in a window exported below the app's surface | The webOS port's GLES compositor in the app's own Wayland surface |
| Audio output | pulsesink on `default1` under palm-policy and audiod | The webOS port's PulseAudio sink in the `pmedia` category under palm-policy and audiod |
| Media session and media keys | `com.webos.service.mediacontroller` through Cobalt's `dev.cobalt.extension.MediaSession` | The same |
| Resource management | g-media-pipeline acquires VDEC and ADEC units from uMediaServer | Not used |

The Evergreen core reports YouTube's media session state through the extension. `starboard/webos/shared/media_session_webos.cc` maps it to Media Controller on the loader's luna-service GLib thread.

- The first playing or paused state registers a session with media ID `<app id>-<pid>`. Media Controller keeps the sessions of processes that exit without unregistering, so each launch uses a new ID. Such a session can remain the last active client: after the developer installer killed the running loader, Media Controller sent the next launch's `pause` to the dead process's media ID. The new loader ignores keys for other media IDs.
- Visible playback activates the session. Hiding the card deactivates it. Play status (`PLAYSTATE_PLAYING`, `PLAYSTATE_PAUSED`, `PLAYSTATE_STOPPED`), title, artist, album, duration and position are sent as they change.
- Media Controller keys (`play`, `pause`, `stop`, `next`, `previous`, `fastForward`, `rewind`, `skipAd`) from Bluetooth AVRCP or `injectMediaKeyEvent` become explicit media session actions in Cobalt. Events for other media IDs are ignored.
- Media Controller has no focus arbitration. It sends keys to the most recently activated session and does not pause anyone. On the first playing state after Cobalt's session becomes active, the loader steps out of the session stack if it is on top, injects `pause` to the session that then holds the keys, and activates its own session. This happens once per activation period. Pausing and resuming YouTube while its card stays visible does not pause other apps again. The period ends when the card is hidden or the page reports no media session. Chromium-based web apps handle that key by pausing.
- This only covers Cobalt starting while another app plays. A web app that starts playing requests audio focus through the browser engine, which pauses Cobalt. See [System services](#system-services). On the Pi, a page playing sound in the browser paused when YouTube started to play, and YouTube stopped when the browser came to the front.

The image recipe grants the app `mediacontroller.query` and `mediacontroller.management` in its client permissions, adds `com.webos.service.mediacontroller` to the role's outbound list and keeps the role at `trustLevel` `oem`. The management group allows `injectMediaKeyEvent`. If the hub refuses it, the loader logs one warning and stops pausing other sessions. Other Media Controller errors are logged, and the next activation tries again.

A registration the hub refuses ("Denied method call" or "Not permitted to send") is not tried again. Any other failure is tried again after 5 s, doubling after each failure in a row up to 60 s. That includes Media Controller stopping, which ends the subscription. The loader logs the first failure in a row and the restored registration. After registering again it sends the play status, metadata and position again.

Device checks for media integration, using the `lsc` function above:

```sh
pactl list sink-inputs | grep -E 'Sink:|media.type'   # expect media.type = "pmedia" on the HDMI sink
lsc luna://com.webos.service.mediacontroller/getActiveMediaSessions '{}'
lsc luna://com.webos.service.mediacontroller/getMediaPlayStatus '{"mediaId":"com.webos.app.youtube.cobalt-<pid>"}'
lsc luna://com.webos.service.mediacontroller/injectMediaKeyEvent '{"displayId":0,"keyEvent":"pause"}'
lsc luna://com.webos.service.mediacontroller/injectMediaKeyEvent '{"displayId":0,"keyEvent":"play"}'
```

The first command applies without `gmp` and shows whether audiod has routed `pmedia` to a real output. A stream left on the `pmedia` null sink plays silence. With developer package 1.0.4 on the Pi, the loader's stream had `media.type` `pmedia` and played on `pcm_output1`, an ALSA sink. Media Controller listed the session. With a web media app playing, launching Cobalt and starting a video should pause the web app. That check has not yet been run on a device.

Results with developer package 1.0.17 on the Pi:

- Injected `pause`, `play`, `fastForward` and `rewind` keys reached the player. See [g-media-pipeline backend](#g-media-pipeline-backend).
- `systemctl restart com.webos.service.mediacontroller` during playback made the loader log `Media Controller registration failed: ... is not running., trying again in 5 s`. 5 s later it logged `Media Controller registration restored`. `getActiveMediaSessions` listed `com.sample.youtube.cobalt-<pid>` again, and `pause` and `play` sent after that worked. Keys sent in those 5 s were lost.
- The restart also removed the sessions that earlier launches had left in Media Controller.

## QEMU x86-64 results

`webos-image` for `qemux86-64`, built with `WEBOS_YOUTUBE_COBALT = "1"` on 2026-12-23, in a VM with 4 CPUs, 4 GB of memory and virgl on an Intel GPU. The image of that day had the Qt compositor. Weston 15 with the `webos-shell` plugin was installed into the VM by hand. Weston has since become the default compositor of the image. The video was `aqz-KE-bpKQ`, VP9 1280x720 at 30 fps with Opus sound.

| Check | Qt compositor | Weston |
|---|---|---|
| Boot | no failed service | no failed service |
| Dropped frames, 75 s at normal speed | 16 of 2271 | 3 of 2259 |
| Dropped frames, 45 s at 2x | 30 of 2737 | 128 of 2733 |
| Gaps in the sound during those runs | none over 5 ms | none over 5 ms |
| Pause, resume, seek | worked | worked |
| Home | stopped the stream and ended the media session | the same |
| Return from Home | the app came back; tested on a sign-in page only | the video continued |
| Audio focus: temporary request, gain by another app | focus was taken and given back as described above | the same |
| German as the system language | German interface | German interface |
| Close | no process or audio stream left | the same |

- Each measurement is one run on an otherwise idle host. With an image build running on the host, about 10% of the frames were dropped at 2x.
- The sound was recorded from the VM's sound card into a file. Nobody listened to it, and lip sync was not checked.
- The Qt compositor sends the app no window size, so Cobalt draws its interface at its default of 1280x720 and the compositor scales it up. Weston sends the size of the screen, and Cobalt draws at 1920x1080. Whether this causes the extra dropped frames at 2x has not been tested.
- Not tested in QEMU: Shorts, advertisements, low memory, speech, microphone and network loss.

On 2026-12-25 the loader built from the small source bundle was installed into the Weston image of 2026-12-23, together with `protobuf-lite`, which that image did not have and a new image gets as a dependency. In 56 s at 720p30, 5 of 1667 frames were dropped. Two starts with a link opened their videos after **Watch as guest**, a pop-up message did not interrupt the video, Home stopped it, and it resumed at the same position. No process or audio stream was left after closing.

## Raspberry Pi 5 results

A Pi 5 with 8 GB, the packages of the image without Qt, and Weston, on 2026-12-25. The loader was built from the small source bundle.

| Check | Result |
|---|---|
| 1080p at 60 fps (`aqz-KE-bpKQ`), 95 s | 34 of 5752 frames dropped, up to 87% of one of the four cores, 62 °C |
| 1920×818 (`eRsGyueVLvQ`), 95 s | no frame dropped, 35% of one core |
| 2x speed | 64 s of video in 32 s. YouTube changed from 1080p60 to 480p by itself. |
| Start with a link, then **Watch as guest** | the video opened, in 2 of 2 starts, both with the account selection |
| Pop-up message over a video | the video went on |
| Home and return | playback stopped, and resumed at the same position |
| Network unplugged for 107 s | the video played from its buffer, waited, and went on by itself after the network returned |

- The "Welcome back" page did not appear in the last runs, so the repeated link has been checked with that page only by sending it by hand.
- Nobody listened to the sound, and lip sync was not checked.

## System services

These parts of `starboard/webos/shared` in `cobalt-webos` do what Cobalt's Android port does with the Android services.

| Function | Source | webOS service |
|---|---|---|
| Low memory | `memory_status_webos.cc` | `com.webos.service.memorymanager/getMemoryStatus` |
| Audio focus | `audio_focus_webos.cc` | `com.webos.service.audiofocusmanager/requestFocus` |
| Speech, audio guidance | `speech_webos.cc` | `com.webos.service.tts` and the setting `audioGuidance` |
| Microphone | `microphone_webos.cc` | PulseAudio source `voiceassistance` |

- **Low memory.** When the level changes to `low` or `critical`, Cobalt frees its caches and tells the page. At these levels the memory manager also closes applications, those in the background first.
- **Audio focus.** The loader requests `AFREQUEST_GAIN` while a video plays, and gives it up on pause, at the end and when the card is hidden. A temporary request by another app (`AFREQUEST_TRANSIENT`, a call) pauses the video, which continues when the request ends. When another app gains the focus, the video stays paused until the user starts it, which requests the focus again. If the service is missing or refuses the call, the video plays without the focus.
- **Speech.** While `audioGuidance` in the settings category `Session0` is `On`, the loader asks the speech service for its languages. If it lists any, YouTube reads its interface aloud. The service sends the text to Google Cloud and needs `/etc/google/google_tts_credentials.json`, which the image does not have. Without it YouTube stays silent, as with the setting off.
- **Microphone.** YouTube is told of a microphone only when PulseAudio has a hardware source. Cobalt's Linux code opens the default ALSA device, which is an output on webOS.
- **Screen.** Nothing is needed to keep the screen on. The image has no screen saver, and the kernel does not blank the display.

The image recipe adds the three services to the role's outbound list and grants `memorymanager.query`, `audiofocus.operation` and `tts.operation`.

Results with developer packages 1.0.14 to 1.0.16 on the Pi:

- The user agent changed from `Unknown__Unknown_0/Unknown (Unknown, Unknown)` to `Unknown_OTT_bcm2712_0/2.28.0.g (raspberrypi, Raspberry Pi 5 Model B Rev 1.0)`.
- With 312 MB left, the level changed to `low` and the loader sent the low-memory event. The video kept playing. The memory manager closed the volume and notification apps.
- With a second client requesting the focus, the audio stream paused and resumed as described, for a temporary request, a mixing request (no pause) and a gain. Pause and Home released the focus.
- A test build that treated speech as available sent YouTube's texts, such as "Pause, button", to the speech service once `audioGuidance` was on, and stopped when it was off. Nothing was spoken, because the credentials are missing.
- A test program with the microphone code found no microphone, recorded silence from `voiceassistance`, and recorded a playing video from the output's monitor at the right rate. Voice search with a real microphone has not been tested.

## Network status

Starboard's Linux implementation watches netlink for IPv4 address changes. It starts by reporting the network as connected, ignores IPv6 and cannot tell whether the internet is reachable. The webOS port replaces it with `starboard/webos/shared/network_status_webos.cc`:

- It watches `com.webos.service.connectionmanager` with `LSRegisterServerStatusEx` and subscribes to `getStatus` while the service runs, so a loader started before the service still subscribes.
- The network counts as connected when `isInternetConnectionAvailable` is true or when the `wired` or `wifi` link reports `state` `connected`. `isInternetConnectionAvailable` is true only in connman's `online` state, which depends on connman's reachability check. On a network that blocks that check, connman stays `ready` while streaming still works, and YouTube would otherwise show its offline screen.
- A change sends Cobalt's network connected or disconnected event, and `SbSystemNetworkIsDisconnected` returns the latest state.
- Until a status arrives, while the service is stopped, or if the hub refuses the call, the network is reported as connected, as on Linux. A refusal is logged once.

The image recipe adds `com.webos.service.connectionmanager` to the role's outbound list and grants `networkconnection.query` (a `dev` group).

Device checks, using the `lsc` function above:

```sh
lsc luna://com.webos.service.connectionmanager/getStatus '{}'   # isInternetConnectionAvailable, wired.state, wifi.state
grep 'Connection Manager' $(ls -t /var/log/com.*youtube.cobalt-root-* | head -n 1)   # SAM's loader log
```

On the Pi, `getStatus` reported `isInternetConnectionAvailable` true with `wired` `connected` on eth0. With the network interface switched off and on again, the loader reported the network as disconnected and connected. See [Raspberry Pi 5 results](#raspberry-pi-5-results).

## To do

- [ ] Build all of Cobalt from source. The recipe compiles only the loader and the crash handler. The Evergreen core, `libcobalt.so` with its resources, is Google's prebuilt QA build 7.30.2 (`cobalt-evergreen_7.30.2.bb`). Building it needs the full source checkout and not the small bundle of `prepare-cobalt-source.sh`, Cobalt's own Clang and libc++ or a port to Yocto's, and far more disk space and time than the loader. Compare the result with the prebuilt core on both machines before it replaces it.
