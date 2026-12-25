"""Pure screenshot capture, Linux CLI fallbacks, and DPI-safe crop helpers."""

import os
import shutil
import subprocess
import sys
import tempfile
from typing import Callable, Optional

from PIL import Image, ImageGrab

from qasnapper.platform_utils import get_screen_capture_help_message

_LINUX_TOOL_BUILDERS: tuple[tuple[str, Callable[[str], list[str]]], ...] = (
    ("gnome-screenshot", lambda out: ["gnome-screenshot", "-f", out]),
    ("spectacle", lambda out: ["spectacle", "-b", "-n", "-o", out]),
    ("grim", lambda out: ["grim", out]),
    ("scrot", lambda out: ["scrot", out]),
)


class ScreenCaptureError(RuntimeError):
    """Raised when no screen capture backend succeeds on the current platform."""


def _capture_with_linux_fallback() -> Optional[Image.Image]:
    """Try common Linux screenshot CLI utilities and return a standalone PIL image."""
    for tool_name, build_cmd in _LINUX_TOOL_BUILDERS:
        if shutil.which(tool_name) is None:
            continue

        with tempfile.TemporaryDirectory() as tmp_dir:
            out_path = os.path.join(tmp_dir, "capture.png")
            try:
                result = subprocess.run(
                    build_cmd(out_path),
                    check=False,
                    capture_output=True,
                    timeout=30,
                )
            except (OSError, subprocess.SubprocessError):
                continue

            if result.returncode == 0 and os.path.exists(out_path):
                with Image.open(out_path) as img:
                    img.load()
                    return img.copy()

    return None


def capture_full_screen() -> Image.Image:
    """Capture the primary screen at native resolution, with Linux CLI fallback."""
    try:
        return ImageGrab.grab()
    except Exception as exc:
        if sys.platform.startswith("linux"):
            fallback_img = _capture_with_linux_fallback()
            if fallback_img is not None:
                return fallback_img

        help_msg = get_screen_capture_help_message()
        raise ScreenCaptureError(f"{exc}\n\n{help_msg}") from exc


def fit_image_to_screen(
    image: Image.Image,
    screen_width: int,
    screen_height: int,
) -> Image.Image:
    """Return a resized display copy only when overlay and image dimensions differ."""
    if image.size == (screen_width, screen_height):
        return image
    return image.resize((screen_width, screen_height), Image.Resampling.LANCZOS)


def scale_crop_box(
    start_x: int,
    start_y: int,
    end_x: int,
    end_y: int,
    image_size: tuple[int, int],
    screen_size: tuple[int, int],
) -> tuple[int, int, int, int]:
    """Map overlay drag coordinates back to clamped native-resolution image pixels."""
    img_w, img_h = image_size
    screen_w, screen_h = screen_size
    scale_x = img_w / screen_w
    scale_y = img_h / screen_h

    raw_x1, raw_x2 = sorted((start_x, end_x))
    raw_y1, raw_y2 = sorted((start_y, end_y))

    x1 = max(0, min(img_w, round(raw_x1 * scale_x)))
    y1 = max(0, min(img_h, round(raw_y1 * scale_y)))
    x2 = max(0, min(img_w, round(raw_x2 * scale_x)))
    y2 = max(0, min(img_h, round(raw_y2 * scale_y)))
    return x1, y1, x2, y2
