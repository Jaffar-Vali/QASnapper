"""Top-level application controller wiring UI widgets, capture, and .docx service."""

import os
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
from qasnapper.ui.tour import GuidedTour, TourStep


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
        self._active_tour: Optional[GuidedTour] = None
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.toolbar = SnapperToolbar(
            root,
            on_new=self.new_doc,
            on_open=self.open_doc,
            on_help=self.start_tour,
            on_toggle_preview=self.toggle_preview,
            on_full_snap=self.snap_full,
            on_crop_snap=self.snap_crop,
            on_replace_last=self.replace_last_snap,
            on_save=self.save_doc,
            on_add_text=self.add_text,
            on_mode_change=self._handle_toolbar_mode_change,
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

    def _prompt_save_as(self) -> Optional[str]:
        """Open a Save As dialog and return the chosen path, or None if cancelled."""
        return filedialog.asksaveasfilename(
            defaultextension=".docx",
            filetypes=DOCX_FILETYPES,
            initialfile=DEFAULT_DOC_FILENAME,
        ) or None

    def _resolve_target_path_conflicts(self, file_path: str) -> Optional[str]:
        """Check for missing/deleted or externally modified active files before saving."""
        if file_path != self.doc_service.current_file:
            return file_path

        if self.doc_service.is_active_file_missing():
            parent_dir = os.path.dirname(os.path.abspath(file_path)) or "."
            if not os.path.isdir(parent_dir):
                save_elsewhere = messagebox.askyesno(
                    "Folder Missing",
                    f"The folder for this file no longer exists:\n{file_path}\n\n"
                    f"Choose a new location to save your document?",
                )
                if not save_elsewhere:
                    self.doc_service.has_unsaved = True
                    self._sync_file_status()
                    return None
                alt_path = self._prompt_save_as()
                if not alt_path:
                    self.doc_service.has_unsaved = True
                    self._sync_file_status()
                    return None
                return alt_path

            choice = messagebox.askyesnocancel(
                "File Moved or Deleted",
                f"The active file no longer exists at:\n{file_path}\n\n"
                f"Save it back to this location?\n"
                f"Choose 'No' to save as a different file.",
            )
            if choice is None:
                self.doc_service.has_unsaved = True
                self._sync_file_status()
                return None
            if not choice:
                alt_path = self._prompt_save_as()
                if not alt_path:
                    self.doc_service.has_unsaved = True
                    self._sync_file_status()
                    return None
                return alt_path
            return file_path

        if self.doc_service.has_external_modification():
            overwrite = messagebox.askyesno(
                "File Changed Outside QASnapper",
                f"The file was modified by another program (for example, Word):\n"
                f"{file_path}\n\n"
                f"Overwrite it with QASnapper's version?\n"
                f"Choose 'No' to keep both by saving as a new file.",
            )
            if not overwrite:
                alt_path = self._prompt_save_as()
                if not alt_path:
                    self.doc_service.has_unsaved = True
                    self._sync_file_status()
                    return None
                return alt_path

        return file_path

    def _save_to_path(self, file_path: str, show_dialog: bool = True) -> bool:
        resolved_path = self._resolve_target_path_conflicts(file_path)
        if not resolved_path:
            return False

        try:
            saved_path = self.doc_service.save(resolved_path)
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

    def _build_tour_steps(self) -> list[TourStep]:
        """Return tour steps in visual reading order (left-to-right, top-to-bottom)."""
        return [
            # Row 1: file bar
            TourStep(
                title="New",
                description=(
                    "Start a fresh blank .docx document without closing the app "
                    "or deleting the previous file. If you have unsaved snaps, "
                    "it asks before discarding them."
                ),
                widget=self.toolbar.new_btn,
            ),
            TourStep(
                title="Open",
                description=(
                    "Open an existing .docx file to continue editing it. "
                    "Going forward, every screenshot you take will be added "
                    "directly into that file."
                ),
                widget=self.toolbar.open_btn,
            ),
            TourStep(
                title="Clear heading",
                description=(
                    "Controls what happens to the Use Case and Step Heading "
                    "boxes after you add or snap. When checked (default), "
                    "they clear automatically. Uncheck it to keep the text so "
                    "you can reuse or edit part of it."
                ),
                widget=self.toolbar.clear_heading_check,
            ),
            TourStep(
                title="Quick Look",
                description=(
                    "Opens a scrollable mini preview right below the toolbar so "
                    "you can quickly inspect your document without opening Word. "
                    "Use the − and + buttons to resize it as needed."
                ),
                widget=self.toolbar.preview_btn,
            ),
            # Row 2: use case / main heading
            TourStep(
                title="Use Case (Add)",
                description=(
                    "Enter the main heading or test case / use case title and "
                    "click Add (or press Enter) to insert it directly into the "
                    "document without taking a screenshot, using the selected "
                    "Font, Size, and Color (or your pinned style)."
                ),
                widget=self.toolbar.text_entry,
            ),
            TourStep(
                title="Pin Style (Use Case)",
                description=(
                    "Click Pin Style to lock the current Font, Size, and Color "
                    "for Use Case headings so you can change the bottom style "
                    "for Step Headings without affecting Use Case. Click Reset "
                    "anytime to follow the live controls again."
                ),
                widget=self.toolbar.pin_style_btn,
            ),
            # Row 3: step heading & capture actions
            TourStep(
                title="Step Heading",
                description=(
                    "Type the heading you want above the screenshot you are "
                    "about to take. You can leave it blank if you only want "
                    "the image—no auto-numbers are added."
                ),
                widget=self.toolbar.heading_entry,
            ),
            TourStep(
                title="Full Screen",
                description=(
                    "Captures your entire screen, saves it into the .docx file, "
                    "and adds the heading you typed above. You can also press "
                    "Enter in the heading box as a shortcut."
                ),
                widget=self.toolbar.full_btn,
            ),
            TourStep(
                title="Crop Snap",
                description=(
                    "Works just like Full Screen, except it freezes the screen "
                    "and lets you drag to crop any region (or the whole screen). "
                    "Press Esc to cancel."
                ),
                widget=self.toolbar.crop_btn,
            ),
            TourStep(
                title="Replace Last",
                description=(
                    "Accidentally took the wrong screenshot? Replace Last lets "
                    "you re-crop and overwrite only the last captured image.\n\n"
                    "Note: To edit something in the middle or clear everything, "
                    "open the .docx file and edit it manually in Word."
                ),
                widget=self.toolbar.replace_btn,
            ),
            TourStep(
                title="Save .docx",
                description=(
                    "Saves your document. For a new file, it asks for a file "
                    "name and destination (even if empty). If you already saved "
                    "or opened a file, it updates that existing .docx directly."
                ),
                widget=self.toolbar.save_btn,
            ),
            TourStep(
                title="Compact / Expand (− / +)",
                description=(
                    "Shrink the toolbar down to only the controls you need for "
                    "the current session: Focus (Use Case + Step + Save), "
                    "Snap + Heading + Save, or Mini (Full Screen + Crop only). "
                    "Click + anytime to expand back to full size."
                ),
                widget=self.toolbar.mode_frame,
            ),
            # Row 4: font styling & opacity
            TourStep(
                title="Font, Size & Color",
                description=(
                    "Choose the font family, size, and color for your heading. "
                    "Each time you snap, the currently selected style is applied "
                    "to that heading."
                ),
                widget=self.toolbar.style_frame,
            ),
            TourStep(
                title="Opacity",
                description=(
                    "Adjust window transparency (35%–100%) so you can see the "
                    "webpage or app behind QASnapper while keeping all controls "
                    "visible. Screenshots are always captured at full clarity."
                ),
                widget=self.toolbar.opacity_frame,
            ),
        ]

    def start_tour(self) -> None:
        """Launch the step-by-step guided tour (or focus it if already open)."""
        if self._active_tour is not None and self._active_tour.is_open:
            self._active_tour.focus()
            return

        self._active_tour = GuidedTour(
            self.root,
            self._build_tour_steps(),
            on_close=self._clear_active_tour,
        )

    def _clear_active_tour(self) -> None:
        self._active_tour = None

    def close_tour(self) -> None:
        """Close the guided tour if it is currently open."""
        if self._active_tour is not None and self._active_tour.is_open:
            self._active_tour.close()

    def _handle_toolbar_mode_change(self) -> None:
        """Close any open tour and auto-hide Quick Look when entering compact mode."""
        self.close_tour()
        if self.toolbar.compact_level > 0 and self.quick_look.is_open:
            self.toggle_preview()

    def toggle_preview(self) -> None:
        """Toggle the attached Quick Look preview panel."""
        is_open = self.quick_look.toggle()
        self.toolbar.set_preview_active(is_open)

    def _confirm_pending_use_case(self) -> bool:
        """Ask once per edited Use Case if user starts a screenshot without clicking Add."""
        if not self.toolbar.has_unadded_use_case():
            return True

        use_case_text = self.toolbar.get_note_text()
        choice = messagebox.askyesnocancel(
            "Unadded Use Case",
            f"You entered a Use Case that hasn't been added yet:\n"
            f'"{use_case_text}"\n\n'
            f"Add it to the document before taking this screenshot?",
        )
        if choice is None:
            return False
        if choice:
            self.add_text()
        else:
            self.toolbar.mark_use_case_handled()
        return True

    def snap_full(self) -> None:
        """Hide the toolbar, grab the full screen, and append to the document."""
        self.close_tour()
        if not self._confirm_pending_use_case():
            return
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
        self.close_tour()
        if not self._confirm_pending_use_case():
            return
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

    def add_text(self) -> None:
        """Append standalone text from the Use Case field without a screenshot."""
        text = self.toolbar.get_note_text()
        if not text:
            return
        style = self.toolbar.get_use_case_style()
        self.doc_service.append_text(text, style)
        self.toolbar.mark_use_case_handled()
        if self.toolbar.should_clear_heading():
            self.toolbar.clear_note_text()
        self._persist_if_active()
        self.quick_look.refresh(scroll_to_bottom=True)

    def _append_capture(
        self,
        image: Image.Image,
        heading_text: str,
        style: Optional[HeadingStyle] = None,
    ) -> None:
        active_style = style or self.toolbar.get_heading_style()
        self.doc_service.append_capture(image, heading_text, active_style)
        if self.toolbar.should_clear_heading():
            self.toolbar.clear_heading()
        self._persist_if_active()
        self.quick_look.refresh(scroll_to_bottom=True)

    def replace_last_snap(self) -> None:
        """Open the crop overlay to replace only the last image in the document."""
        self.close_tour()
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

    def _confirm_unsaved_changes(self, action_text: str) -> bool:
        """Prompt to save unsaved changes or a missing active file before leaving it."""
        if self.doc_service.is_active_file_missing():
            choice = messagebox.askyesnocancel(
                "File Moved or Deleted",
                f"The active file no longer exists on disk:\n"
                f"{self.doc_service.current_file}\n\n"
                f"Save a copy before {action_text}?",
            )
            if choice is None:
                return False
            if choice and not self.save_doc():
                return False
            return True

        if not self.doc_service.has_unsaved:
            return True

        choice = messagebox.askyesnocancel(
            "Unsaved Changes",
            f"You have unsaved changes.\n\n"
            f"Save the current document before {action_text}?",
        )
        if choice is None:
            return False
        if choice and not self.save_doc():
            return False
        return True

    def on_close(self) -> None:
        """Protect unsaved work before closing the application window."""
        if not self._confirm_unsaved_changes("closing"):
            return
        self.close_tour()
        self.root.destroy()

    def new_doc(self) -> None:
        """Start a fresh blank document (prompting if unsaved changes exist)."""
        if not self._confirm_unsaved_changes("starting a new document"):
            return

        self.doc_service.new_document()
        self._sync_file_status()
        self.quick_look.refresh(scroll_to_bottom=False)

    def open_doc(self) -> None:
        """Prompt to save unsaved changes, then open a different `.docx` file."""
        if not self._confirm_unsaved_changes("opening another file"):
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
