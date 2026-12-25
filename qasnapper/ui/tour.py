"""Interactive step-by-step guided tour spotlighting each control in QASnapper."""

import tkinter as tk
from dataclasses import dataclass
from typing import Callable, Optional

from qasnapper.config import COLORS


@dataclass(frozen=True)
class TourStep:
    """Single step shown inside the floating guided tour card."""

    title: str
    description: str
    widget: tk.Widget


class GuidedTour:
    """Floating callout popup that highlights each toolbar control in sequence."""

    def __init__(
        self,
        root: tk.Tk,
        steps: list[TourStep],
        on_close: Optional[Callable[[], None]] = None,
    ) -> None:
        self.root = root
        self.steps = steps
        self.on_close = on_close
        self.current_index = 0
        self.is_open = True

        self._highlighted_widget: Optional[tk.Widget] = None
        self._saved_options: dict[str, object] = {}

        self.popup = tk.Toplevel(root)
        self.popup.title("How to Use QASnapper")
        self.popup.transient(root)
        self.popup.attributes("-topmost", True)
        self.popup.resizable(False, False)
        self.popup.configure(
            bg=COLORS["tour_bg"],
            highlightthickness=2,
            highlightbackground=COLORS["tour_border"],
        )
        self.popup.protocol("WM_DELETE_WINDOW", self.close)

        container = tk.Frame(self.popup, bg=COLORS["tour_bg"], padx=14, pady=12)
        container.pack(fill=tk.BOTH, expand=True)

        self.step_var = tk.StringVar()
        tk.Label(
            container,
            textvariable=self.step_var,
            bg=COLORS["tour_bg"],
            fg=COLORS["tour_step_text"],
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        ).pack(fill=tk.X)

        self.title_var = tk.StringVar()
        tk.Label(
            container,
            textvariable=self.title_var,
            bg=COLORS["tour_bg"],
            fg=COLORS["tour_title"],
            font=("Segoe UI", 11, "bold"),
            anchor="w",
        ).pack(fill=tk.X, pady=(2, 4))

        self.desc_var = tk.StringVar()
        tk.Label(
            container,
            textvariable=self.desc_var,
            bg=COLORS["tour_bg"],
            fg=COLORS["tour_text"],
            font=("Segoe UI", 9),
            anchor="w",
            justify=tk.LEFT,
            wraplength=340,
        ).pack(fill=tk.X, pady=(0, 12))

        nav_frame = tk.Frame(container, bg=COLORS["tour_bg"])
        nav_frame.pack(fill=tk.X)

        self.skip_btn = tk.Button(
            nav_frame,
            text="Close",
            command=self.close,
            bg=COLORS["preview_bg"],
            fg=COLORS["tour_text"],
        )
        self.skip_btn.pack(side=tk.LEFT)

        self.next_btn = tk.Button(
            nav_frame,
            text="Next →",
            command=self.next_step,
            bg=COLORS["tour_btn_next"],
            fg="white",
            width=9,
        )
        self.next_btn.pack(side=tk.RIGHT, padx=(6, 0))

        self.back_btn = tk.Button(
            nav_frame,
            text="← Back",
            command=self.prev_step,
            width=8,
        )
        self.back_btn.pack(side=tk.RIGHT)

        self.popup.bind("<Escape>", lambda _event: self.close())
        self.popup.bind("<Right>", lambda _event: self.next_step())
        self.popup.bind("<Return>", lambda _event: self.next_step())
        self.popup.bind("<Left>", lambda _event: self.prev_step())

        self._show_step(0)

    def _restore_highlight(self) -> None:
        if self._highlighted_widget is None:
            return
        try:
            self._highlighted_widget.configure(**self._saved_options)
        except tk.TclError:
            pass
        self._highlighted_widget = None
        self._saved_options = {}

    def _apply_highlight(self, widget: tk.Widget) -> None:
        self._restore_highlight()
        self._highlighted_widget = widget

        if isinstance(widget, tk.Button):
            self._saved_options = {
                "bg": widget.cget("bg"),
                "fg": widget.cget("fg"),
            }
            widget.configure(
                bg=COLORS["tour_highlight_btn"],
                fg=COLORS["tour_highlight_btn_fg"],
            )
        elif isinstance(widget, (tk.Entry, tk.Frame, tk.Checkbutton)):
            self._saved_options = {"bg": widget.cget("bg")}
            widget.configure(bg=COLORS["tour_highlight_field"])

    def _position_near_widget(self, widget: tk.Widget) -> None:
        self.root.update_idletasks()
        self.popup.update_idletasks()

        popup_w = self.popup.winfo_reqwidth()
        popup_h = self.popup.winfo_reqheight()
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()

        target_x = widget.winfo_rootx()
        target_y = widget.winfo_rooty()
        target_h = widget.winfo_height()

        # Place below the widget when room permits, otherwise directly above it
        x = max(8, min(target_x, screen_w - popup_w - 8))
        y = target_y + target_h + 10
        if y + popup_h > screen_h - 40:
            y = max(8, target_y - popup_h - 10)

        self.popup.geometry(f"+{x}+{y}")

    def _show_step(self, index: int) -> None:
        self.current_index = index
        step = self.steps[index]
        total = len(self.steps)

        self.step_var.set(f"Step {index + 1} of {total}")
        self.title_var.set(step.title)
        self.desc_var.set(step.description)

        self.back_btn.config(state=tk.NORMAL if index > 0 else tk.DISABLED)
        self.next_btn.config(text="Done" if index == total - 1 else "Next →")

        self._apply_highlight(step.widget)
        self._position_near_widget(step.widget)

    def next_step(self) -> None:
        """Advance to the next step, or close the tour on the final step."""
        if not self.is_open:
            return
        if self.current_index < len(self.steps) - 1:
            self._show_step(self.current_index + 1)
        else:
            self.close()

    def prev_step(self) -> None:
        """Go back to the previous tour step."""
        if not self.is_open or self.current_index <= 0:
            return
        self._show_step(self.current_index - 1)

    def focus(self) -> None:
        """Bring the already-open tour card to the front."""
        if self.is_open:
            self.popup.lift()
            self.popup.focus_force()

    def close(self) -> None:
        """Restore highlighted widget styling and destroy the tour popup."""
        if not self.is_open:
            return
        self.is_open = False
        self._restore_highlight()
        try:
            self.popup.destroy()
        except tk.TclError:
            pass
        if self.on_close is not None:
            self.on_close()
