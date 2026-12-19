# Setup Reference

This is a short setup reference. The authoritative install instructions are in
[README.md](../README.md) (German: [README.de.md](../README.de.md)):

```bash
bash scripts/install.sh
```

## After installation

1. If you selected global hotkeys, restart or log out and back in so the
   `input` group is active. Window/tray-only mode does not require this.
2. Run the verification script:

   ```bash
   bash scripts/verify.sh
   ```

3. Start the app manually:

   ```bash
   ./run.sh
   ```

4. Start the autostart service that `install.sh` already enabled:

   ```bash
   systemctl --user start blitztext-linux
   ```

<details>
<summary><b>Disable autostart again</b></summary>

```bash
systemctl --user stop blitztext-linux
systemctl --user disable blitztext-linux
```
</details>

## Compatibility matrix (diagnostic, not a support promise)

BlitztextLinux is developed and tested on **Kubuntu (KDE Plasma, Wayland)** and
has also completed a native clean-install and live functional pass on **Ubuntu
26.04 (GNOME, Wayland)**. The other systems below share the Ubuntu/Debian
package base, so `install.sh` runs on them, but they are not systematically
tested. This table documents observed or expected behavior and known risks — it
is **not** an official support statement.

| Target system | Expected session | Main risks | Status |
| :--- | :--- | :--- | :--- |
| Kubuntu 26.04, Plasma | Wayland | ydotool ≥ 1.0 via apt available; lowest risk | tested |
| Ubuntu 24.04, GNOME | Wayland | apt ydotool 0.1.x is client-only → no auto-paste (clipboard mode works); GNOME tray needs the AppIndicator extension | untested |
| Ubuntu 26.04, GNOME | Wayland | GNOME tray needs the AppIndicator extension; ydotool 1.0.4 is available via apt | tested 2026-08-10: Python 3.14.4, verify 17/0/0 before first config and 18/0/0 afterwards; window, tray, recording, local Whisper, hotkey, clipboard, auto-paste, autostart |
| Linux Mint 22.x, Cinnamon | X11 (default) | `xclip` is the required clipboard backend, not `wl-copy`; apt ydotool 0.1.x → no auto-paste | untested |
| Lubuntu 24.04, LXQt | X11 (default) | same as Mint: `xclip` required; Qt tray via StatusNotifier usually fine | untested |
| Lubuntu 26.04, LXQt | X11 or Wayland | session type decides the clipboard backend — run `scripts/verify.sh` to see which one applies | untested |

Xfce and MATE are expected to behave like the X11 rows above, but are not
tracked here.

Base functions when the listed session prerequisites are present:

- Transcription and clipboard copy (no `ydotool`, no `input` group needed).
- Window/tray operation without global hotkeys (`install.sh` offers this mode;
  `BLITZTEXT_NO_HOTKEY=1 bash scripts/install.sh` selects it non-interactively).

What is environment-dependent:

- **Auto-paste** needs a working `ydotoold` (ydotool ≥ 1.0).
- **Global hotkeys** need evdev access via the `input` group.
- **Clipboard backend**: `wl-copy` on Wayland, `xclip` on plain X11.
  `scripts/verify.sh` prints the detected session and which backend is required.

## Desktop session notes

BlitztextLinux is developed for KDE Plasma on Wayland and additionally verified
on Ubuntu 26.04 GNOME/Wayland, with X11 fallbacks where the underlying tools
support them.

- GUI startup needs a real desktop session: either a usable `WAYLAND_DISPLAY` socket
  or `DISPLAY` must be available. In headless shells, `scripts/verify.sh` can report
  a warning even when the installed dependencies are otherwise correct.
- Qt prefers Wayland when `WAYLAND_DISPLAY` points to an existing socket. If that
  variable is stale but `DISPLAY` is set, the launcher falls back to X11.
- Clipboard support uses `wl-copy`/`wl-paste` on Wayland and `xclip` on X11.
- GNOME needs an AppIndicator/StatusNotifier extension for the tray icon. Ubuntu
  26.04's default GNOME session provided a working StatusNotifier host in the
  verified native-install test.
- Auto-paste uses `ydotool`; terminal windows may need `Ctrl+Shift+V` instead of
  `Ctrl+V`, so the app detects known terminal window classes when possible.
- Global hotkeys still use `evdev`/the `input` group. A future desktop-native XDG
  GlobalShortcuts integration would be a larger replacement, not a small setup fix.

## Manual install

The package list, minimum versions and the full manual route (including the
Whisper engine via pipx) are maintained in the README, so they cannot drift
apart: see "Manual installation" in [README.md](../README.md#quick-install-recommended)
(German: [README.de.md](../README.de.md)). In short:

```bash
sudo apt install pulseaudio-utils wl-clipboard xclip ydotool ffmpeg python3-venv python3-evdev build-essential python3-dev socat pipx libxcb-cursor0
sudo usermod -aG input $USER   # only for global hotkeys; log out and in afterwards
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install --index-url https://download.pytorch.org/whl/cpu torch
.venv/bin/pip install "PyQt6>=6.4.0" "evdev>=1.6.0" "openai>=1.55.3" "pytest>=7.3.2" openai-whisper faster-whisper "setuptools>=84.1.0"
systemctl --user start ydotool.service   # optional, for auto-paste (ydotool >= 1.0)
./run.sh
```

This is the same set `scripts/install.sh` installs. The manual route sets up no
`blitztext-linux` systemd service and does not touch an existing one.

## Existing systemd service

`install.sh` always writes `~/.config/systemd/user/blitztext-linux.service`
(overwriting an existing file without a backup), then runs
`systemctl --user daemon-reload`, which can end a running Blitztext. Re-running
it from the same checkout writes an identical file; running it from another
checkout points the service there. It has no option to skip the service. To keep
an existing service untouched, use the manual install above.

## Troubleshooting

- If `xcodebuild` or XcodeGen appears in your notes, you are looking at an old macOS document.
- If install or runtime checks fail, start with `bash scripts/verify.sh`.
- If hotkeys do not trigger, confirm the `input` group membership and restart your session.
- A custom `XDG_RUNTIME_DIR` is checked on purpose: if any parent directory is
  group- or world-writable (Ubuntu's default umask 002 creates new folders as
  775), the recorder refuses to start with `Unsicheres Elternverzeichnis der
  Recorder-Runtime`. Create the parent with `mkdir -m 700`.
- Blitztext is single-instance: a second launch shows the running window and
  exits with 0. For a test instance use another `XDG_RUNTIME_DIR` and
  `XDG_CONFIG_HOME`.
- `QT_QPA_PLATFORM=offscreen` (or `minimal`) skips the display check, so the app
  can start in a shell without `WAYLAND_DISPLAY`/`DISPLAY`.
- Settings live in `$XDG_CONFIG_HOME/blitztext-linux/` (absolute path) or
  `~/.config/blitztext-linux/`. `./run.sh` reads `secrets.env` from the real `$HOME`.
- If auto-paste fails but transcription works, check `ydotool.service`, clipboard tooling, and the active desktop session.
