# webOS OSE on WSL2

## Build on Linux

Build on a Linux x86-64 host that meets the [webOS OSE system requirements](https://www.webosose.org/docs/guides/setup/system-requirements/). Chromium is built from source, so the first build takes many hours and a lot of disk space.

```bash
git clone https://github.com/tuxasdeveloper/build-webos.git
cd build-webos
git checkout -t origin/Wrynose

sudo scripts/prerequisites.sh
./mcf -p 0 -b 0 wsl2

source oe-init-build-env
MACHINE=wsl2 bitbake webos-image
ls -lh BUILD-wsl2/deploy/images/wsl2/{webos-image-qemux86-64.tar.gz,setup-webos-wsl.ps1}
```

The `wsl2` machine builds on top of `qemux86-64`, so the image keeps that name. It uses its own `BUILD-wsl2` folder (`TMPDIR`), because in a shared folder a QEMU x86-64 build and a WSL2 build delete each other's image. Downloads and `sstate-cache` are shared, so packages that WSL2 does not change are not rebuilt. Copy both files into the same folder on Windows. Use the script and image from the same build. The WSL-specific recipes preserve the D3D12 configuration for WebAppMgr and the compositor, scale the webOS screen to the WSLg window, and route audio to the default Windows device.

## Install and launch on Windows

Use WSL2 with WSLg and a Windows GPU driver that supports WSL. Check the installed versions with `wsl --version`. The installer uses `wsl --install --from-file` on WSL 2.4.4 and newer.

From the folder containing both artifacts, run in PowerShell:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\setup-webos-wsl.ps1
```

The script installs the distribution as `webOS` and creates **webOS OSE (GUI)** in Start. Use that shortcut to launch the GUI and keep its minimized WSL session open. You can also run `wsl -d webOS` in PowerShell and keep the terminal open. The image enables systemd and sets root as the default user in `/etc/wsl.conf`.

To replace an existing installation, add `-Force` to the installer command. It exports the old distribution before unregistering it. The default backup path is `C:\WSL\webOS-backup-<timestamp>.tar`. The new installation needs its SSH key provisioned again.

![webOS OSE home screen in a WSLg window](images/webos-wsl/webos-home.png)

Press **F11** to switch the window to fullscreen and back. The webOS screen scales to the window, and the Home gesture (drag up from the bottom edge) stays at the visible bottom edge in a window, maximized or fullscreen. Sound plays through the default Windows audio device.

Open the colored grid icon on Home to see the installed apps.

![webOS OSE app launcher with installed apps](images/webos-wsl/webos-apps.png)

Select **Settings Application** to open Settings.

![webOS OSE Settings on the General page](images/webos-wsl/webos-settings.png)

## Set up SSH from Windows

The WSL image runs Dropbear on port **2222** with SSH key authentication. WSL normally relays that port to Windows localhost while webOS is running. Use the Windows OpenSSH client to generate and provision a key. Choose a fresh filename if the example key already exists. For unattended ares use, press Enter at the passphrase prompts.

```powershell
$key = Join-Path $env:USERPROFILE '.ssh\webos_wsl_ed25519'
ssh-keygen -t ed25519 -f $key
wsl -d webOS -u root --exec /bin/sh -c 'umask 077; mkdir -p /home/root/.ssh; chmod 700 /home/root/.ssh'
Get-Content "$key.pub" | wsl -d webOS -u root --exec /bin/sh -c 'umask 077; tr -d \\r >> /home/root/.ssh/authorized_keys; chmod 600 /home/root/.ssh/authorized_keys'
wsl -d webOS -u root --exec /usr/sbin/dropbearkey -y -f /var/lib/dropbear/dropbear_rsa_host_key
ssh -o IdentitiesOnly=yes -i $key -p 2222 root@127.0.0.1 hostname
```

Compare the first SSH prompt's fingerprint with the preceding Dropbear output. A successful connection prints `webos-wsl2`. If the host key changes after a reinstall, verify the new fingerprint through WSL before replacing the old entry with `ssh-keygen -R "[127.0.0.1]:2222"`.

## Set up ares CLI

Install Node.js 22 and ensure Node and npm are on PATH. In PowerShell, use the `.cmd` launchers if script execution policy blocks npm's PowerShell shims.

```powershell
npm.cmd install -g @webos-tools/cli@3.2.6
ares-config.cmd --profile ose
ares-setup-device.cmd -a webOS -i "host=127.0.0.1" -i "port=2222" -i "username=root" -i "privatekey=webos_wsl_ed25519" -i "default=true"
ares-setup-device.cmd -l
ares-device.cmd -d webOS -i
ares-launch.cmd -d webOS com.webos.app.home
```

If a `webOS` entry already exists, use `-m` instead of `-a`. For an app package, run `ares-install.cmd -d webOS .\your-app.ipk` and then `ares-launch.cmd -d webOS <app-id>`.

![ares CLI listing the webOS target on port 2222 and its device information](images/webos-wsl/ares-device.png)

## Browser and YouTube

Open **Web Browser** and go to `https://www.webosose.org/`.

![webOS OSE website open in the webOS browser](images/webos-wsl/webos-browser.png)

Open the **YouTube** app from the dock or launch it with `ares-launch.cmd -d webOS com.webos.app.test.youtube`.

![YouTube app playing a video in the webOS window](images/webos-wsl/webos-youtube.png)

## Troubleshooting

- **SSH connection refused**. Keep the GUI shortcut or WSL terminal open. Run `wsl -d webOS --exec systemctl is-active dropbear` and `Test-NetConnection 127.0.0.1 -Port 2222` from Windows.
- **GUI slow to return after termination**. WebAppMgr is ordered to stop before D-Bus. A separate WSL GPU memory cleanup hang can still delay restart. Save work in any running WSL distributions, run `wsl --shutdown`, then reopen **webOS OSE (GUI)**. This stops the entire WSL VM.
- **GUI health**. Run `wsl -d webOS --exec systemctl is-active surface-manager-daemon webapp-mgr sam bootd`. The installer also checks `/dev/dxg`, the D3D12 libraries and the WSLg Wayland socket.
- **Root user session warning**. WSL can emit this while systemd is already PID 1. The installer filters host warnings when parsing in-distribution command output.

See the [Microsoft WSL networking guide](https://learn.microsoft.com/en-us/windows/wsl/networking) and the [webOS OSE CLI guide](https://www.webosose.org/docs/tools/sdk/cli/cli-user-guide/).

