"""Attached, scrollable Quick Look preview panel with live resize controls."""

import tkinter as tk
from typing import Callable, Optional

from PIL import Image, ImageTk

from qasnapper.config import (
    COLORS,
    PREVIEW_DEFAULT_MIN_WIDTH,
    PREVIEW_INITIAL_HEIGHT_RATIO,
    PREVIEW_INITIAL_MAX_HEIGHT,
    PREVIEW_INITIAL_MIN_HEIGHT,
    PREVIEW_MAX_HEIGHT_RATIO,
    PREVIEW_MAX_WIDTH_RATIO,
    PREVIEW_MIN_HEIGHT,
    PREVIEW_RESIZE_STEP_PX,
    PREVIEW_SCROLL_UNITS,
)
from qasnapper.models import (
    ImagePreviewItem,
    NoticePreviewItem,
    PreviewSnapshot,
    SpacerPreviewItem,
    TextPreviewItem,
)


class QuickLookPanel(tk.Frame):
    """Collapsible mini document preview docked directly below the main toolbar."""

    def __init__(
        self,
        root: tk.Tk,
        anchor_widget: tk.Misc,
        snapshot_provider: Callable[[], PreviewSnapshot],
    ) -> None:
        super().__init__(
            root,
            padx=8,
            pady=6,
            bg=COLORS["preview_bg"],
            highlightthickness=1,
            highlightbackground=COLORS["preview_border"],
        )
        self.root = root
        self.anchor_widget = anchor_widget
        self.snapshot_provider = snapshot_provider

        self.is_open = False
        self.width: Optional[int] = None
        self.height: Optional[int] = None
        self.min_width = PREVIEW_DEFAULT_MIN_WIDTH

        self._snapshot = PreviewSnapshot(items=(), image_count=0)
        self._photos: list[ImageTk.PhotoImage] = []

        self.info_var = tk.StringVar(value="Quick Look (empty)")
        self.size_var = tk.StringVar(value="")

        self._build_header()
        self._build_scrollable_body()

    def _build_header(self) -> None:
        header = tk.Frame(self, bg=COLORS["preview_bg"])
        header.pack(fill=tk.X, pady=(0, 4))

        tk.Label(
            header,
            textvariable=self.info_var,
            bg=COLORS["preview_bg"],
            fg=COLORS["preview_header_text"],
            font=("Segoe UI", 9, "bold"),
        ).pack(side=tk.LEFT)

        tk.Button(
            header,
            text="+",
            width=3,
            command=lambda: self.resize(PREVIEW_RESIZE_STEP_PX),
        ).pack(side=tk.RIGHT, padx=(2, 0))

        tk.Label(
            header,
            textvariable=self.size_var,
            bg=COLORS["preview_bg"],
            fg=COLORS["preview_subtext"],
            font=("Segoe UI", 8),
        ).pack(side=tk.RIGHT, padx=4)

        tk.Button(
            header,
            text="−",
            width=3,
            command=lambda: self.resize(-PREVIEW_RESIZE_STEP_PX),
        ).pack(side=tk.RIGHT, padx=(4, 0))

        tk.Label(
            header,
            text="Size:",
            bg=COLORS["preview_bg"],
            fg=COLORS["preview_subtext"],
            font=("Segoe UI", 8),
        ).pack(side=tk.RIGHT)

    def _build_scrollable_body(self) -> None:
        body = tk.Frame(self, bg=COLORS["page_bg"])
        body.pack(fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(
            body,
            bg=COLORS["page_bg"],
            highlightthickness=1,
            highlightbackground=COLORS["preview_canvas_border"],
        )
        self.scrollbar = tk.Scrollbar(
            body,
            orient=tk.VERTICAL,
            command=self.canvas.yview,
        )
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.inner = tk.Frame(self.canvas, bg=COLORS["page_bg"], padx=10, pady=8)
        self._window_id = self.canvas.create_window(
            (0, 0), window=self.inner, anchor=tk.NW
        )
        self.inner.bind(
            "<Configure>",
            lambda _event: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.bind("<Enter>", self._bind_scroll)
        self.bind("<Leave>", self._unbind_scroll)

    def _bind_scroll(self, _event: Optional[tk.Event] = None) -> None:
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

    def _unbind_scroll(self, _event: Optional[tk.Event] = None) -> None:
        self.canvas.unbind_all("<MouseWheel>")

    def _on_mousewheel(self, event: tk.Event) -> None:
        if not self.is_open or not event.delta:
            return
        step = -1 if event.delta > 0 else 1
        self.canvas.yview_scroll(step * PREVIEW_SCROLL_UNITS, "units")

    def _ensure_size(self) -> None:
        if self.width is not None and self.height is not None:
            return
        self.root.update_idletasks()
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        toolbar_w = self.anchor_widget.winfo_reqwidth()
        self.min_width = max(PREVIEW_DEFAULT_MIN_WIDTH, toolbar_w - 36)
        self.width = min(self.min_width, int(screen_w * PREVIEW_MAX_WIDTH_RATIO))
        self.height = min(
            PREVIEW_INITIAL_MAX_HEIGHT,
            max(PREVIEW_INITIAL_MIN_HEIGHT, int(screen_h * PREVIEW_INITIAL_HEIGHT_RATIO)),
        )

    def toggle(self) -> bool:
        """Show or hide the Quick Look panel and return the new open state."""
        if self.is_open:
            self.is_open = False
            self._unbind_scroll()
            self.pack_forget()
            self.root.geometry("")
            return False

        self._ensure_size()
        self.is_open = True
        self.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))
        self.refresh(scroll_to_bottom=True)
        return True

    def resize(self, delta: int) -> None:
        """Increase or decrease both preview dimensions within screen limits."""
        if not self.is_open:
            return
        self._ensure_size()
        max_w = max(
            self.min_width,
            int(self.root.winfo_screenwidth() * PREVIEW_MAX_WIDTH_RATIO),
        )
        max_h = max(
            240,
            int(self.root.winfo_screenheight() * PREVIEW_MAX_HEIGHT_RATIO),
        )

        assert self.width is not None and self.height is not None
        new_w = max(self.min_width, min(max_w, self.width + delta))
        new_h = max(PREVIEW_MIN_HEIGHT, min(max_h, self.height + delta))
        if new_w == self.width and new_h == self.height:
            return

        self.width = new_w
        self.height = new_h
        self._render(scroll_to_bottom=False)

    def refresh(self, scroll_to_bottom: bool = False) -> None:
        """Reload preview snapshot from the document service and re-render."""
        if not self.is_open:
            return
        self._snapshot = self.snapshot_provider()
        self._render(scroll_to_bottom=scroll_to_bottom)

    def _update_header_text(self) -> None:
        count = self._snapshot.image_count
        if count == 0 and not self._snapshot.items:
            self.info_var.set("Quick Look (empty)")
        elif count == 1:
            self.info_var.set("Quick Look (1 image)")
        else:
            self.info_var.set(f"Quick Look ({count} images)")

    def _render(self, scroll_to_bottom: bool = False) -> None:
        self._ensure_size()
        assert self.width is not None and self.height is not None

        self.canvas.config(width=self.width, height=self.height)
        self.size_var.set(f"{self.width}×{self.height}")
        self._update_header_text()

        for child in self.inner.winfo_children():
            child.destroy()
        self._photos.clear()

        content_w = max(200, self.width - 28)
        self.canvas.itemconfigure(self._window_id, width=self.width)

        if not self._snapshot.items:
            tk.Label(
                self.inner,
                text="Document is empty yet.\nTake a snap to preview it here.",
                bg=COLORS["page_bg"],
                fg=COLORS["preview_empty_text"],
                justify=tk.CENTER,
                pady=28,
                wraplength=content_w,
            ).pack(fill=tk.X)
        else:
            for item in self._snapshot.items:
                if isinstance(item, TextPreviewItem):
                    weight = "bold" if item.is_bold else "normal"
                    tk.Label(
                        self.inner,
                        text=item.text,
                        font=(item.font_name, item.font_size, weight),
                        fg=item.color_hex,
                        bg=COLORS["page_bg"],
                        anchor="w",
                        justify=tk.LEFT,
                        wraplength=content_w,
                    ).pack(fill=tk.X, pady=(4, 2))
                elif isinstance(item, ImagePreviewItem):
                    orig_w, orig_h = item.image.size
                    if orig_w > content_w:
                        scale = content_w / orig_w
                        new_size = (content_w, max(1, round(orig_h * scale)))
                        display_img = item.image.resize(
                            new_size, Image.Resampling.LANCZOS
                        )
                    else:
                        display_img = item.image
                    photo = ImageTk.PhotoImage(display_img)
                    self._photos.append(photo)
                    tk.Label(
                        self.inner,
                        image=photo,
                        bg=COLORS["page_bg"],
                        bd=1,
                        relief=tk.SOLID,
                    ).pack(anchor="w", pady=(2, 4))
                elif isinstance(item, NoticePreviewItem):
                    tk.Label(
                        self.inner,
                        text=item.message,
                        bg=COLORS["page_bg"],
                        fg=COLORS["text_unsaved"],
                        anchor="w",
                    ).pack(fill=tk.X, pady=2)
                elif isinstance(item, SpacerPreviewItem):
                    tk.Frame(self.inner, bg=COLORS["page_bg"], height=6).pack(fill=tk.X)

        self.root.geometry("")
        self.root.update_idletasks()
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        if scroll_to_bottom:
            self.canvas.yview_moveto(1.0)
