"""Configuration and startup management for the Doomsday Countdown Widget."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
CONFIG_PATH = APP_DIR / "config.json"
STARTUP_VBS_NAME = "DoomsdayCountdownWidget.vbs"
VALID_SCALES = (0.8, 1.0, 1.25)
VALID_CYCLE_SECONDS = (5, 10, 20, 30)


def _default_target_str() -> str:
    target = (datetime.now() + timedelta(days=14)).replace(
        hour=18, minute=0, second=0, microsecond=0
    )
    return target.strftime("%Y-%m-%d %H:%M:%S")


def _now_str() -> str:
    return datetime.now().replace(microsecond=0).strftime("%Y-%m-%d %H:%M:%S")


@dataclass
class WidgetConfig:
    event_name: str = "AVENGERS: DOOMSDAY"
    target_datetime: str = ""
    countdown_start: str = ""
    x: int | None = None
    y: int | None = None
    scale: float = 1.0
    desktop_only: bool = True
    always_on_top: bool = False
    locked: bool = False
    click_through: bool = False
    opacity: float = 0.94
    theme_mode: str = "cycle"
    theme_cycle_seconds: int = 10
    pause_on_hover: bool = True
    show_progress_bar: bool = True

    def __post_init__(self) -> None:
        if not self.target_datetime:
            self.target_datetime = _default_target_str()
        if not self.countdown_start:
            self.countdown_start = _now_str()
        if self.desktop_only and self.always_on_top:
            self.always_on_top = False
        self.opacity = max(0.35, min(1.0, float(self.opacity)))
        self.scale = min(VALID_SCALES, key=lambda s: abs(s - float(self.scale)))
        if self.theme_mode not in ("cycle", "avengers", "fantastic_four", "xmen", "black_panther"):
            self.theme_mode = "cycle"
        self.theme_cycle_seconds = max(3, min(120, int(self.theme_cycle_seconds)))


def load_config() -> WidgetConfig:
    """Load configuration from config.json, creating defaults if missing."""
    if not CONFIG_PATH.exists():
        cfg = WidgetConfig()
        save_config(cfg)
        return cfg

    try:
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        always_on_top = bool(raw.get("always_on_top", False))
        desktop_only = bool(raw.get("desktop_only", not always_on_top))
        cfg = WidgetConfig(
            event_name=str(raw.get("event_name", "AVENGERS: DOOMSDAY")),
            target_datetime=str(raw.get("target_datetime", "") or _default_target_str()),
            countdown_start=str(raw.get("countdown_start", "") or _now_str()),
            x=raw.get("x"),
            y=raw.get("y"),
            scale=float(raw.get("scale", 1.0)),
            desktop_only=desktop_only,
            always_on_top=always_on_top,
            locked=bool(raw.get("locked", False)),
            click_through=bool(raw.get("click_through", False)),
            opacity=float(raw.get("opacity", 0.94)),
            theme_mode=str(raw.get("theme_mode", "cycle")),
            theme_cycle_seconds=int(raw.get("theme_cycle_seconds", 10)),
            pause_on_hover=bool(raw.get("pause_on_hover", True)),
            show_progress_bar=bool(raw.get("show_progress_bar", True)),
        )
        if "countdown_start" not in raw:
            save_config(cfg)
        return cfg
    except (OSError, ValueError, TypeError):
        cfg = WidgetConfig()
        save_config(cfg)
        return cfg


def save_config(cfg: WidgetConfig) -> None:
    """Persist configuration to config.json."""
    CONFIG_PATH.write_text(
        json.dumps(asdict(cfg), indent=2),
        encoding="utf-8",
    )


def parse_target_datetime(value: str) -> datetime | None:
    """Parse supported datetime string formats into a local naive datetime."""
    cleaned = value.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M"):
        try:
            return datetime.strptime(cleaned, fmt)
        except ValueError:
            continue
    return None


def compute_remaining(target_str: str) -> tuple[int, int, int, int, bool, datetime | None]:
    """Return (days, hours, minutes, seconds, is_reached, parsed_target)."""
    target = parse_target_datetime(target_str)
    if target is None:
        return 0, 0, 0, 0, False, None

    delta_sec = int((target - datetime.now()).total_seconds())
    if delta_sec <= 0:
        return 0, 0, 0, 0, True, target

    days, rem = divmod(delta_sec, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, seconds = divmod(rem, 60)
    return days, hours, minutes, seconds, False, target


def compute_elapsed_since(target_str: str) -> tuple[int, int, int, int]:
    """Return elapsed (days, hours, minutes, seconds) after target_str was reached."""
    target = parse_target_datetime(target_str)
    if target is None:
        return 0, 0, 0, 0
    elapsed_sec = max(0, int((datetime.now() - target).total_seconds()))
    days, rem = divmod(elapsed_sec, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, seconds = divmod(rem, 60)
    return days, hours, minutes, seconds


def compute_progress(start_str: str, target_str: str) -> float | None:
    """Return countdown completion ratio in [0.0, 1.0], or None if invalid."""
    target = parse_target_datetime(target_str)
    if target is None:
        return None
    start = parse_target_datetime(start_str)
    if start is None or start >= target:
        return 1.0 if datetime.now() >= target else 0.0
    total = (target - start).total_seconds()
    done = (datetime.now() - start).total_seconds()
    return max(0.0, min(1.0, done / total))


def get_startup_vbs_path() -> Path:
    """Return the Startup folder VBScript path for auto-start with Windows."""
    appdata = os.environ.get("APPDATA", str(Path.home() / "AppData" / "Roaming"))
    return Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / STARTUP_VBS_NAME


def is_autostart_enabled() -> bool:
    """Check whether the Startup launcher currently exists."""
    return get_startup_vbs_path().exists()


def _find_pythonw() -> str:
    exe_dir = Path(sys.executable).resolve().parent
    candidate = exe_dir / "pythonw.exe"
    if candidate.exists():
        return str(candidate)
    return sys.executable


def build_silent_vbs_content() -> str:
    """Build VBScript content that launches widget.py without a console window."""
    pythonw = _find_pythonw().replace('"', '""')
    widget_py = str(APP_DIR / "widget.py").replace('"', '""')
    return (
        'Set WshShell = CreateObject("WScript.Shell")\n'
        f'WshShell.CurrentDirectory = "{str(APP_DIR).replace(chr(34), chr(34)*2)}"\n'
        f'WshShell.Run """{pythonw}"" ""{widget_py}""", 0, False\n'
    )


def set_autostart(enabled: bool) -> bool:
    """Enable or disable automatic launch on Windows login."""
    startup_path = get_startup_vbs_path()
    try:
        if enabled:
            startup_path.parent.mkdir(parents=True, exist_ok=True)
            startup_path.write_text(build_silent_vbs_content(), encoding="utf-8")
        else:
            if startup_path.exists():
                startup_path.unlink()
        return True
    except OSError:
        return False
