# Avengers: Doomsday — Standalone Windows Countdown Widget

A borderless, per-pixel transparent horizontal desktop countdown widget featuring animated 10-second theme cycling across **Avengers (Green)**, **Fantastic Four (Blue)**, **X-Men (Yellow)**, and **Black Panther (Violet)**, plus a Windows system tray icon and desktop-only layering.

## Launch

- **Double-click** `Launch Doomsday Widget.vbs` (or `Launch Doomsday Widget.bat`) to start the widget silently with no console window.
- Single-instance protection prevents duplicate overlapping widgets if launched more than once.

## Controls

- **Move**: Left-click and drag anywhere on the widget (position is saved automatically to `config.json` and clamped to active displays).
- **Edit Event & Date/Time**: **Double-click** the widget (or tray icon) or **Right-click → Edit Event & Date/Time...** (includes an interactive calendar & time picker).
- **Right-Click / System Tray Menu**:
  - **Desktop Only (Behind Windows)**: Keep the widget on the desktop behind open app windows (visible on `Win+D`, pauses animations automatically when covered by a fullscreen/maximized app).
  - **Always on Top**: Pin/unpin above other windows.
  - **Lock Position**: Prevent accidental dragging.
  - **Click-Through**: Pass mouse clicks straight through to desktop icons underneath (right-click the system tray icon to toggle off).
  - **Theme & Display**: Auto-cycle or pin a theme, pick cycle duration (`5s / 10s / 20s / 30s`), toggle **Pause Cycle on Hover**, and toggle the bottom **Progress Bar**.
  - **Size**: Choose **Compact (80%)**, **Default (100%)**, or **Large (125%)**.
  - **Opacity**: Switch between 100%, 94%, 85%, and 75%.
  - **Start with Windows**: Automatically add/remove a silent launcher in your Windows Startup folder.
  - **Reset Position**: Re-center near the top of your primary display.
  - **Exit Widget**: Close the widget and remove the tray icon.
