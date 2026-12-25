"""Operating-system integration helpers (DPI awareness & capture permissions)."""

import ctypes
import ctypes.util
import os
import sys
from typing import Any, Optional


def enable_dpi_awareness() -> None:
    """Keep Tkinter coordinates aligned 1:1 with physical pixels on Windows."""
    if sys.platform != "win32":
        return

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # Per-monitor DPI aware
    except (AttributeError, OSError):
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)  # System DPI aware
        except (AttributeError, OSError):
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except (AttributeError, OSError):
                pass


def is_wayland_session() -> bool:
    """Return True when running on a Linux Wayland display server."""
    if not sys.platform.startswith("linux"):
        return False
    session_type = os.environ.get("XDG_SESSION_TYPE", "").lower()
    return session_type == "wayland" or bool(os.environ.get("WAYLAND_DISPLAY"))


def _load_core_graphics() -> Optional[Any]:
    """Load Apple's CoreGraphics library on macOS, or return None if unavailable."""
    if sys.platform != "darwin":
        return None

    lib_path = (
        ctypes.util.find_library("CoreGraphics")
        or "/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics"
    )
    try:
        return ctypes.CDLL(lib_path)
    except OSError:
        return None


def _call_macos_cg_bool(func_name: str) -> bool:
    """Call a zero-arg CoreGraphics bool function, defaulting to True if unavailable."""
    core_graphics = _load_core_graphics()
    if core_graphics is None:
        return True

    func = getattr(core_graphics, func_name, None)
    if func is None:
        return True

    func.argtypes = []
    func.restype = ctypes.c_bool
    return bool(func())


def check_screen_capture_permission() -> bool:
    """Check whether screen recording permission is granted (macOS-enforced)."""
    if sys.platform != "darwin":
        return True
    return _call_macos_cg_bool("CGPreflightScreenCaptureAccess")


def request_screen_capture_permission() -> bool:
    """Trigger the native macOS Screen Recording permission prompt if needed."""
    if sys.platform != "darwin":
        return True
    return _call_macos_cg_bool("CGRequestScreenCaptureAccess")


def get_screen_capture_help_message() -> str:
    """Return OS-specific guidance when screen capture is blocked or unavailable."""
    if sys.platform == "darwin":
        return (
            "Screen Recording permission is required to capture screenshots.\n\n"
            "Open System Settings -> Privacy & Security -> Screen Recording,\n"
            "enable permission for this app (or Terminal/VS Code if running from source),\n"
            "then quit and reopen the app."
        )
    if sys.platform.startswith("linux"):
        session_note = (
            "You appear to be running on Wayland, which blocks silent screen grabs.\n\n"
            if is_wayland_session()
            else ""
        )
        return (
            f"{session_note}"
            "Install one of these screenshot tools so QASnapper can capture automatically:\n"
            "  - GNOME: gnome-screenshot\n"
            "  - KDE: spectacle\n"
            "  - Wayland (wlroots): grim\n"
            "  - X11: scrot\n\n"
            "On X11, Pillow's ImageGrab also works directly when display access is available."
        )
    return "Could not capture the screen. Check display permissions and try again."
