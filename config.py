"""Configuration and startup management for the Doomsday Countdown Widget."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
import getpass
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import winreg
from xml.sax.saxutils import escape as xml_escape

IS_FROZEN = getattr(sys, "frozen", False)
APP_DIR = Path(sys.executable).resolve().parent if IS_FROZEN else Path(__file__).resolve().parent
BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))
ASSETS_DIR = BUNDLE_DIR / "assets"

STARTUP_VBS_NAME = "DoomsdayCountdownWidget.vbs"
TASK_NAME = "DoomsdayCountdownWidget"
RUN_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_REG_VALUE = "DoomsdayCountdownWidget"

VALID_SCALES = (0.8, 1.0, 1.25)
VALID_CYCLE_SECONDS = (5, 10, 20, 30)


def _is_dir_writable(folder: Path) -> bool:
    try:
        probe = folder / ".write_probe.tmp"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def _resolve_config_path() -> Path:
    """Keep config.json next to the app when writable; otherwise use %LOCALAPPDATA%."""
    local_cfg = APP_DIR / "config.json"
    if not IS_FROZEN or local_cfg.exists() or _is_dir_writable(APP_DIR):
        return local_cfg
    appdata_local = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
    cfg_dir = appdata_local / "DoomsdayCountdownWidget"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    return cfg_dir / "config.json"


CONFIG_PATH = _resolve_config_path()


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
    pause_on_hover: bool = False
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
            pause_on_hover=bool(raw.get("pause_on_hover", False)),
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
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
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
    """Return the legacy Startup folder VBScript path."""
    appdata = os.environ.get("APPDATA", str(Path.home() / "AppData" / "Roaming"))
    return Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / STARTUP_VBS_NAME


def _find_pythonw() -> str:
    exe_dir = Path(sys.executable).resolve().parent
    candidate = exe_dir / "pythonw.exe"
    if candidate.exists():
        return str(candidate)
    return sys.executable


def _autostart_command_parts() -> tuple[str, str, str]:
    """Return (executable, arguments, working_dir) for direct fast startup."""
    if IS_FROZEN:
        return str(Path(sys.executable).resolve()), "", str(APP_DIR)
    return _find_pythonw(), f'"{APP_DIR / "widget.py"}"', str(APP_DIR)


def _run_hidden(args: list[str]) -> subprocess.CompletedProcess[str]:
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.run(
        args,
        capture_output=True,
        text=True,
        timeout=5,
        creationflags=flags,
    )


def _has_scheduled_task() -> bool:
    try:
        res = _run_hidden(["schtasks", "/Query", "/TN", TASK_NAME])
        return res.returncode == 0
    except Exception:
        return False


def _has_run_registry_entry() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, RUN_REG_VALUE)
            return True
    except OSError:
        return False


def _set_run_registry_entry(enabled: bool) -> bool:
    try:
        if enabled:
            cmd, args, _ = _autostart_command_parts()
            full_cmd = f'"{cmd}" {args}'.strip()
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH) as key:
                winreg.SetValueEx(key, RUN_REG_VALUE, 0, winreg.REG_SZ, full_cmd)
        else:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_SET_VALUE) as key:
                try:
                    winreg.DeleteValue(key, RUN_REG_VALUE)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


def _create_fast_logon_task() -> bool:
    """Create a zero-delay ONLOGON Windows Scheduled Task running at normal priority."""
    domain = os.environ.get("USERDOMAIN", "")
    user_id = f"{domain}\\{getpass.getuser()}" if domain else getpass.getuser()
    cmd, args, work_dir = _autostart_command_parts()
    args_xml = f"\n      <Arguments>{xml_escape(args)}</Arguments>" if args else ""

    xml = f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <Triggers>
    <LogonTrigger>
      <Enabled>true</Enabled>
      <UserId>{xml_escape(user_id)}</UserId>
    </LogonTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>{xml_escape(user_id)}</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>false</AllowHardTerminate>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>false</Hidden>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Priority>5</Priority>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{xml_escape(cmd)}</Command>{args_xml}
      <WorkingDirectory>{xml_escape(work_dir)}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>"""

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".xml", encoding="utf-16", delete=False) as tf:
            tf.write(xml)
            tmp_path = Path(tf.name)
        res = _run_hidden(["schtasks", "/Create", "/TN", TASK_NAME, "/XML", str(tmp_path), "/F"])
        return res.returncode == 0
    except Exception:
        return False
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


def _delete_scheduled_task() -> None:
    try:
        _run_hidden(["schtasks", "/Delete", "/TN", TASK_NAME, "/F"])
    except Exception:
        pass


def is_autostart_enabled() -> bool:
    """Check whether Windows auto-start is enabled via Scheduled Task, Run key, or legacy VBS."""
    return _has_scheduled_task() or _has_run_registry_entry() or get_startup_vbs_path().exists()


def set_autostart(enabled: bool) -> bool:
    """Enable or disable fast automatic launch on Windows login."""
    legacy_vbs = get_startup_vbs_path()
    try:
        if legacy_vbs.exists():
            legacy_vbs.unlink()
    except OSError:
        pass

    if enabled:
        if _create_fast_logon_task():
            _set_run_registry_entry(False)
            return True
        return _set_run_registry_entry(True)

    _delete_scheduled_task()
    return _set_run_registry_entry(False)


def migrate_legacy_autostart() -> None:
    """Upgrade any legacy Startup-folder .vbs entry to the faster ONLOGON task automatically."""
    if get_startup_vbs_path().exists():
        set_autostart(True)
