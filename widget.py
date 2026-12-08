"""Standalone Windows desktop widget for the Avengers: Doomsday countdown."""

from __future__ import annotations

import calendar
import ctypes
from ctypes import wintypes
from datetime import date, datetime, timedelta
import math
import sys
import time
import tkinter as tk
from tkinter import messagebox

from config import (
    VALID_CYCLE_SECONDS,
    VALID_SCALES,
    WidgetConfig,
    compute_elapsed_since,
    compute_progress,
    compute_remaining,
    is_autostart_enabled,
    load_config,
    migrate_legacy_autostart,
    parse_target_datetime,
    save_config,
    set_autostart,
)
from renderer import (
    THEME_ORDER,
    THEMES,
    get_theme_ui_colors,
    render_widget_frame,
    scaled_canvas_size,
)
from win32_utils import (
    GA_ROOT,
    GW_HWNDPREV,
    GWL_EXSTYLE,
    GWLP_HWNDPARENT,
    GWLP_WNDPROC,
    HWND_NOTOPMOST,
    HWND_TOPMOST,
    SWP_NOACTIVATE,
    SWP_NOMOVE,
    SWP_NOSIZE,
    SWP_NOZORDER,
    WINDOWPOS,
    WM_LBUTTONDBLCLK,
    WM_RBUTTONUP,
    WM_CONTEXTMENU,
    WM_TASKBARCREATED,
    WM_TRAYICON,
    WM_WINDOWPOSCHANGING,
    WNDPROC,
    WS_EX_APPWINDOW,
    WS_EX_LAYERED,
    WS_EX_TOOLWINDOW,
    WS_EX_TRANSPARENT,
    Win32TrayIcon,
    acquire_single_instance_mutex,
    clamp_to_virtual_screen,
    enable_dpi_awareness,
    find_desktop_host_hwnd,
    get_desktop_insert_after,
    is_occluded_by_foreground,
    push_layered_frame,
    release_mutex,
    user32,
)


class DoomsdayWidgetApp:
    """Borderless, draggable, configurable horizontal Windows desktop widget."""

    def __init__(self) -> None:
        enable_dpi_awareness()
        migrate_legacy_autostart()
        self.cfg: WidgetConfig = load_config()
        self._last_render_key: tuple | None = None
        self._drag_origin: tuple[int, int, int, int] | None = None
        self._edit_dialog: tk.Toplevel | None = None
        self._picker_dialog: tk.Toplevel | None = None

        self._theme_cycle_origin: float = time.monotonic()
        self._manual_transition: tuple[str, str, float] | None = None
        self._last_settled_theme: str = (
            self.cfg.theme_mode if self.cfg.theme_mode in THEMES else THEME_ORDER[0]
        )
        self._is_hovering: bool = False
        self._hover_started_at: float | None = None
        self._was_occluded: bool = False
        self._tick_after_id: str | None = None

        self.root = tk.Tk()
        self.root.title("Avengers: Doomsday Countdown")
        self.root.overrideredirect(True)

        cw, ch = self._current_canvas_size()
        if self.cfg.x is None or self.cfg.y is None:
            self._center_top_position(save=False)
        else:
            cx, cy = clamp_to_virtual_screen(self.cfg.x, self.cfg.y, cw, ch)
            if (cx, cy) != (self.cfg.x, self.cfg.y):
                self.cfg.x, self.cfg.y = cx, cy
                save_config(self.cfg)

        self.root.geometry(f"{cw}x{ch}+{self.cfg.x}+{self.cfg.y}")
        self.root.update_idletasks()

        self.hwnd = user32.GetAncestor(self.root.winfo_id(), GA_ROOT) or self.root.winfo_id()
        ex_style = user32.GetWindowLongPtrW(self.hwnd, GWL_EXSTYLE)
        ex_style = (ex_style | WS_EX_LAYERED | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW
        if self.cfg.click_through:
            ex_style |= WS_EX_TRANSPARENT
        user32.SetWindowLongPtrW(self.hwnd, GWL_EXSTYLE, ex_style)

        self._default_owner_hwnd = user32.GetWindowLongPtrW(self.hwnd, GWLP_HWNDPARENT)
        self._desktop_owner_hwnd = 0
        self.tray = Win32TrayIcon(self.hwnd, tooltip="Avengers: Doomsday Countdown")
        self.tray.show()

        self._wnd_proc_cb = WNDPROC(self._wnd_proc)
        self._orig_wnd_proc = user32.SetWindowLongPtrW(
            self.hwnd,
            GWLP_WNDPROC,
            ctypes.cast(self._wnd_proc_cb, ctypes.c_void_p).value,
        )
        self._apply_window_layer_mode()

        self._build_context_menu()
        self._bind_events()
        self._tick(force=True)

    def _current_canvas_size(self) -> tuple[int, int]:
        return scaled_canvas_size(self.cfg.scale)

    def _wnd_proc(self, hwnd: int, msg: int, wparam: int, lparam: int) -> int:
        if msg == WM_TRAYICON:
            event_code = lparam & 0xFFFF
            if event_code in (WM_RBUTTONUP, WM_CONTEXTMENU):
                pt = wintypes.POINT()
                if user32.GetCursorPos(ctypes.byref(pt)):
                    user32.SetForegroundWindow(self.hwnd)
                    self.root.after(0, lambda x=pt.x, y=pt.y: self._show_context_menu_at(x, y))
                return 0
            if event_code == WM_LBUTTONDBLCLK:
                self.root.after(0, self.open_edit_dialog)
                return 0
        elif WM_TASKBARCREATED and msg == WM_TASKBARCREATED:
            self.root.after(0, self.tray.show)

        res = user32.CallWindowProcW(self._orig_wnd_proc, hwnd, msg, wparam, lparam)
        if self.cfg.desktop_only and msg == WM_WINDOWPOSCHANGING and lparam:
            wp = ctypes.cast(lparam, ctypes.POINTER(WINDOWPOS)).contents
            wp.hwndInsertAfter = get_desktop_insert_after(self.hwnd, self._desktop_owner_hwnd)
            wp.flags &= ~SWP_NOZORDER
        return res

    def _apply_click_through(self) -> None:
        ex_style = user32.GetWindowLongPtrW(self.hwnd, GWL_EXSTYLE)
        if self.cfg.click_through:
            ex_style |= WS_EX_TRANSPARENT
        else:
            ex_style &= ~WS_EX_TRANSPARENT
        user32.SetWindowLongPtrW(self.hwnd, GWL_EXSTYLE, ex_style)

    def _apply_window_layer_mode(self) -> None:
        if self.cfg.desktop_only:
            self.cfg.always_on_top = False
            self.root.attributes("-topmost", False)
            desktop_host = find_desktop_host_hwnd()
            self._desktop_owner_hwnd = desktop_host
            if desktop_host and user32.IsWindowVisible(desktop_host):
                user32.SetWindowLongPtrW(self.hwnd, GWLP_HWNDPARENT, desktop_host)
            else:
                user32.SetWindowLongPtrW(self.hwnd, GWLP_HWNDPARENT, self._default_owner_hwnd)
            insert_after = get_desktop_insert_after(self.hwnd, desktop_host)
            user32.SetWindowPos(
                self.hwnd,
                insert_after,
                0,
                0,
                0,
                0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
            )
        else:
            self._desktop_owner_hwnd = 0
            user32.SetWindowLongPtrW(self.hwnd, GWLP_HWNDPARENT, self._default_owner_hwnd)
            self.root.attributes("-topmost", self.cfg.always_on_top)
            insert_after = HWND_TOPMOST if self.cfg.always_on_top else HWND_NOTOPMOST
            user32.SetWindowPos(
                self.hwnd,
                insert_after,
                0,
                0,
                0,
                0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
            )

    def _center_top_position(self, save: bool = True) -> None:
        cw, ch = self._current_canvas_size()
        screen_w = self.root.winfo_screenwidth()
        raw_x = max(16, (screen_w - cw) // 2)
        raw_y = 32
        self.cfg.x, self.cfg.y = clamp_to_virtual_screen(raw_x, raw_y, cw, ch)
        if save:
            save_config(self.cfg)

    def _build_context_menu(self) -> None:
        self._all_menus: list[tk.Menu] = []
        self.menu = tk.Menu(self.root, tearoff=0, bd=1)
        self._all_menus.append(self.menu)

        self.var_desktop_only = tk.BooleanVar(value=self.cfg.desktop_only)
        self.var_topmost = tk.BooleanVar(value=self.cfg.always_on_top)
        self.var_locked = tk.BooleanVar(value=self.cfg.locked)
        self.var_click_through = tk.BooleanVar(value=self.cfg.click_through)
        self.var_autostart = tk.BooleanVar(value=is_autostart_enabled())
        self.var_opacity = tk.DoubleVar(value=round(self.cfg.opacity, 2))
        self.var_scale = tk.DoubleVar(value=self.cfg.scale)
        self.var_theme = tk.StringVar(value=self.cfg.theme_mode)
        self.var_cycle_secs = tk.IntVar(value=self.cfg.theme_cycle_seconds)
        self.var_pause_hover = tk.BooleanVar(value=self.cfg.pause_on_hover)
        self.var_progress_bar = tk.BooleanVar(value=self.cfg.show_progress_bar)

        self.menu.add_command(label="Edit Event & Date/Time...", command=self.open_edit_dialog)
        self.menu.add_separator()
        self.menu.add_checkbutton(
            label="Desktop Only (Behind Windows)",
            variable=self.var_desktop_only,
            command=self._toggle_desktop_only,
        )
        self.menu.add_checkbutton(
            label="Always on Top",
            variable=self.var_topmost,
            command=self._toggle_topmost,
        )
        self.menu.add_checkbutton(
            label="Lock Position",
            variable=self.var_locked,
            command=self._toggle_locked,
        )
        self.menu.add_checkbutton(
            label="Click-Through (Use Tray to Unlock)",
            variable=self.var_click_through,
            command=self._toggle_click_through,
        )

        # Theme submenu
        theme_menu = tk.Menu(self.menu, tearoff=0)
        self._all_menus.append(theme_menu)
        theme_menu.add_radiobutton(
            label="Auto Cycle",
            variable=self.var_theme,
            value="cycle",
            command=lambda: self._set_theme_mode("cycle"),
        )
        theme_menu.add_separator()
        for key in THEME_ORDER:
            theme_menu.add_radiobutton(
                label=THEMES[key].label,
                variable=self.var_theme,
                value=key,
                command=lambda k=key: self._set_theme_mode(k),
            )
        theme_menu.add_separator()

        cycle_menu = tk.Menu(theme_menu, tearoff=0)
        self._all_menus.append(cycle_menu)
        for secs in VALID_CYCLE_SECONDS:
            label = f"{secs}s (Default)" if secs == 10 else f"{secs}s"
            cycle_menu.add_radiobutton(
                label=label,
                variable=self.var_cycle_secs,
                value=secs,
                command=lambda s=secs: self._set_cycle_seconds(s),
            )
        theme_menu.add_cascade(label="Cycle Duration", menu=cycle_menu)
        theme_menu.add_checkbutton(
            label="Pause Cycle on Hover",
            variable=self.var_pause_hover,
            command=self._toggle_pause_hover,
        )
        theme_menu.add_checkbutton(
            label="Show Progress Bar",
            variable=self.var_progress_bar,
            command=self._toggle_progress_bar,
        )
        self.menu.add_cascade(label="Theme & Display", menu=theme_menu)

        # Size submenu
        size_menu = tk.Menu(self.menu, tearoff=0)
        self._all_menus.append(size_menu)
        for label, val in (("Compact (80%)", 0.8), ("Default (100%)", 1.0), ("Large (125%)", 1.25)):
            size_menu.add_radiobutton(
                label=label,
                variable=self.var_scale,
                value=val,
                command=lambda v=val: self._set_scale(v),
            )
        self.menu.add_cascade(label="Size", menu=size_menu)

        # Opacity submenu
        opacity_menu = tk.Menu(self.menu, tearoff=0)
        self._all_menus.append(opacity_menu)
        for label, val in (("100%", 1.0), ("94% (Default)", 0.94), ("85%", 0.85), ("75%", 0.75)):
            opacity_menu.add_radiobutton(
                label=label,
                variable=self.var_opacity,
                value=val,
                command=lambda v=val: self._set_opacity(v),
            )
        self.menu.add_cascade(label="Opacity", menu=opacity_menu)

        self.menu.add_checkbutton(
            label="Start with Windows",
            variable=self.var_autostart,
            command=self._toggle_autostart,
        )
        self.menu.add_command(label="Reset Position", command=self._reset_position)
        self.menu.add_separator()
        self.menu.add_command(label="Exit Widget", command=self._exit_widget)
        self._style_context_menus()

    def _style_context_menus(self) -> None:
        colors = get_theme_ui_colors(self._last_settled_theme)
        for m in self._all_menus:
            m.configure(
                bg=colors["bg"],
                fg=colors["fg"],
                activebackground=colors["accent"],
                activeforeground="#ffffff",
                selectcolor=colors["label"],
            )

    def _bind_events(self) -> None:
        self.root.bind("<ButtonPress-1>", self._on_drag_start)
        self.root.bind("<B1-Motion>", self._on_drag_move)
        self.root.bind("<ButtonRelease-1>", self._on_drag_end)
        self.root.bind("<Double-Button-1>", lambda _e: self.open_edit_dialog())
        self.root.bind("<ButtonRelease-3>", self._show_context_menu)
        self.root.bind("<Enter>", self._on_hover_enter)
        self.root.bind("<Leave>", self._on_hover_leave)

    def _on_hover_enter(self, _event: tk.Event) -> None:
        if self._is_hovering:
            return
        self._is_hovering = True
        if self.cfg.pause_on_hover and self.cfg.theme_mode == "cycle":
            self._hover_started_at = time.monotonic()
            self._tick(force=True)

    def _on_hover_leave(self, _event: tk.Event) -> None:
        if not self._is_hovering:
            return
        self._is_hovering = False
        if self._hover_started_at is not None:
            self._theme_cycle_origin += max(0.0, time.monotonic() - self._hover_started_at)
            self._hover_started_at = None
            self._tick(force=True)

    def _on_drag_start(self, event: tk.Event) -> None:
        if self.cfg.locked or self.cfg.click_through:
            return
        self._drag_origin = (
            event.x_root,
            event.y_root,
            self.root.winfo_x(),
            self.root.winfo_y(),
        )

    def _on_drag_move(self, event: tk.Event) -> None:
        if self.cfg.locked or self.cfg.click_through or self._drag_origin is None:
            return
        sx, sy, wx, wy = self._drag_origin
        nx = wx + (event.x_root - sx)
        ny = wy + (event.y_root - sy)
        self.root.geometry(f"+{nx}+{ny}")

    def _on_drag_end(self, _event: tk.Event) -> None:
        if self._drag_origin is not None:
            cw, ch = self._current_canvas_size()
            cx, cy = clamp_to_virtual_screen(self.root.winfo_x(), self.root.winfo_y(), cw, ch)
            if (cx, cy) != (self.root.winfo_x(), self.root.winfo_y()):
                self.root.geometry(f"+{cx}+{cy}")
            self.cfg.x = cx
            self.cfg.y = cy
            save_config(self.cfg)
            self._drag_origin = None

    def _show_context_menu(self, event: tk.Event) -> None:
        self._show_context_menu_at(event.x_root, event.y_root)

    def _show_context_menu_at(self, x_root: int, y_root: int) -> None:
        self.var_desktop_only.set(self.cfg.desktop_only)
        self.var_topmost.set(self.cfg.always_on_top)
        self.var_locked.set(self.cfg.locked)
        self.var_click_through.set(self.cfg.click_through)
        self.var_autostart.set(is_autostart_enabled())
        self.var_theme.set(self.cfg.theme_mode)
        self.var_cycle_secs.set(self.cfg.theme_cycle_seconds)
        self.var_scale.set(self.cfg.scale)
        self.var_pause_hover.set(self.cfg.pause_on_hover)
        self.var_progress_bar.set(self.cfg.show_progress_bar)
        self._style_context_menus()
        try:
            self.menu.tk_popup(x_root, y_root)
        finally:
            self.menu.grab_release()

    def _transition_duration(self) -> float:
        return min(1.2, max(0.5, self.cfg.theme_cycle_seconds * 0.35))

    def _active_theme_state(self) -> tuple[str, str | None, float, int | None]:
        """Return (theme_key, next_theme_key, transition_progress, ms_until_transition)."""
        now = time.monotonic()
        trans_secs = self._transition_duration()

        if self._manual_transition is not None:
            from_key, to_key, start_t = self._manual_transition
            p = (now - start_t) / trans_secs
            if 0.0 < p < 1.0:
                return from_key, to_key, p, None
            if p <= 0.0:
                return from_key, to_key, 0.01, None
            self._manual_transition = None

        if self.cfg.theme_mode in THEMES:
            return self.cfg.theme_mode, None, 0.0, None

        effective_now = self._hover_started_at if (self._hover_started_at is not None and self.cfg.pause_on_hover) else now
        cycle_secs = float(self.cfg.theme_cycle_seconds)
        elapsed = max(0.0, effective_now - self._theme_cycle_origin)
        slot_idx = int(elapsed // cycle_secs)
        in_slot = elapsed - slot_idx * cycle_secs
        cur_key = THEME_ORDER[slot_idx % len(THEME_ORDER)]
        next_key = THEME_ORDER[(slot_idx + 1) % len(THEME_ORDER)]
        trans_start = cycle_secs - trans_secs

        if in_slot >= trans_start:
            p = max(0.01, min(0.999, (in_slot - trans_start) / trans_secs))
            return cur_key, next_key, p, None

        if self._hover_started_at is not None and self.cfg.pause_on_hover:
            return cur_key, None, 0.0, None

        ms_until_trans = max(16, int((trans_start - in_slot) * 1000) + 5)
        return cur_key, None, 0.0, ms_until_trans

    def _set_theme_mode(self, mode: str) -> None:
        prev_key = self._last_settled_theme
        self._hover_started_at = None
        self.cfg.theme_mode = mode
        if mode == "cycle":
            self._theme_cycle_origin = time.monotonic()
            target_key = THEME_ORDER[0]
        else:
            target_key = mode

        if prev_key != target_key:
            self._manual_transition = (prev_key, target_key, time.monotonic())
        else:
            self._manual_transition = None

        save_config(self.cfg)
        self._tick(force=True)

    def _set_cycle_seconds(self, secs: int) -> None:
        self.cfg.theme_cycle_seconds = secs
        self._theme_cycle_origin = time.monotonic()
        self._hover_started_at = time.monotonic() if (self._is_hovering and self.cfg.pause_on_hover) else None
        save_config(self.cfg)
        self._tick(force=True)

    def _toggle_pause_hover(self) -> None:
        self.cfg.pause_on_hover = bool(self.var_pause_hover.get())
        if not self.cfg.pause_on_hover and self._hover_started_at is not None:
            self._theme_cycle_origin += max(0.0, time.monotonic() - self._hover_started_at)
            self._hover_started_at = None
        elif self.cfg.pause_on_hover and self._is_hovering and self.cfg.theme_mode == "cycle":
            self._hover_started_at = time.monotonic()
        save_config(self.cfg)
        self._tick(force=True)

    def _toggle_progress_bar(self) -> None:
        self.cfg.show_progress_bar = bool(self.var_progress_bar.get())
        save_config(self.cfg)
        self._tick(force=True)

    def _set_scale(self, value: float) -> None:
        self.cfg.scale = min(VALID_SCALES, key=lambda s: abs(s - value))
        cw, ch = self._current_canvas_size()
        cx, cy = clamp_to_virtual_screen(self.root.winfo_x(), self.root.winfo_y(), cw, ch)
        self.cfg.x, self.cfg.y = cx, cy
        self.root.geometry(f"{cw}x{ch}+{cx}+{cy}")
        save_config(self.cfg)
        self._tick(force=True)

    def _toggle_desktop_only(self) -> None:
        self.cfg.desktop_only = bool(self.var_desktop_only.get())
        if self.cfg.desktop_only:
            self.cfg.always_on_top = False
            self.var_topmost.set(False)
        self._apply_window_layer_mode()
        save_config(self.cfg)
        self._tick(force=True)

    def _toggle_topmost(self) -> None:
        self.cfg.always_on_top = bool(self.var_topmost.get())
        if self.cfg.always_on_top:
            self.cfg.desktop_only = False
            self.var_desktop_only.set(False)
        self._apply_window_layer_mode()
        save_config(self.cfg)
        self._tick(force=True)

    def _toggle_locked(self) -> None:
        self.cfg.locked = bool(self.var_locked.get())
        save_config(self.cfg)
        self._tick(force=True)

    def _toggle_click_through(self) -> None:
        self.cfg.click_through = bool(self.var_click_through.get())
        self._apply_click_through()
        save_config(self.cfg)
        self._tick(force=True)

    def _set_opacity(self, value: float) -> None:
        self.cfg.opacity = value
        save_config(self.cfg)
        self._tick(force=True)

    def _toggle_autostart(self) -> None:
        desired = bool(self.var_autostart.get())
        ok = set_autostart(desired)
        if not ok:
            self.var_autostart.set(is_autostart_enabled())
            messagebox.showerror("Startup Error", "Could not update Windows auto-start settings.")

    def _reset_position(self) -> None:
        self._center_top_position(save=True)
        cw, ch = self._current_canvas_size()
        self.root.geometry(f"{cw}x{ch}+{self.cfg.x}+{self.cfg.y}")

    def _exit_widget(self) -> None:
        if self._tick_after_id is not None:
            try:
                self.root.after_cancel(self._tick_after_id)
            except tk.TclError:
                pass
            self._tick_after_id = None
        self.tray.destroy()
        if getattr(self, "_orig_wnd_proc", 0):
            user32.SetWindowLongPtrW(self.hwnd, GWLP_WNDPROC, self._orig_wnd_proc)
            self._orig_wnd_proc = 0
        self.root.destroy()

    def _position_dialog(
        self,
        dlg: tk.Toplevel,
        anchor_x: int,
        anchor_y: int,
        anchor_w: int,
        anchor_h: int,
        min_width: int = 440,
    ) -> None:
        """Size a Toplevel to its requested content and place it within screen bounds."""
        dlg.update_idletasks()
        w = max(min_width, dlg.winfo_reqwidth())
        h = dlg.winfo_reqheight()
        px = anchor_x + (anchor_w - w) // 2
        py = anchor_y + anchor_h + 10
        _, top_v, _, bottom_v = (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        if py + h > bottom_v - 40:
            py = anchor_y - h - 10
        px, py = clamp_to_virtual_screen(px, py, w, h, pad=16)
        if py < top_v + 16:
            py = top_v + 16
        dlg.geometry(f"{w}x{h}+{px}+{py}")

    def _open_datetime_picker(self, parent: tk.Toplevel, dt_var: tk.StringVar) -> None:
        """Open a theme-matched calendar and time picker for target date & time."""
        if self._picker_dialog is not None and self._picker_dialog.winfo_exists():
            self._picker_dialog.lift()
            self._picker_dialog.focus_force()
            return

        colors = get_theme_ui_colors(self._last_settled_theme)
        initial_dt = parse_target_datetime(dt_var.get()) or datetime.now().replace(microsecond=0)
        selected_date = date(initial_dt.year, initial_dt.month, initial_dt.day)
        view_year = initial_dt.year
        view_month = initial_dt.month

        picker = tk.Toplevel(parent)
        self._picker_dialog = picker
        picker.withdraw()
        picker.title("Select Target Date & Time")
        picker.configure(bg=colors["bg"])
        picker.resizable(False, False)
        picker.transient(parent)
        picker.attributes("-topmost", True)
        picker.grab_set()

        frame = tk.Frame(picker, bg=colors["bg"], padx=16, pady=14)
        frame.pack(fill="both", expand=True)

        nav = tk.Frame(frame, bg=colors["bg"])
        nav.pack(fill="x", pady=(0, 8))

        nav_btn_kw = {
            "bg": colors["btn_bg"],
            "fg": colors["fg"],
            "activebackground": colors["accent"],
            "activeforeground": "#ffffff",
            "relief": "flat",
            "width": 3,
            "pady": 3,
            "font": ("Segoe UI", 9, "bold"),
            "cursor": "hand2",
        }
        month_label = tk.Label(nav, text="", bg=colors["bg"], fg=colors["fg"], font=("Segoe UI", 10, "bold"))

        grid_frame = tk.Frame(
            frame,
            bg=colors["surface"],
            padx=6,
            pady=6,
            highlightthickness=1,
            highlightbackground=colors["border"],
        )
        preview_var = tk.StringVar()

        cal = calendar.Calendar(firstweekday=6)
        day_buttons: list[list[tk.Button]] = []

        for col, name in enumerate(("Su", "Mo", "Tu", "We", "Th", "Fr", "Sa")):
            tk.Label(
                grid_frame,
                text=name,
                bg=colors["surface"],
                fg=colors["label"],
                font=("Segoe UI", 8, "bold"),
                width=4,
            ).grid(row=0, column=col, padx=2, pady=(0, 4))

        for r in range(6):
            row_btns: list[tk.Button] = []
            for c in range(7):
                btn = tk.Button(
                    grid_frame,
                    text="",
                    width=4,
                    relief="flat",
                    font=("Consolas", 9, "bold"),
                    pady=4,
                    cursor="hand2",
                )
                btn.grid(row=r + 1, column=c, padx=2, pady=2)
                row_btns.append(btn)
            day_buttons.append(row_btns)

        def _refresh_calendar() -> None:
            month_label.config(text=f"{calendar.month_name[view_month]} {view_year}")
            preview_var.set(f"Selected Date: {selected_date.strftime('%Y-%m-%d')}")
            today = date.today()
            weeks = cal.monthdatescalendar(view_year, view_month)
            while len(weeks) < 6:
                last_day = weeks[-1][-1]
                weeks.append([last_day + timedelta(days=i + 1) for i in range(7)])

            for r in range(6):
                for c in range(7):
                    d = weeks[r][c]
                    btn = day_buttons[r][c]
                    in_month = d.month == view_month
                    is_selected = d == selected_date
                    is_today = d == today

                    if is_selected:
                        bg, fg = colors["accent"], "#ffffff"
                    elif is_today:
                        bg, fg = colors["today_bg"], colors["label"]
                    elif in_month:
                        bg, fg = colors["surface_alt"], colors["fg"]
                    else:
                        bg, fg = colors["bg"], colors["muted"]

                    btn.config(
                        text=str(d.day),
                        bg=bg,
                        fg=fg,
                        activebackground=colors["accent_hover"],
                        activeforeground="#ffffff",
                        command=lambda picked=d: _pick_day(picked),
                    )

        def _pick_day(picked: date) -> None:
            nonlocal selected_date, view_year, view_month
            selected_date = picked
            view_year = picked.year
            view_month = picked.month
            _refresh_calendar()

        def _shift_month(delta_months: int) -> None:
            nonlocal view_year, view_month
            total = view_year * 12 + (view_month - 1) + delta_months
            view_year, m0 = divmod(total, 12)
            view_month = m0 + 1
            _refresh_calendar()

        tk.Button(nav, text="<<", command=lambda: _shift_month(-12), **nav_btn_kw).pack(side="left")
        tk.Button(nav, text="<", command=lambda: _shift_month(-1), **nav_btn_kw).pack(side="left", padx=(4, 0))
        month_label.pack(side="left", expand=True)
        tk.Button(
            nav,
            text="Today",
            command=lambda: _pick_day(date.today()),
            bg=colors["btn_bg"],
            fg=colors["label"],
            activebackground=colors["accent"],
            activeforeground="#ffffff",
            relief="flat",
            padx=8,
            pady=3,
            font=("Segoe UI", 8, "bold"),
            cursor="hand2",
        ).pack(side="right", padx=(6, 0))
        tk.Button(nav, text=">", command=lambda: _shift_month(1), **nav_btn_kw).pack(side="right", padx=(4, 0))
        tk.Button(nav, text=">>", command=lambda: _shift_month(12), **nav_btn_kw).pack(side="right")

        grid_frame.pack(fill="x", pady=(0, 8))

        tk.Label(
            frame,
            textvariable=preview_var,
            bg=colors["bg"],
            fg=colors["label"],
            font=("Consolas", 9, "bold"),
        ).pack(anchor="w", pady=(0, 8))

        time_box = tk.Frame(
            frame,
            bg=colors["surface"],
            padx=10,
            pady=8,
            highlightthickness=1,
            highlightbackground=colors["border"],
        )
        time_box.pack(fill="x", pady=(0, 10))

        tk.Label(
            time_box,
            text="TIME (24H)",
            bg=colors["surface"],
            fg=colors["label"],
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left", padx=(0, 12))

        hour_var = tk.StringVar(value=f"{initial_dt.hour:02d}")
        min_var = tk.StringVar(value=f"{initial_dt.minute:02d}")
        sec_var = tk.StringVar(value=f"{initial_dt.second:02d}")

        spin_kw = {
            "width": 3,
            "wrap": True,
            "format": "%02.0f",
            "bg": colors["bg"],
            "fg": colors["fg"],
            "buttonbackground": colors["btn_bg"],
            "insertbackground": colors["label"],
            "relief": "flat",
            "highlightthickness": 1,
            "highlightbackground": colors["border"],
            "font": ("Consolas", 11, "bold"),
            "justify": "center",
        }

        tk.Spinbox(time_box, from_=0, to=23, textvariable=hour_var, **spin_kw).pack(side="left")
        tk.Label(time_box, text=":", bg=colors["surface"], fg=colors["label"], font=("Consolas", 11, "bold")).pack(
            side="left", padx=4
        )
        tk.Spinbox(time_box, from_=0, to=59, textvariable=min_var, **spin_kw).pack(side="left")
        tk.Label(time_box, text=":", bg=colors["surface"], fg=colors["label"], font=("Consolas", 11, "bold")).pack(
            side="left", padx=4
        )
        tk.Spinbox(time_box, from_=0, to=59, textvariable=sec_var, **spin_kw).pack(side="left")

        err_var = tk.StringVar(value="")
        tk.Label(frame, textvariable=err_var, bg=colors["bg"], fg="#f87171", font=("Segoe UI", 8)).pack(
            anchor="w", pady=(0, 4)
        )

        btn_row = tk.Frame(frame, bg=colors["bg"])
        btn_row.pack(fill="x", pady=(4, 0))

        def _on_apply() -> None:
            try:
                hh = int(hour_var.get())
                mm = int(min_var.get())
                ss = int(sec_var.get())
            except ValueError:
                err_var.set("Enter numeric HH, MM, SS values.")
                return
            if not (0 <= hh <= 23 and 0 <= mm <= 59 and 0 <= ss <= 59):
                err_var.set("Time must be within 00:00:00 - 23:59:59.")
                return
            chosen = datetime(selected_date.year, selected_date.month, selected_date.day, hh, mm, ss)
            dt_var.set(chosen.strftime("%Y-%m-%d %H:%M:%S"))
            picker.destroy()

        tk.Button(
            btn_row,
            text="Apply Date & Time",
            command=_on_apply,
            bg=colors["accent"],
            fg="#ffffff",
            activebackground=colors["accent_hover"],
            activeforeground="#ffffff",
            relief="flat",
            padx=12,
            pady=6,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        ).pack(side="right")

        tk.Button(
            btn_row,
            text="Cancel",
            command=picker.destroy,
            bg=colors["btn_bg"],
            fg=colors["fg"],
            activebackground=colors["btn_hover"],
            activeforeground="#ffffff",
            relief="flat",
            padx=12,
            pady=6,
            font=("Segoe UI", 9),
            cursor="hand2",
        ).pack(side="right", padx=(0, 8))

        _refresh_calendar()
        picker.bind("<Return>", lambda _e: _on_apply())
        picker.bind("<Escape>", lambda _e: picker.destroy())
        self._position_dialog(
            picker,
            parent.winfo_x(),
            parent.winfo_y(),
            parent.winfo_width(),
            parent.winfo_height(),
            min_width=320,
        )
        picker.deiconify()
        picker.focus_force()

    def open_edit_dialog(self) -> None:
        """Open a theme-matched dialog to edit the event name and target date/time."""
        if self._edit_dialog is not None and self._edit_dialog.winfo_exists():
            self._edit_dialog.lift()
            self._edit_dialog.focus_force()
            return

        colors = get_theme_ui_colors(self._last_settled_theme)
        dlg = tk.Toplevel(self.root)
        self._edit_dialog = dlg
        dlg.withdraw()
        dlg.title("Configure Countdown Event")
        dlg.configure(bg=colors["bg"])
        dlg.resizable(False, False)
        dlg.attributes("-topmost", True)

        label_kw = {"bg": colors["bg"], "fg": colors["label"], "font": ("Segoe UI", 9, "bold")}
        entry_kw = {
            "bg": colors["surface"],
            "fg": colors["fg"],
            "insertbackground": colors["label"],
            "relief": "flat",
            "highlightthickness": 1,
            "highlightbackground": colors["border"],
            "highlightcolor": colors["accent_hover"],
            "font": ("Consolas", 10),
        }

        frame = tk.Frame(dlg, bg=colors["bg"], padx=18, pady=14)
        frame.pack(fill="both", expand=True)

        tk.Label(frame, text="EVENT NAME", **label_kw).pack(anchor="w")
        event_var = tk.StringVar(value=self.cfg.event_name)
        event_entry = tk.Entry(frame, textvariable=event_var, **entry_kw)
        event_entry.pack(fill="x", pady=(4, 10), ipady=5)

        tk.Label(frame, text="TARGET DATE & TIME (YYYY-MM-DD HH:MM:SS)", **label_kw).pack(anchor="w")
        dt_var = tk.StringVar(value=self.cfg.target_datetime)

        dt_row = tk.Frame(frame, bg=colors["bg"])
        dt_row.pack(fill="x", pady=(4, 8))

        dt_entry = tk.Entry(dt_row, textvariable=dt_var, **entry_kw)
        dt_entry.pack(side="left", fill="x", expand=True, ipady=5)

        tk.Button(
            dt_row,
            text="Calendar...",
            command=lambda: self._open_datetime_picker(dlg, dt_var),
            bg=colors["btn_bg"],
            fg=colors["fg"],
            activebackground=colors["accent"],
            activeforeground="#ffffff",
            relief="flat",
            padx=10,
            pady=4,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        ).pack(side="left", padx=(8, 0))

        preset_row = tk.Frame(frame, bg=colors["bg"])
        preset_row.pack(fill="x", pady=(0, 8))

        def _apply_offset(delta: timedelta) -> None:
            dt = (datetime.now() + delta).replace(microsecond=0)
            dt_var.set(dt.strftime("%Y-%m-%d %H:%M:%S"))

        for text, delta in (("+1 Hour", timedelta(hours=1)), ("+1 Day", timedelta(days=1)), ("+7 Days", timedelta(days=7))):
            tk.Button(
                preset_row,
                text=text,
                command=lambda d=delta: _apply_offset(d),
                bg=colors["surface"],
                fg=colors["fg"],
                activebackground=colors["btn_hover"],
                activeforeground="#ffffff",
                relief="flat",
                padx=8,
                pady=3,
                font=("Segoe UI", 8, "bold"),
                cursor="hand2",
            ).pack(side="left", padx=(0, 6))

        err_var = tk.StringVar(value="")
        tk.Label(frame, textvariable=err_var, bg=colors["bg"], fg="#f87171", font=("Segoe UI", 9)).pack(
            anchor="w", pady=(0, 6)
        )

        btn_row = tk.Frame(frame, bg=colors["bg"])
        btn_row.pack(fill="x", pady=(4, 0))

        def _on_save() -> None:
            parsed = parse_target_datetime(dt_var.get())
            if parsed is None:
                err_var.set("Use format: YYYY-MM-DD HH:MM:SS (e.g. 2026-12-18 18:00:00)")
                return
            new_target = parsed.strftime("%Y-%m-%d %H:%M:%S")
            if new_target != self.cfg.target_datetime:
                self.cfg.countdown_start = datetime.now().replace(microsecond=0).strftime("%Y-%m-%d %H:%M:%S")
            self.cfg.event_name = event_var.get().strip() or "UNTITLED EVENT"
            self.cfg.target_datetime = new_target
            save_config(self.cfg)
            self._tick(force=True)
            dlg.destroy()

        tk.Button(
            btn_row,
            text="Save Event",
            command=_on_save,
            bg=colors["accent"],
            fg="#ffffff",
            activebackground=colors["accent_hover"],
            activeforeground="#ffffff",
            relief="flat",
            padx=14,
            pady=6,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        ).pack(side="right")

        tk.Button(
            btn_row,
            text="Cancel",
            command=dlg.destroy,
            bg=colors["btn_bg"],
            fg=colors["fg"],
            activebackground=colors["btn_hover"],
            activeforeground="#ffffff",
            relief="flat",
            padx=12,
            pady=6,
            font=("Segoe UI", 9),
            cursor="hand2",
        ).pack(side="right", padx=(0, 8))

        dlg.bind("<Return>", lambda _e: _on_save())
        dlg.bind("<Escape>", lambda _e: dlg.destroy())
        cw, ch = self._current_canvas_size()
        self._position_dialog(
            dlg,
            self.root.winfo_x(),
            self.root.winfo_y(),
            cw,
            ch,
            min_width=460,
        )
        dlg.deiconify()
        event_entry.focus_set()

    def _tick(self, force: bool = False) -> None:
        tick_start = time.perf_counter()
        if self._tick_after_id is not None:
            try:
                self.root.after_cancel(self._tick_after_id)
            except tk.TclError:
                pass
            self._tick_after_id = None

        if self.cfg.desktop_only:
            if not self._desktop_owner_hwnd or not user32.IsWindow(self._desktop_owner_hwnd):
                self._apply_window_layer_mode()
            elif user32.GetWindow(self._desktop_owner_hwnd, GW_HWNDPREV) != self.hwnd:
                insert_after = get_desktop_insert_after(self.hwnd, self._desktop_owner_hwnd)
                user32.SetWindowPos(
                    self.hwnd,
                    insert_after,
                    0,
                    0,
                    0,
                    0,
                    SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
                )

        cw, ch = self._current_canvas_size()
        wx = self.cfg.x or 0
        wy = self.cfg.y or 0
        occluded = (
            self.cfg.desktop_only
            and not force
            and is_occluded_by_foreground(self.hwnd, self._desktop_owner_hwnd, (wx, wy, wx + cw, wy + ch))
        )
        if occluded:
            self._was_occluded = True
            self._tick_after_id = self.root.after(450, self._tick)
            return

        if self._was_occluded:
            self._was_occluded = False
            force = True

        days, hours, minutes, seconds, is_reached, parsed_target = compute_remaining(
            self.cfg.target_datetime
        )
        target_label = (
            parsed_target.strftime("%b %d, %Y  %H:%M")
            if parsed_target is not None
            else "INVALID DATE"
        )
        elapsed_units = compute_elapsed_since(self.cfg.target_datetime) if is_reached else None
        progress_ratio = (
            compute_progress(self.cfg.countdown_start, self.cfg.target_datetime)
            if self.cfg.show_progress_bar
            else None
        )

        theme_key, next_theme_key, transition_progress, ms_until_trans = self._active_theme_state()
        is_transitioning = next_theme_key is not None and 0.0 < transition_progress < 1.0
        hover_paused = self._hover_started_at is not None and self.cfg.pause_on_hover and self.cfg.theme_mode == "cycle"
        if not is_transitioning:
            self._last_settled_theme = theme_key
            self.tray.update_accent(THEMES[theme_key].aura_rgb)

        finale_pulse = (0.5 + 0.5 * math.sin(time.monotonic() * 3.0)) if is_reached else 0.0

        render_key = (
            self.cfg.event_name,
            target_label,
            days,
            hours,
            minutes,
            seconds,
            is_reached,
            elapsed_units,
            self.cfg.locked,
            self.cfg.always_on_top,
            self.cfg.desktop_only,
            self.cfg.click_through,
            self.cfg.opacity,
            self.cfg.scale,
            round(progress_ratio, 4) if progress_ratio is not None else None,
            hover_paused,
            theme_key,
            next_theme_key,
            round(transition_progress, 3) if is_transitioning else 0.0,
            round(finale_pulse, 2) if is_reached else 0.0,
        )

        if force or is_transitioning or is_reached or render_key != self._last_render_key:
            frame = render_widget_frame(
                event_name=self.cfg.event_name,
                target_label=target_label,
                days=days,
                hours=hours,
                minutes=minutes,
                seconds=seconds,
                is_reached=is_reached,
                locked=self.cfg.locked,
                always_on_top=self.cfg.always_on_top,
                desktop_only=self.cfg.desktop_only,
                theme_key=theme_key,
                next_theme_key=next_theme_key,
                transition_progress=transition_progress,
                scale=self.cfg.scale,
                progress_ratio=progress_ratio,
                elapsed_units=elapsed_units,
                finale_pulse=finale_pulse,
                click_through=self.cfg.click_through,
                hover_paused=hover_paused,
            )
            push_layered_frame(self.hwnd, frame, self.cfg.opacity)
            self._last_render_key = render_key

        if is_transitioning:
            render_ms = int((time.perf_counter() - tick_start) * 1000)
            delay_ms = max(8, 33 - render_ms)
        elif is_reached:
            delay_ms = 90
        else:
            ms_into_sec = datetime.now().microsecond // 1000
            delay_ms = max(120, 1020 - ms_into_sec)
            if ms_until_trans is not None:
                delay_ms = min(delay_ms, ms_until_trans)

        self._tick_after_id = self.root.after(delay_ms, self._tick)

    def run(self) -> None:
        self.root.mainloop()


if __name__ == "__main__":
    allow_multiple = "--allow-multiple" in sys.argv
    mutex_handle = None if allow_multiple else acquire_single_instance_mutex()
    if not allow_multiple and mutex_handle is None:
        raise SystemExit(0)
    try:
        DoomsdayWidgetApp().run()
    finally:
        release_mutex(mutex_handle)
