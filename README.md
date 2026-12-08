# Avengers: Doomsday — Standalone Windows Countdown Widget

A borderless, per-pixel transparent horizontal desktop countdown widget featuring animated 10-second theme cycling across **Avengers (Green)**, **Fantastic Four (Blue)**, **X-Men (Yellow)**, and **Black Panther (Violet)**, plus a Windows system tray icon and desktop-only layering.

![All Themes Showcase](screenshots/all-themes-showcase.png)

## Download & Install (No Python Required)

Download the latest Windows build from **[GitHub Releases](https://github.com/sankalpsana/doomsday-countdown-widget/releases/latest)**:
- **[Download Installer (`DoomsdayCountdownWidget-Setup.exe`)](https://github.com/sankalpsana/doomsday-countdown-widget/releases/latest/download/DoomsdayCountdownWidget-Setup.exe)** — Installs per-user under `%LOCALAPPDATA%\Programs\DoomsdayCountdownWidget` with Start Menu shortcuts and clean uninstallation.
- **[Download Portable Zip (`DoomsdayCountdownWidget-win64.zip`)](https://github.com/sankalpsana/doomsday-countdown-widget/releases/latest/download/DoomsdayCountdownWidget-win64.zip)** — Extract anywhere and run `DoomsdayWidget.exe` (fast `--onedir` bundle with zero `%TEMP%` extraction delay on boot).
  > *Note:* Because the binary is unsigned, Windows SmartScreen may show a one-time *"Windows protected your PC"* prompt on first download — click **More info → Run anyway**.

## Run from Source (Python 3.10+)

- Install Pillow (`pip install pillow`) and run `pythonw widget.py` (or `python widget.py`) to launch from source.
- Single-instance protection prevents duplicate overlapping widgets if launched more than once (pass `--allow-multiple` to override).

## Fast Boot Auto-Start

Enabling **Start with Windows** creates a zero-delay Windows Task Scheduler (`ONLOGON`) task (`DoomsdayCountdownWidget`) running at normal priority (automatically migrating any legacy `Startup` folder `.vbs`), so the widget appears immediately after sign-in rather than waiting behind Windows Startup folder throttling.

## Controls

- **Move**: Left-click and drag anywhere on the widget (position is saved automatically to `config.json` and clamped to active displays).
- **Edit Event & Date/Time**: **Double-click** the widget (or tray icon) or **Right-click → Edit Event & Date/Time...** (includes an interactive calendar & time picker).
- **Right-Click / System Tray Menu**:
  - **Desktop Only (Behind Windows)**: Keep the widget on the desktop behind open app windows (visible on `Win+D`, pauses animations automatically when covered by a fullscreen/maximized app).
  - **Always on Top**: Pin/unpin above other windows.
  - **Lock Position**: Prevent accidental dragging.
  - **Click-Through**: Pass mouse clicks straight through to desktop icons underneath (right-click the system tray icon to toggle off).
  - **Theme & Display**: Auto-cycle or pin a theme, pick cycle duration (`5s / 10s / 20s / 30s`), optionally toggle **Pause Cycle on Hover** (off by default), and toggle the bottom **Progress Bar**.
  - **Size**: Choose **Compact (80%)**, **Default (100%)**, or **Large (125%)**.
  - **Opacity**: Switch between 100%, 94%, 85%, and 75%.
  - **Start with Windows**: Add/remove the fast `ONLOGON` Windows Task Scheduler entry.
  - **Reset Position**: Re-center near the top of your primary display.
  - **Exit Widget**: Close the widget and remove the tray icon.

## Building Standalone Binaries

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

Creates `dist\DoomsdayWidget\DoomsdayWidget.exe`, `dist\DoomsdayCountdownWidget-win64.zip`, and `dist\DoomsdayCountdownWidget-Setup.exe` using an isolated `.build-venv` (`pillow` + `pyinstaller`) and Inno Setup 6.
