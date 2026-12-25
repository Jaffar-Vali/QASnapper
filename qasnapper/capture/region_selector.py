"""Fullscreen overlay widget for interactive rectangular screen cropping."""

import tkinter as tk
from typing import Callable, Optional

from PIL import Image, ImageTk

from qasnapper.capture.screen import (
    capture_full_screen,
    fit_image_to_screen,
    scale_crop_box,
)
from qasnapper.config import COLORS, MIN_CROP_SIZE_PX


class RegionSelector:
    """Fullscreen overlay that freezes the screen and lets the user drag to crop."""

    def __init__(
        self,
        parent: tk.Misc,
        callback: Callable[[Optional[Image.Image]], None],
        screenshot: Optional[Image.Image] = None,
    ) -> None:
        self.parent = parent
        self.callback = callback
        self.start_x: Optional[int] = None
        self.start_y: Optional[int] = None
        self.rect: Optional[int] = None

        # Freeze the screen before creating the overlay window
        self.full_screenshot = (
            screenshot if screenshot is not None else capture_full_screen()
        )
        self.img_w, self.img_h = self.full_screenshot.size

        self.overlay = tk.Toplevel(parent)
        self.overlay.attributes("-fullscreen", True)
        self.overlay.attributes("-topmost", True)
        self.overlay.config(cursor="cross")
        self.overlay.update_idletasks()

        self.screen_w = self.overlay.winfo_screenwidth()
        self.screen_h = self.overlay.winfo_screenheight()

        display_img = fit_image_to_screen(
            self.full_screenshot, self.screen_w, self.screen_h
        )
        self.tk_image = ImageTk.PhotoImage(display_img)

        self.canvas = tk.Canvas(self.overlay, highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.tk_image)

        # Subtle dark tint over the frozen screenshot
        self.canvas.create_rectangle(
            0,
            0,
            self.screen_w,
            self.screen_h,
            fill="black",
            stipple="gray25",
            outline="",
        )

        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.overlay.bind("<Escape>", self.on_cancel)

    def on_press(self, event: tk.Event) -> None:
        """Record drag origin and start drawing the selection rectangle."""
        self.start_x = event.x
        self.start_y = event.y
        self.rect = self.canvas.create_rectangle(
            self.start_x,
            self.start_y,
            self.start_x,
            self.start_y,
            outline=COLORS["crop_outline"],
            width=2,
        )

    def on_drag(self, event: tk.Event) -> None:
        """Update selection rectangle as the user drags."""
        if self.rect is not None and self.start_x is not None and self.start_y is not None:
            self.canvas.coords(self.rect, self.start_x, self.start_y, event.x, event.y)

    def on_release(self, event: tk.Event) -> None:
        """Finalize selection, crop from the full-res screenshot, and notify callback."""
        if self.start_x is None or self.start_y is None:
            self.overlay.destroy()
            self.callback(None)
            return

        raw_w = abs(event.x - self.start_x)
        raw_h = abs(event.y - self.start_y)
        start_x, start_y = self.start_x, self.start_y
        self.overlay.destroy()

        if raw_w < MIN_CROP_SIZE_PX or raw_h < MIN_CROP_SIZE_PX:
            self.callback(None)
            return

        box = scale_crop_box(
            start_x,
            start_y,
            event.x,
            event.y,
            (self.img_w, self.img_h),
            (self.screen_w, self.screen_h),
        )
        self.callback(self.full_screenshot.crop(box))

    def on_cancel(self, _event: tk.Event) -> None:
        """Cancel selection without modifying the document."""
        self.overlay.destroy()
        self.callback(None)
