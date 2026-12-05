"""Win32 helpers for layered rendering, desktop anchoring, mutex, occlusion, and tray icon."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from PIL import Image, ImageDraw

# Window style & positioning constants
GWL_EXSTYLE = -20
GWLP_HWNDPARENT = -8
GWLP_WNDPROC = -4
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000
GA_ROOT = 2

HWND_TOP = 0
HWND_BOTTOM = 1
HWND_TOPMOST = -1
HWND_NOTOPMOST = -2
GW_HWNDPREV = 3

SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010

WM_WINDOWPOSCHANGING = 0x0046
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONUP = 0x0205
WM_CONTEXTMENU = 0x007B
WM_APP = 0x8000
WM_TRAYICON = WM_APP + 1

# Layered window & GDI constants
ULW_ALPHA = 0x00000002
AC_SRC_OVER = 0x00
AC_SRC_ALPHA = 0x01
DIB_RGB_COLORS = 0
BI_RGB = 0

# Virtual screen metrics
SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79

# Tray constants
NIM_ADD = 0x00000000
NIM_MODIFY = 0x00000001
NIM_DELETE = 0x00000002
NIF_MESSAGE = 0x00000001
NIF_ICON = 0x00000002
NIF_TIP = 0x00000004

ERROR_ALREADY_EXISTS = 183


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [
        ("BlendOp", ctypes.c_ubyte),
        ("BlendFlags", ctypes.c_ubyte),
        ("SourceConstantAlpha", ctypes.c_ubyte),
        ("AlphaFormat", ctypes.c_ubyte),
    ]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [
        ("bmiHeader", BITMAPINFOHEADER),
        ("bmiColors", wintypes.DWORD * 3),
    ]


class WINDOWPOS(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("hwndInsertAfter", wintypes.HWND),
        ("x", ctypes.c_int),
        ("y", ctypes.c_int),
        ("cx", ctypes.c_int),
        ("cy", ctypes.c_int),
        ("flags", wintypes.UINT),
    ]


class ICONINFO(ctypes.Structure):
    _fields_ = [
        ("fIcon", wintypes.BOOL),
        ("xHotspot", wintypes.DWORD),
        ("yHotspot", wintypes.DWORD),
        ("hbmMask", wintypes.HBITMAP),
        ("hbmColor", wintypes.HBITMAP),
    ]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT),
        ("uFlags", wintypes.UINT),
        ("uCallbackMessage", wintypes.UINT),
        ("hIcon", wintypes.HICON),
        ("szTip", wintypes.WCHAR * 128),
        ("dwState", wintypes.DWORD),
        ("dwStateMask", wintypes.DWORD),
        ("szInfo", wintypes.WCHAR * 256),
        ("uVersion", wintypes.UINT),
        ("szInfoTitle", wintypes.WCHAR * 64),
        ("dwInfoFlags", wintypes.DWORD),
        ("guidItem", ctypes.c_ubyte * 16),
        ("hBalloonIcon", wintypes.HICON),
    ]


LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
ENUMWINDOWSPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
shell32 = ctypes.windll.shell32
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

# user32 prototypes
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetAncestor.restype = wintypes.HWND
user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.CallWindowProcW.argtypes = [
    ctypes.c_void_p,
    wintypes.HWND,
    wintypes.UINT,
    wintypes.WPARAM,
    wintypes.LPARAM,
]
user32.CallWindowProcW.restype = LRESULT
user32.SetWindowPos.argtypes = [
    wintypes.HWND,
    wintypes.HWND,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.UINT,
]
user32.SetWindowPos.restype = wintypes.BOOL
user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.FindWindowW.restype = wintypes.HWND
user32.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.FindWindowExW.restype = wintypes.HWND
user32.EnumWindows.argtypes = [ENUMWINDOWSPROC, wintypes.LPARAM]
user32.EnumWindows.restype = wintypes.BOOL
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetClassNameW.restype = ctypes.c_int
user32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetWindow.restype = wintypes.HWND
user32.IsWindow.argtypes = [wintypes.HWND]
user32.IsWindow.restype = wintypes.BOOL
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.IsIconic.argtypes = [wintypes.HWND]
user32.IsIconic.restype = wintypes.BOOL
user32.IsZoomed.argtypes = [wintypes.HWND]
user32.IsZoomed.restype = wintypes.BOOL
user32.GetForegroundWindow.argtypes = []
user32.GetForegroundWindow.restype = wintypes.HWND
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetWindowRect.restype = wintypes.BOOL
user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
user32.GetCursorPos.restype = wintypes.BOOL
user32.GetSystemMetrics.argtypes = [ctypes.c_int]
user32.GetSystemMetrics.restype = ctypes.c_int
user32.GetDC.argtypes = [wintypes.HWND]
user32.GetDC.restype = wintypes.HDC
user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
user32.ReleaseDC.restype = ctypes.c_int
user32.CreateIconIndirect.argtypes = [ctypes.POINTER(ICONINFO)]
user32.CreateIconIndirect.restype = wintypes.HICON
user32.DestroyIcon.argtypes = [wintypes.HICON]
user32.DestroyIcon.restype = wintypes.BOOL
user32.RegisterWindowMessageW.argtypes = [wintypes.LPCWSTR]
user32.RegisterWindowMessageW.restype = wintypes.UINT
user32.UpdateLayeredWindow.argtypes = [
    wintypes.HWND,
    wintypes.HDC,
    ctypes.POINTER(wintypes.POINT),
    ctypes.POINTER(wintypes.SIZE),
    wintypes.HDC,
    ctypes.POINTER(wintypes.POINT),
    wintypes.COLORREF,
    ctypes.POINTER(BLENDFUNCTION),
    wintypes.DWORD,
]
user32.UpdateLayeredWindow.restype = wintypes.BOOL

# gdi32 prototypes
gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
gdi32.CreateCompatibleDC.restype = wintypes.HDC
gdi32.DeleteDC.argtypes = [wintypes.HDC]
gdi32.DeleteDC.restype = wintypes.BOOL
gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
gdi32.SelectObject.restype = wintypes.HGDIOBJ
gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
gdi32.DeleteObject.restype = wintypes.BOOL
gdi32.CreateBitmap.argtypes = [ctypes.c_int, ctypes.c_int, wintypes.UINT, wintypes.UINT, ctypes.c_void_p]
gdi32.CreateBitmap.restype = wintypes.HBITMAP
gdi32.CreateDIBSection.argtypes = [
    wintypes.HDC,
    ctypes.POINTER(BITMAPINFO),
    wintypes.UINT,
    ctypes.POINTER(ctypes.c_void_p),
    wintypes.HANDLE,
    wintypes.DWORD,
]
gdi32.CreateDIBSection.restype = wintypes.HBITMAP

# shell32 & kernel32 prototypes
shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
shell32.Shell_NotifyIconW.restype = wintypes.BOOL
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL

WM_TASKBARCREATED = user32.RegisterWindowMessageW("TaskbarCreated")


def enable_dpi_awareness() -> None:
    """Opt into system DPI awareness so layered dimensions map 1:1 to screen pixels."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass


def acquire_single_instance_mutex(name: str = "Local\\DoomsdayCountdownWidgetMutex") -> int | None:
    """Acquire a named Win32 mutex; return handle if first instance, else None."""
    ctypes.set_last_error(0)
    handle = kernel32.CreateMutexW(None, False, name)
    if not handle:
        return None
    if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        kernel32.CloseHandle(handle)
        return None
    return int(handle)


def release_mutex(handle: int | None) -> None:
    if handle:
        kernel32.CloseHandle(handle)


def get_virtual_screen_bounds() -> tuple[int, int, int, int]:
    """Return (left, top, right, bottom) of the active Windows virtual screen."""
    vx = user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
    vy = user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
    vw = user32.GetSystemMetrics(SM_CXVIRTUALSCREEN)
    vh = user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)
    if vw <= 0 or vh <= 0:
        return 0, 0, 1920, 1080
    return vx, vy, vx + vw, vy + vh


def clamp_to_virtual_screen(x: int, y: int, w: int, h: int, pad: int = 8) -> tuple[int, int]:
    """Clamp window coordinates so the widget stays visible within virtual desktop bounds."""
    left, top, right, bottom = get_virtual_screen_bounds()
    max_x = max(left, right - w - pad)
    max_y = max(top, bottom - h - pad)
    nx = max(left + pad if right - left > w + pad * 2 else left, min(x, max_x))
    ny = max(top + pad if bottom - top > h + pad * 2 else top, min(y, max_y))
    return nx, ny


def find_desktop_host_hwnd() -> int:
    """Locate the Windows desktop shell window (Progman or WorkerW) hosting SHELLDLL_DefView."""
    progman = user32.FindWindowW("Progman", None)
    if progman and user32.FindWindowExW(progman, 0, "SHELLDLL_DefView", None):
        return progman

    found = 0
    class_buf = ctypes.create_unicode_buffer(64)

    def _enum_cb(hwnd: int, _lparam: int) -> bool:
        nonlocal found
        if user32.GetClassNameW(hwnd, class_buf, 64) and class_buf.value == "WorkerW":
            if user32.FindWindowExW(hwnd, 0, "SHELLDLL_DefView", None):
                found = hwnd
                return False
        return True

    user32.EnumWindows(ENUMWINDOWSPROC(_enum_cb), 0)
    return found or progman or 0


def get_desktop_insert_after(self_hwnd: int, desktop_host: int) -> int:
    """Return the HWND to insert after so self_hwnd sits just above desktop_host."""
    if not desktop_host or not user32.IsWindow(desktop_host):
        return HWND_BOTTOM

    prev_hwnd = user32.GetWindow(desktop_host, GW_HWNDPREV)
    while prev_hwnd == self_hwnd:
        prev_hwnd = user32.GetWindow(prev_hwnd, GW_HWNDPREV)
    return prev_hwnd if prev_hwnd else HWND_TOP


def is_occluded_by_foreground(
    widget_hwnd: int,
    desktop_hwnd: int,
    widget_rect: tuple[int, int, int, int],
) -> bool:
    """Return True when a maximized/fullscreen foreground window completely covers widget_rect."""
    fg = user32.GetForegroundWindow()
    if not fg or fg == widget_hwnd or fg == desktop_hwnd:
        return False
    if not user32.IsWindowVisible(fg) or user32.IsIconic(fg):
        return False

    class_buf = ctypes.create_unicode_buffer(64)
    if user32.GetClassNameW(fg, class_buf, 64):
        if class_buf.value in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
            return False

    rect = wintypes.RECT()
    if not user32.GetWindowRect(fg, ctypes.byref(rect)):
        return False

    wx0, wy0, wx1, wy1 = widget_rect
    covers = rect.left <= wx0 and rect.top <= wy0 and rect.right >= wx1 and rect.bottom >= wy1
    if not covers:
        return False

    # Require maximized state or large monitor-spanning window so small overlays don't pause updates
    if user32.IsZoomed(fg):
        return True
    fg_w = rect.right - rect.left
    fg_h = rect.bottom - rect.top
    return fg_w >= 1000 and fg_h >= 650


def _create_dib_from_rgba(img: Image.Image) -> tuple[int, int]:
    """Create a top-down 32-bit premultiplied BGRA DIBSection from a Pillow RGBA image."""
    premul = img.convert("RGBa")
    raw = premul.tobytes("raw", "BGRa")
    w, h = img.size

    bmi = BITMAPINFO()
    bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bmi.bmiHeader.biWidth = w
    bmi.bmiHeader.biHeight = -h
    bmi.bmiHeader.biPlanes = 1
    bmi.bmiHeader.biBitCount = 32
    bmi.bmiHeader.biCompression = BI_RGB

    screen_dc = user32.GetDC(0)
    bits_ptr = ctypes.c_void_p()
    hbitmap = gdi32.CreateDIBSection(
        screen_dc, ctypes.byref(bmi), DIB_RGB_COLORS, ctypes.byref(bits_ptr), None, 0
    )
    user32.ReleaseDC(0, screen_dc)

    if not hbitmap or not bits_ptr.value:
        if hbitmap:
            gdi32.DeleteObject(hbitmap)
        raise RuntimeError("Failed to create 32-bit DIB section.")

    ctypes.memmove(bits_ptr.value, raw, len(raw))
    return int(hbitmap), w


def push_layered_frame(hwnd: int, img: Image.Image, opacity: float) -> None:
    """Push a Pillow RGBA image to a Win32 WS_EX_LAYERED window with per-pixel alpha."""
    hbitmap, w = _create_dib_from_rgba(img)
    h = img.height
    screen_dc = user32.GetDC(0)
    mem_dc = gdi32.CreateCompatibleDC(screen_dc)
    old_obj = gdi32.SelectObject(mem_dc, hbitmap)
    try:
        src_pt = wintypes.POINT(0, 0)
        size = wintypes.SIZE(w, h)
        blend = BLENDFUNCTION(AC_SRC_OVER, 0, max(20, min(255, int(opacity * 255))), AC_SRC_ALPHA)
        user32.UpdateLayeredWindow(
            hwnd,
            screen_dc,
            None,
            ctypes.byref(size),
            mem_dc,
            ctypes.byref(src_pt),
            0,
            ctypes.byref(blend),
            ULW_ALPHA,
        )
    finally:
        gdi32.SelectObject(mem_dc, old_obj)
        gdi32.DeleteObject(hbitmap)
        gdi32.DeleteDC(mem_dc)
        user32.ReleaseDC(0, screen_dc)


def create_tray_hicon(accent_rgb: tuple[int, int, int] = (74, 222, 128)) -> int:
    """Create a 32x32 Win32 HICON emblem in memory for the system tray."""
    size = 32
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r, g, b = accent_rgb
    d.ellipse((1, 1, size - 2, size - 2), fill=(8, 18, 14, 255), outline=(r, g, b, 255), width=2)
    # Stylized 'A' emblem inside tray badge
    d.line([(9, 24), (16, 7), (21, 24)], fill=(r, g, b, 255), width=3)
    d.line([(11, 18), (22, 18)], fill=(236, 253, 245, 255), width=2)

    hbm_color, _ = _create_dib_from_rgba(img)
    hbm_mask = gdi32.CreateBitmap(size, size, 1, 1, None)
    icon_info = ICONINFO(True, 0, 0, hbm_mask, hbm_color)
    hicon = user32.CreateIconIndirect(ctypes.byref(icon_info))
    gdi32.DeleteObject(hbm_color)
    gdi32.DeleteObject(hbm_mask)
    return int(hicon)


class Win32TrayIcon:
    """Lightweight Shell_NotifyIconW wrapper bound to an existing window handle."""

    def __init__(self, hwnd: int, tooltip: str = "Doomsday Countdown Widget") -> None:
        self.hwnd = hwnd
        self.uid = 1001
        self.tooltip = tooltip[:127]
        self._accent: tuple[int, int, int] = (74, 222, 128)
        self._hicon: int = create_tray_hicon(self._accent)
        self._added: bool = False

    def _build_nid(self) -> NOTIFYICONDATAW:
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.hwnd
        nid.uID = self.uid
        nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        nid.uCallbackMessage = WM_TRAYICON
        nid.hIcon = self._hicon
        nid.szTip = self.tooltip
        return nid

    def show(self) -> None:
        nid = self._build_nid()
        ok = shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid))
        self._added = bool(ok)

    def update_accent(self, accent_rgb: tuple[int, int, int]) -> None:
        if accent_rgb == self._accent and self._added:
            return
        self._accent = accent_rgb
        new_icon = create_tray_hicon(accent_rgb)
        if not new_icon:
            return
        old_icon = self._hicon
        self._hicon = new_icon
        if self._added:
            nid = self._build_nid()
            shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))
        if old_icon:
            user32.DestroyIcon(old_icon)

    def destroy(self) -> None:
        if self._added:
            nid = NOTIFYICONDATAW()
            nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
            nid.hWnd = self.hwnd
            nid.uID = self.uid
            shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
            self._added = False
        if self._hicon:
            user32.DestroyIcon(self._hicon)
            self._hicon = 0
