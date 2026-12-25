"""Top-level application controller wiring UI widgets, capture, and .docx service."""

import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Optional

from PIL import Image

from qasnapper.capture import RegionSelector, ScreenCaptureError, capture_full_screen
from qasnapper.config import (
    APP_TITLE,
    CAPTURE_DELAY_MS,
    DEFAULT_DOC_FILENAME,
    DOCX_FILETYPES,
)
from qasnapper.document import EvidenceDocumentService
from qasnapper.models import HeadingStyle
from qasnapper.platform_utils import (
    check_screen_capture_permission,
    enable_dpi_awareness,
    get_screen_capture_help_message,
    request_screen_capture_permission,
)
from qasnapper.ui.quick_look import QuickLookPanel
from qasnapper.ui.toolbar import SnapperToolbar


class QASnapperApp:
    """Coordinate the toolbar, Quick Look panel, screen capture, and Word document."""

    def __init__(
        self,
        root: tk.Tk,
        doc_service: Optional[EvidenceDocumentService] = None,
    ) -> None:
        self.root = root
        self.root.title(APP_TITLE)
        self.root.attributes("-topmost", True)
        self.root.resizable(False, False)

        self.doc_service = doc_service or EvidenceDocumentService()

        self.toolbar = SnapperToolbar(
            root,
            on_open=self.open_doc,
            on_toggle_preview=self.toggle_preview,
            on_full_snap=self.snap_full,
            on_crop_snap=self.snap_crop,
            on_replace_last=self.replace_last_snap,
            on_save=self.save_doc,
        )
        self.toolbar.pack(fill=tk.X)

        self.quick_look = QuickLookPanel(
            root,
            anchor_widget=self.toolbar,
            snapshot_provider=self.doc_service.build_preview_snapshot,
        )

    def _sync_file_status(self) -> None:
        self.toolbar.update_file_status(
            self.doc_service.current_file,
            self.doc_service.has_unsaved,
        )

    def _persist_if_active(self) -> None:
        """Auto-save when an active `.docx` path is already chosen."""
        if self.doc_service.current_file:
            self._save_to_path(self.doc_service.current_file, show_dialog=False)
        else:
            self._sync_file_status()

    def _save_to_path(self, file_path: str, show_dialog: bool = True) -> bool:
        try:
            saved_path = self.doc_service.save(file_path)
        except OSError as exc:
            self._sync_file_status()
            messagebox.showerror(
                "Save Failed",
                f"Could not save to:\n{file_path}\n\n"
                f"If the file is open in Word, close it and click Save .docx.\n\n{exc}",
            )
            return False

        self._sync_file_status()
        if show_dialog:
            messagebox.showinfo("Saved", f"Evidence saved to:\n{saved_path}")
        return True

    def toggle_preview(self) -> None:
        """Toggle the attached Quick Look preview panel."""
        is_open = self.quick_look.toggle()
        self.toolbar.set_preview_active(is_open)

    def snap_full(self) -> None:
        """Hide the toolbar, grab the full screen, and append to the document."""
        heading_text = self.toolbar.get_heading_text()
        style = self.toolbar.get_heading_style()
        self.root.withdraw()
        self.root.after(
            CAPTURE_DELAY_MS,
            lambda: self._capture_full(heading_text, style),
        )

    def _try_capture_screen(self) -> Optional[Image.Image]:
        """Capture the screen and show OS-specific help if blocked or unavailable."""
        try:
            return capture_full_screen()
        except ScreenCaptureError as exc:
            self.root.deiconify()
            messagebox.showerror("Screen Capture Unavailable", str(exc))
            return None

    def _capture_full(self, heading_text: str, style: HeadingStyle) -> None:
        screenshot = self._try_capture_screen()
        if screenshot is None:
            return
        self.root.deiconify()
        self._append_capture(screenshot, heading_text, style)

    def snap_crop(self) -> None:
        """Hide the toolbar and open the fullscreen crop overlay."""
        heading_text = self.toolbar.get_heading_text()
        style = self.toolbar.get_heading_style()
        self.root.withdraw()
        self.root.after(
            CAPTURE_DELAY_MS,
            lambda: self._open_crop_overlay(
                lambda img: self._finish_crop(img, heading_text, style)
            ),
        )

    def _open_crop_overlay(self, callback) -> None:
        screenshot = self._try_capture_screen()
        if screenshot is None:
            return
        RegionSelector(self.root, callback, screenshot=screenshot)

    def _finish_crop(
        self,
        cropped_img: Optional[Image.Image],
        heading_text: str,
        style: HeadingStyle,
    ) -> None:
        self.root.deiconify()
        if cropped_img is not None:
            self._append_capture(cropped_img, heading_text, style)

    def _append_capture(
        self,
        image: Image.Image,
        heading_text: str,
        style: Optional[HeadingStyle] = None,
    ) -> None:
        active_style = style or self.toolbar.get_heading_style()
        self.doc_service.append_capture(image, heading_text, active_style)
        self.toolbar.clear_heading()
        self._persist_if_active()
        self.quick_look.refresh(scroll_to_bottom=True)

    def replace_last_snap(self) -> None:
        """Open the crop overlay to replace only the last image in the document."""
        if not self.doc_service.has_images():
            messagebox.showinfo(
                "No Image",
                "There is no image in the current document to replace.",
            )
            return

        self.root.withdraw()
        self.root.after(
            CAPTURE_DELAY_MS,
            lambda: self._open_crop_overlay(self._finish_replace_crop),
        )

    def _finish_replace_crop(self, cropped_img: Optional[Image.Image]) -> None:
        self.root.deiconify()
        if cropped_img is not None:
            self._replace_last_image(cropped_img)

    def _replace_last_image(self, image: Image.Image) -> None:
        if not self.doc_service.replace_last_image(image):
            messagebox.showinfo(
                "No Image",
                "There is no image in the current document to replace.",
            )
            return

        self._persist_if_active()
        self.quick_look.refresh(scroll_to_bottom=False)

    def save_doc(self) -> bool:
        """Save to the active `.docx` file, or prompt for a path if unsaved."""
        if self.doc_service.current_file:
            return self._save_to_path(self.doc_service.current_file, show_dialog=True)

        file_path = filedialog.asksaveasfilename(
            defaultextension=".docx",
            filetypes=DOCX_FILETYPES,
            initialfile=DEFAULT_DOC_FILENAME,
        )
        if file_path:
            return self._save_to_path(file_path, show_dialog=True)
        return False

    def open_doc(self) -> None:
        """Prompt to save unsaved changes, then open a different `.docx` file."""
        if self.doc_service.has_unsaved:
            choice = messagebox.askyesnocancel(
                "Unsaved Changes",
                "You have unsaved screenshots.\n\n"
                "Save the current document before opening another file?",
            )
            if choice is None:
                return
            if choice and not self.save_doc():
                return

        file_path = filedialog.askopenfilename(
            title="Open .docx File",
            filetypes=DOCX_FILETYPES,
        )
        if not file_path:
            return

        try:
            self.doc_service.open(file_path)
        except Exception as exc:
            messagebox.showerror(
                "Open Failed",
                f"Could not open:\n{file_path}\n\n{exc}",
            )
            return

        self._sync_file_status()
        self.quick_look.refresh(scroll_to_bottom=True)


def ensure_screen_capture_permission_on_launch() -> None:
    """On macOS, check/request Screen Recording permission and warn if still denied."""
    if check_screen_capture_permission():
        return
    if not request_screen_capture_permission():
        messagebox.showwarning(
            "Screen Recording Permission",
            get_screen_capture_help_message(),
        )


def main() -> None:
    """Application entrypoint."""
    enable_dpi_awareness()
    root = tk.Tk()
    QASnapperApp(root)
    ensure_screen_capture_permission_on_launch()
    root.mainloop()
