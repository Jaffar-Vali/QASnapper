"""Main toolbar widget: file bar, heading/action row, and font styling controls."""

import os
import tkinter as tk
from tkinter import colorchooser, font as tkfont, ttk
from typing import Callable, Optional

from qasnapper.config import (
    COLORS,
    DEFAULT_FONT_COLOR,
    DEFAULT_FONT_NAME,
    DEFAULT_FONT_SIZE,
    DEFAULT_OPACITY_PERCENT,
    FONT_FAMILIES,
    MAX_FILENAME_DISPLAY_LEN,
    MAX_FONT_SIZE,
    MAX_OPACITY_PERCENT,
    MIN_FONT_SIZE,
    MIN_OPACITY_PERCENT,
    PRESET_COLORS,
)
from qasnapper.models import HeadingStyle


def format_file_label(
    file_path: Optional[str],
    has_unsaved: bool,
    max_len: int = MAX_FILENAME_DISPLAY_LEN,
) -> tuple[str, str]:
    """Return display label text and foreground color for the active file indicator."""
    suffix = " *" if has_unsaved else ""
    if not file_path:
        return f"File: Not saved yet{suffix}", COLORS["text_muted"]

    name = os.path.basename(file_path)
    if len(name) > max_len:
        stem, ext = os.path.splitext(name)
        keep = max(4, max_len - len(ext) - 3)
        name = f"{stem[:keep]}...{ext}"
    color = COLORS["text_unsaved"] if has_unsaved else COLORS["text_saved"]
    return f"File: {name}{suffix}", color


def fit_file_label_to_width(
    file_path: Optional[str],
    has_unsaved: bool,
    max_px: int,
    label_font: tkfont.Font,
) -> str:
    """Truncate filename only as much as needed to fill `max_px` cleanly."""
    suffix = " *" if has_unsaved else ""
    if not file_path:
        return f"File: Not saved yet{suffix}"

    name = os.path.basename(file_path)
    full_text = f"File: {name}{suffix}"
    if label_font.measure(full_text) <= max_px:
        return full_text

    stem, ext = os.path.splitext(name)
    for keep in range(len(stem), 0, -1):
        candidate = f"File: {stem[:keep]}...{ext}{suffix}"
        if label_font.measure(candidate) <= max_px:
            return candidate
    return f"File: ...{ext}{suffix}"


class _HoverTooltip:
    """Lightweight tooltip showing the full file path on label hover."""

    def __init__(self, widget: tk.Widget) -> None:
        self.widget = widget
        self.text = ""
        self._tip: Optional[tk.Toplevel] = None
        widget.bind("<Enter>", self._show, add="+")
        widget.bind("<Leave>", self._hide, add="+")

    def set_text(self, text: str) -> None:
        self.text = text
        if not text:
            self._hide()

    def _show(self, _event: Optional[tk.Event] = None) -> None:
        if not self.text or self._tip is not None:
            return
        x = self.widget.winfo_rootx() + 8
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        tip = tk.Toplevel(self.widget)
        tip.wm_overrideredirect(True)
        tip.attributes("-topmost", True)
        tip.wm_geometry(f"+{x}+{y}")
        tk.Label(
            tip,
            text=self.text,
            bg="#FFFDE7",
            fg="#263238",
            relief=tk.SOLID,
            borderwidth=1,
            padx=6,
            pady=3,
            font=("Segoe UI", 8),
        ).pack()
        self._tip = tip

    def _hide(self, _event: Optional[tk.Event] = None) -> None:
        if self._tip is not None:
            try:
                self._tip.destroy()
            except tk.TclError:
                pass
            self._tip = None


class SnapperToolbar(tk.Frame):
    """Compact three-row toolbar hosting file, capture, and typography controls."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        on_new: Optional[Callable[[], None]] = None,
        on_open: Callable[[], None],
        on_help: Optional[Callable[[], None]] = None,
        on_toggle_preview: Callable[[], None],
        on_full_snap: Callable[[], None],
        on_crop_snap: Callable[[], None],
        on_replace_last: Callable[[], None],
        on_save: Callable[[], None],
        on_add_text: Optional[Callable[[], None]] = None,
        on_mode_change: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent, padx=8, pady=8)

        self.font_name_var = tk.StringVar(value=DEFAULT_FONT_NAME)
        self.font_size_var = tk.StringVar(value=str(DEFAULT_FONT_SIZE))
        self.font_color = DEFAULT_FONT_COLOR
        self.clear_heading_var = tk.BooleanVar(value=True)
        self.file_label_var = tk.StringVar(value="File: Not saved yet")
        self._current_file_path: Optional[str] = None
        self._current_has_unsaved = False
        self.pinned_use_case_style: Optional[HeadingStyle] = None
        self.pinned_style_var = tk.StringVar(value="")
        self.note_text_var = tk.StringVar(value="")
        self._use_case_dirty = False
        self.note_text_var.trace_add("write", self._on_note_text_changed)
        self.compact_level = 0
        self._on_mode_change = on_mode_change

        self._build_file_row(
            on_new=on_new or (lambda: None),
            on_open=on_open,
            on_help=on_help or (lambda: None),
            on_toggle_preview=on_toggle_preview,
        )
        self._build_text_row(on_add_text=on_add_text or (lambda: None))
        self._build_action_row(
            on_full_snap=on_full_snap,
            on_crop_snap=on_crop_snap,
            on_replace_last=on_replace_last,
            on_save=on_save,
        )
        self._build_style_row()

    def _build_file_row(
        self,
        *,
        on_new: Callable[[], None],
        on_open: Callable[[], None],
        on_help: Callable[[], None],
        on_toggle_preview: Callable[[], None],
    ) -> None:
        self.file_frame = tk.Frame(self)
        file_frame = self.file_frame
        file_frame.pack(fill=tk.X, pady=(0, 6))

        # Pack right-side controls first so they stay fixed regardless of filename length
        self.preview_btn = tk.Button(
            file_frame,
            text="Quick Look",
            command=on_toggle_preview,
            bg=COLORS["btn_preview"],
            fg="white",
        )
        self.preview_btn.pack(side=tk.RIGHT)

        self.clear_heading_check = tk.Checkbutton(
            file_frame,
            text="Clear heading",
            variable=self.clear_heading_var,
        )
        self.clear_heading_check.pack(side=tk.RIGHT, padx=(8, 8))

        self.help_btn = tk.Button(
            file_frame,
            text="?",
            width=3,
            command=on_help,
            bg=COLORS["btn_help"],
            fg="white",
            cursor="hand2",
        )
        self.help_btn.pack(side=tk.RIGHT, padx=(4, 0))

        self.open_btn = tk.Button(
            file_frame,
            text="Open",
            command=on_open,
            bg=COLORS["btn_open"],
            fg="white",
        )
        self.open_btn.pack(side=tk.RIGHT)

        self.new_btn = tk.Button(
            file_frame,
            text="New",
            command=on_new,
            bg=COLORS["btn_new"],
            fg="white",
        )
        self.new_btn.pack(side=tk.RIGHT, padx=(0, 4))

        self.file_label = tk.Label(
            file_frame,
            textvariable=self.file_label_var,
            anchor="w",
            width=1,
            fg=COLORS["text_muted"],
        )
        self.file_label.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))
        self._file_tooltip = _HoverTooltip(self.file_label)
        self.file_label.bind("<Configure>", self._refresh_file_label_fit)

    def _build_action_row(
        self,
        *,
        on_full_snap: Callable[[], None],
        on_crop_snap: Callable[[], None],
        on_replace_last: Callable[[], None],
        on_save: Callable[[], None],
    ) -> None:
        self.action_frame = tk.Frame(self)
        action_frame = self.action_frame
        action_frame.pack(fill=tk.X, pady=(6, 0))

        self.heading_label = tk.Label(action_frame, text="Step Heading:")
        self.heading_label.pack(side=tk.LEFT)

        self.heading_entry = tk.Entry(action_frame, width=32)
        self.heading_entry.pack(side=tk.LEFT, padx=5)
        self.heading_entry.bind("<Return>", lambda _event: on_full_snap())

        self.full_btn = tk.Button(
            action_frame,
            text="Full Screen",
            command=on_full_snap,
            bg=COLORS["btn_full"],
            fg="white",
        )
        self.full_btn.pack(side=tk.LEFT, padx=2)

        self.crop_btn = tk.Button(
            action_frame,
            text="Crop Snap",
            command=on_crop_snap,
            bg=COLORS["btn_crop"],
            fg="white",
        )
        self.crop_btn.pack(side=tk.LEFT, padx=2)

        self.replace_btn = tk.Button(
            action_frame,
            text="Replace Last",
            command=on_replace_last,
            bg=COLORS["btn_replace"],
            fg="white",
        )
        self.replace_btn.pack(side=tk.LEFT, padx=2)

        self.save_btn = tk.Button(
            action_frame,
            text="Save .docx",
            command=on_save,
            bg=COLORS["btn_save"],
            fg="white",
        )
        self.save_btn.pack(side=tk.LEFT, padx=2)

        self.mode_frame = tk.Frame(action_frame)
        self.mode_frame.pack(side=tk.RIGHT, padx=(6, 0))

        self.expand_btn = tk.Button(
            self.mode_frame,
            text="+",
            width=2,
            command=self.step_expand,
            state=tk.DISABLED,
        )
        self.expand_btn.pack(side=tk.RIGHT, padx=(2, 0))

        self.compact_btn = tk.Button(
            self.mode_frame,
            text="−",
            width=2,
            command=self.step_compact,
        )
        self.compact_btn.pack(side=tk.RIGHT)

    def _build_text_row(self, *, on_add_text: Callable[[], None]) -> None:
        self.text_frame = tk.Frame(self)
        text_frame = self.text_frame
        text_frame.pack(fill=tk.X)

        tk.Label(text_frame, text="Use Case:").pack(side=tk.LEFT)

        self.text_entry = tk.Entry(text_frame, textvariable=self.note_text_var)
        self.text_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        self.text_entry.bind("<Return>", lambda _event: on_add_text())

        self.add_text_btn = tk.Button(
            text_frame,
            text="Add",
            command=on_add_text,
            bg=COLORS["btn_add"],
            fg="white",
            width=8,
        )
        self.add_text_btn.pack(side=tk.LEFT, padx=2)

        self.pinned_style_frame = tk.Frame(text_frame)
        self.pinned_color_swatch = tk.Label(
            self.pinned_style_frame,
            width=2,
            bg=self.font_color,
            relief=tk.SOLID,
            borderwidth=1,
        )
        self.pinned_color_swatch.pack(side=tk.LEFT, padx=(4, 4))
        self.pinned_style_label = tk.Label(
            self.pinned_style_frame,
            textvariable=self.pinned_style_var,
            fg=COLORS["text_muted"],
            font=("Segoe UI", 8),
        )
        self.pinned_style_label.pack(side=tk.LEFT, padx=(0, 4))

        self.pin_style_btn = tk.Button(
            text_frame,
            text="Pin Style",
            command=self.toggle_pin_use_case_style,
            bg=COLORS["btn_pin"],
            fg="white",
            width=8,
        )
        self.pin_style_btn.pack(side=tk.LEFT, padx=(2, 0))

    def _build_style_row(self) -> None:
        self.style_frame = tk.Frame(self)
        self.style_frame.pack(fill=tk.X, pady=(6, 0))
        style_frame = self.style_frame

        tk.Label(style_frame, text="Font:").pack(side=tk.LEFT)
        self.font_combo = ttk.Combobox(
            style_frame,
            textvariable=self.font_name_var,
            values=FONT_FAMILIES,
            width=14,
            state="readonly",
        )
        self.font_combo.pack(side=tk.LEFT, padx=(4, 8))

        tk.Label(style_frame, text="Size:").pack(side=tk.LEFT)
        self.size_spinbox = tk.Spinbox(
            style_frame,
            from_=MIN_FONT_SIZE,
            to=MAX_FONT_SIZE,
            textvariable=self.font_size_var,
            width=4,
        )
        self.size_spinbox.pack(side=tk.LEFT, padx=(4, 8))

        tk.Label(style_frame, text="Color:").pack(side=tk.LEFT)
        self.color_swatch = tk.Label(
            style_frame,
            width=3,
            bg=self.font_color,
            relief=tk.SOLID,
            borderwidth=1,
            cursor="hand2",
        )
        self.color_swatch.pack(side=tk.LEFT, padx=(4, 6))
        self.color_swatch.bind("<Button-1>", lambda _event: self.choose_color())

        for hex_color in PRESET_COLORS:
            preset_btn = tk.Button(
                style_frame,
                width=2,
                bg=hex_color,
                activebackground=hex_color,
                relief=tk.RAISED,
                bd=1,
                cursor="hand2",
                command=lambda c=hex_color: self.set_font_color(c),
            )
            preset_btn.pack(side=tk.LEFT, padx=1)

        self.color_btn = tk.Button(
            style_frame,
            text="More...",
            command=self.choose_color,
        )
        self.color_btn.pack(side=tk.LEFT, padx=(6, 0))

        self.opacity_frame = tk.Frame(style_frame)
        self.opacity_frame.pack(side=tk.RIGHT, padx=(10, 0))

        tk.Label(self.opacity_frame, text="Opacity:").pack(side=tk.LEFT)
        self.opacity_value_var = tk.StringVar(value=f"{DEFAULT_OPACITY_PERCENT}%")
        self.opacity_scale = tk.Scale(
            self.opacity_frame,
            from_=MIN_OPACITY_PERCENT,
            to=MAX_OPACITY_PERCENT,
            orient=tk.HORIZONTAL,
            showvalue=False,
            length=75,
            command=self._on_opacity_changed,
        )
        self.opacity_scale.set(DEFAULT_OPACITY_PERCENT)
        self.opacity_scale.pack(side=tk.LEFT, padx=(4, 2))

        tk.Label(
            self.opacity_frame,
            textvariable=self.opacity_value_var,
            width=4,
            anchor="e",
        ).pack(side=tk.LEFT)

    def _on_opacity_changed(self, value: str) -> None:
        self.set_opacity_percent(int(float(value)))

    def set_opacity_percent(self, percent: int) -> None:
        """Adjust floating window opacity between MIN_OPACITY_PERCENT and 100%."""
        clamped = max(MIN_OPACITY_PERCENT, min(MAX_OPACITY_PERCENT, int(percent)))
        self.opacity_value_var.set(f"{clamped}%")
        if int(self.opacity_scale.get()) != clamped:
            self.opacity_scale.set(clamped)
        try:
            self.winfo_toplevel().attributes("-alpha", clamped / 100.0)
        except tk.TclError:
            pass

    def should_clear_heading(self) -> bool:
        """Return True when the heading field should clear after each capture."""
        return bool(self.clear_heading_var.get())

    def get_heading_text(self) -> str:
        """Return trimmed step heading input."""
        return self.heading_entry.get().strip()

    def clear_heading(self) -> None:
        """Clear the step heading text field after appending a capture."""
        self.heading_entry.delete(0, tk.END)

    def _on_note_text_changed(self, *_args: object) -> None:
        self._use_case_dirty = bool(self.note_text_var.get().strip())

    def has_unadded_use_case(self) -> bool:
        """Return True if Use Case text was entered/edited and not yet added or dismissed."""
        return self._use_case_dirty and bool(self.get_note_text())

    def mark_use_case_handled(self) -> None:
        """Mark the current Use Case text as added or intentionally skipped."""
        self._use_case_dirty = False

    def get_note_text(self) -> str:
        """Return trimmed standalone note/text input."""
        return self.text_entry.get().strip()

    def clear_note_text(self) -> None:
        """Clear the standalone note/text field after adding it to the document."""
        self.text_entry.delete(0, tk.END)
        self._use_case_dirty = False

    def toggle_pin_use_case_style(self) -> None:
        """Pin the current Font/Size/Color for Use Case, or reset back to live style."""
        if self.pinned_use_case_style is None:
            style = self.get_heading_style()
            self.pinned_use_case_style = style
            self.pinned_color_swatch.config(bg=style.color_hex)
            self.pinned_style_var.set(f"{style.font_name} {style.font_size}pt")
            self.pinned_style_frame.pack(side=tk.LEFT, before=self.pin_style_btn)
            self.pin_style_btn.config(text="Reset", bg=COLORS["btn_reset"])
        else:
            self.pinned_use_case_style = None
            self.pinned_style_var.set("")
            self.pinned_style_frame.pack_forget()
            self.pin_style_btn.config(text="Pin Style", bg=COLORS["btn_pin"])

    def get_use_case_style(self) -> HeadingStyle:
        """Return the pinned Use Case style if set, otherwise the live font style."""
        if self.pinned_use_case_style is not None:
            return self.pinned_use_case_style
        return self.get_heading_style()

    def get_heading_style(self) -> HeadingStyle:
        """Read and validate the currently selected font, size, and color."""
        font_name = self.font_name_var.get().strip() or DEFAULT_FONT_NAME
        try:
            font_size = max(
                MIN_FONT_SIZE,
                min(MAX_FONT_SIZE, int(self.font_size_var.get().strip())),
            )
        except ValueError:
            font_size = DEFAULT_FONT_SIZE
            self.font_size_var.set(str(font_size))
        return HeadingStyle(
            font_name=font_name,
            font_size=font_size,
            color_hex=self.font_color,
        )

    def set_font_color(self, hex_color: str) -> None:
        """Update the selected heading color and live swatch."""
        self.font_color = hex_color
        self.color_swatch.config(bg=hex_color)

    def choose_color(self) -> None:
        """Open the native color picker anchored above the topmost window."""
        _, hex_color = colorchooser.askcolor(
            color=self.font_color,
            title="Choose Heading Color",
            parent=self.winfo_toplevel(),
        )
        if hex_color:
            self.set_font_color(hex_color)

    def _refresh_file_label_fit(self, _event: Optional[tk.Event] = None) -> None:
        avail_px = self.file_label.winfo_width()
        if avail_px > 20 and self._current_file_path:
            label_font = tkfont.nametofont(self.file_label.cget("font"))
            text = fit_file_label_to_width(
                self._current_file_path,
                self._current_has_unsaved,
                avail_px - 4,
                label_font,
            )
            self.file_label_var.set(text)

    def update_file_status(self, file_path: Optional[str], has_unsaved: bool) -> None:
        """Refresh the active file label text, status color, and hover tooltip."""
        self._current_file_path = file_path
        self._current_has_unsaved = has_unsaved
        text, color = format_file_label(file_path, has_unsaved)
        self.file_label.config(fg=color)
        self._file_tooltip.set_text(file_path or "")

        avail_px = self.file_label.winfo_width()
        if avail_px > 20 and file_path:
            label_font = tkfont.nametofont(self.file_label.cget("font"))
            text = fit_file_label_to_width(file_path, has_unsaved, avail_px - 4, label_font)
        self.file_label_var.set(text)

    def set_preview_active(self, is_open: bool) -> None:
        """Sync the Quick Look toggle button label and visual state."""
        if is_open:
            self.preview_btn.config(text="Hide Look", relief=tk.SUNKEN)
        else:
            self.preview_btn.config(text="Quick Look", relief=tk.RAISED)

    def step_compact(self) -> None:
        """Move one step toward the minimal toolbar layout."""
        self.set_compact_level(self.compact_level + 1)

    def step_expand(self) -> None:
        """Restore one step of hidden toolbar controls."""
        self.set_compact_level(self.compact_level - 1)

    def set_compact_level(self, level: int) -> None:
        """Switch toolbar between progressive levels: 0=Full, 1=Focus, 2=Snap+Heading, 3=Mini."""
        clamped = max(0, min(3, level))
        self.compact_level = clamped
        if self._on_mode_change is not None:
            self._on_mode_change()

        for frame in (self.file_frame, self.text_frame, self.action_frame, self.style_frame):
            frame.pack_forget()

        if clamped == 0:
            self.file_frame.pack(fill=tk.X, pady=(0, 6))
        if clamped <= 1:
            self.text_frame.pack(fill=tk.X)
            self.pinned_style_frame.pack_forget()
            self.pin_style_btn.pack_forget()
            if clamped == 0:
                if self.pinned_use_case_style is not None:
                    self.pinned_style_frame.pack(side=tk.LEFT)
                self.pin_style_btn.pack(side=tk.LEFT, padx=(2, 0))

        self.action_frame.pack(
            fill=tk.X,
            pady=(6, 0) if clamped <= 1 else (0, 0),
        )
        for widget in (
            self.heading_label,
            self.heading_entry,
            self.full_btn,
            self.crop_btn,
            self.replace_btn,
            self.save_btn,
        ):
            widget.pack_forget()

        if clamped <= 2:
            self.heading_label.pack(side=tk.LEFT)
            self.heading_entry.pack(side=tk.LEFT, padx=5)
        self.full_btn.pack(side=tk.LEFT, padx=2)
        self.crop_btn.pack(side=tk.LEFT, padx=2)
        if clamped == 0:
            self.replace_btn.pack(side=tk.LEFT, padx=2)
        if clamped <= 2:
            self.save_btn.pack(side=tk.LEFT, padx=2)

        if clamped == 0:
            self.style_frame.pack(fill=tk.X, pady=(6, 0))

        self.compact_btn.config(state=tk.NORMAL if clamped < 3 else tk.DISABLED)
        self.expand_btn.config(state=tk.NORMAL if clamped > 0 else tk.DISABLED)
        self.winfo_toplevel().geometry("")
