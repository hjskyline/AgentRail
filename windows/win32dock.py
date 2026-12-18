"""Observe Codex window geometry without reading window titles or screen content."""

from __future__ import annotations

import ctypes as C
from ctypes import wintypes as W
from functools import lru_cache
import os
from pathlib import PureWindowsPath
from typing import Optional
import sys

Rect = tuple[int, int, int, int]
Location = tuple[int, bool, Optional[Rect], Rect]

_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_DWMWA_EXTENDED_FRAME_BOUNDS = 9
_DWMWA_CLOAKED = 14
_MONITOR_DEFAULTTOPRIMARY = 1
_MONITOR_DEFAULTTONEAREST = 2
_GW_OWNER = 4


class _MonitorInfo(C.Structure):
    _fields_ = [
        ("cbSize", W.DWORD),
        ("rcMonitor", W.RECT),
        ("rcWork", W.RECT),
        ("dwFlags", W.DWORD),
    ]


def _bind(lib, name, result, *args):
    fn = getattr(lib, name)
    fn.restype = result
    fn.argtypes = args
    return fn


@lru_cache(maxsize=1)
class _Win32:
    """Declare signatures explicitly to prevent HWND truncation on 64-bit systems."""

    def __init__(self):
        user = C.WinDLL("user32")
        kernel = C.WinDLL("kernel32")
        dwm = C.WinDLL("dwmapi")
        self.callback = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
        self.enum = _bind(user, "EnumWindows", W.BOOL, self.callback, W.LPARAM)
        self.foreground = _bind(user, "GetForegroundWindow", W.HWND)
        self.visible = _bind(user, "IsWindowVisible", W.BOOL, W.HWND)
        self.iconic = _bind(user, "IsIconic", W.BOOL, W.HWND)
        self.related = _bind(user, "GetWindow", W.HWND, W.HWND, W.UINT)
        self.window_pid = _bind(user, "GetWindowThreadProcessId", W.DWORD, W.HWND,
                                C.POINTER(W.DWORD))
        self.bounds = _bind(user, "GetWindowRect", W.BOOL, W.HWND, C.POINTER(W.RECT))
        self.monitor = _bind(user, "MonitorFromWindow", W.HMONITOR, W.HWND, W.DWORD)
        self.info = _bind(user, "GetMonitorInfoW", W.BOOL, W.HMONITOR,
                          C.POINTER(_MonitorInfo))
        self.metrics = _bind(user, "GetSystemMetrics", C.c_int, C.c_int)
        self.attribute = _bind(dwm, "DwmGetWindowAttribute", W.LONG, W.HWND,
                               W.DWORD, C.c_void_p, W.DWORD)
        self.open_process = _bind(kernel, "OpenProcess", W.HANDLE,
                                  W.DWORD, W.BOOL, W.DWORD)
        self.process_path = _bind(kernel, "QueryFullProcessImageNameW", W.BOOL,
                                  W.HANDLE, W.DWORD, W.LPWSTR, C.POINTER(W.DWORD))
        self.close = _bind(kernel, "CloseHandle", W.BOOL, W.HANDLE)

    def pid(self, hwnd):
        pid = W.DWORD()
        if hwnd:
            self.window_pid(hwnd, C.byref(pid))
        return pid.value

    def is_desktop(self, pid):
        handle = self.open_process(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return False
        try:
            size = W.DWORD(32768)
            buf = C.create_unicode_buffer(size.value)
            return bool(self.process_path(handle, 0, buf, C.byref(size))
                        and _desktop_image(buf.value))
        finally:
            self.close(handle)

    def workarea(self, hwnd) -> Rect:
        mode = _MONITOR_DEFAULTTONEAREST if hwnd else _MONITOR_DEFAULTTOPRIMARY
        monitor = self.monitor(hwnd, mode)
        info = _MonitorInfo()
        info.cbSize = C.sizeof(info)
        if monitor and self.info(monitor, C.byref(info)):
            return _rect(info.rcWork)
        return (0, 0, self.metrics(0), self.metrics(1))

    def frame(self, hwnd) -> Rect | None:
        # A window on another virtual desktop can still report IsWindowVisible.
        cloaked = W.DWORD()
        self.attribute(hwnd, _DWMWA_CLOAKED, C.byref(cloaked), C.sizeof(cloaked))
        if cloaked.value:
            return None
        box = W.RECT()
        result = self.attribute(hwnd, _DWMWA_EXTENDED_FRAME_BOUNDS,
                                C.byref(box), C.sizeof(box))
        if result != 0 and not self.bounds(hwnd, C.byref(box)):
            return None
        return _rect(box)


def enable_dpi_awareness() -> None:
    """Call before constructing Tk so all coordinates use physical pixels."""
    if sys.platform != "win32":
        return
    user = C.WinDLL("user32")
    try:
        set_mode = _bind(user, "SetProcessDpiAwarenessContext", W.BOOL, C.c_void_p)
        if set_mode(-4):  # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
            return
    except AttributeError:
        pass
    # Older Windows 10, or a host with an existing awareness manifest.
    _bind(user, "SetProcessDPIAware", W.BOOL)()


def _rect(box) -> Rect:
    return box.left, box.top, box.right, box.bottom


def _desktop_image(path: str) -> bool:
    image = PureWindowsPath(path.casefold())
    if image.name not in ("codex.exe", "chatgpt.exe"):
        return False
    # The older standalone ChatGPT package and OpenAI.Codex may coexist.
    packages = [part for part in image.parts if part.startswith("openai.")]
    if packages:
        return any(part.startswith("openai.codex_") for part in packages)
    return True


def locate() -> Location:
    """Return (pid, foreground, frame, monitor work area) in physical pixels.

    A click inside AgentRail counts as foreground to keep its controls usable.
    A minimized or hidden Codex window is treated as absent. The fallback
    work area is always for the primary display.
    """
    api = _Win32()
    front = api.foreground()
    front_pid = api.pid(front)
    checked = {}
    candidates = []

    @api.callback
    def visit(hwnd, _):
        if (not api.visible(hwnd) or api.iconic(hwnd)
                or api.related(hwnd, _GW_OWNER)):
            return True
        pid = api.pid(hwnd)
        if not pid or pid == os.getpid():
            return True
        if pid not in checked:
            checked[pid] = api.is_desktop(pid)
        if checked[pid]:
            rect = api.frame(hwnd)
            if rect and rect[2] - rect[0] >= 400 and rect[3] - rect[1] >= 300:
                candidates.append((hwnd, pid, rect))
        return True

    api.enum(visit, 0)
    if not candidates:
        return (0, False, None, api.workarea(None))
    # EnumWindows returns top-level windows in stacking order. Prefer the
    # actual foreground window and keep the uppermost match while interacting.
    hwnd, pid, rect = max(candidates, key=lambda c: (c[0] == front, c[1] == front_pid))
    return pid, front_pid in (pid, os.getpid()), rect, api.workarea(hwnd)
