"""Headless Tkinter integration tests for QASnapperApp and its UI panels."""

import os
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

from docx import Document
from PIL import Image

from qasnapper.capture import ScreenCaptureError
from qasnapper.platform_utils import enable_dpi_awareness
from qasnapper.ui import QASnapperApp
from qasnapper.ui.app import ensure_screen_capture_permission_on_launch
from qasnapper.ui.toolbar import format_file_label


class ToolbarHelpersTest(unittest.TestCase):
    def test_format_file_label_truncates_long_names_and_marks_unsaved(self):
        text, _ = format_file_label(None, False)
        self.assertEqual(text, "File: Not saved yet")
        text, _ = format_file_label(None, True)
        self.assertEqual(text, "File: Not saved yet *")

        long_name = "a" * 60 + ".docx"
        text, _ = format_file_label(os.path.join("C:\\tmp", long_name), True)
        self.assertTrue(text.endswith("....docx *"))


class QASnapperAppIntegrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        enable_dpi_awareness()

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = QASnapperApp(self.root)

    def tearDown(self):
        self.root.destroy()

    def test_full_workflow_save_append_replace_open_and_quick_look(self):
        with tempfile.TemporaryDirectory() as tmp:
            path1 = os.path.join(tmp, "evidence.docx")
            path2 = os.path.join(tmp, "other.docx")

            # Empty save updates file label
            with patch("qasnapper.ui.app.filedialog.asksaveasfilename", return_value=path1), \
                 patch("qasnapper.ui.app.messagebox.showinfo"):
                self.assertTrue(self.app.save_doc())
            self.assertEqual(self.app.toolbar.file_label_var.get(), "File: evidence.docx")

            # Replace on empty document informs user
            with patch("qasnapper.ui.app.messagebox.showinfo") as mock_info:
                self.app.replace_last_snap()
                mock_info.assert_called_once()

            # Toggle Quick Look open
            self.app.toggle_preview()
            self.assertTrue(self.app.quick_look.is_open)
            self.assertEqual(self.app.toolbar.preview_btn.cget("text"), "Hide Look")
            self.assertEqual(self.app.quick_look.info_var.get(), "Quick Look (empty)")
            init_w, init_h = self.app.quick_look.width, self.app.quick_look.height

            # Invalid size safely falls back to default 13
            self.app.toolbar.font_size_var.set("bad")
            self.assertEqual(self.app.toolbar.get_heading_style().font_size, 13)

            # Append two styled captures while preview is open
            self.app.toolbar.font_name_var.set("Arial")
            self.app.toolbar.font_size_var.set("15")
            self.app.toolbar.set_font_color("#C62828")
            self.app.toolbar.heading_entry.insert(0, "Fail Step")
            with patch("qasnapper.ui.app.capture_full_screen", return_value=Image.new("RGB", (800, 400), "red")):
                self.app._capture_full(
                    self.app.toolbar.get_heading_text(),
                    self.app.toolbar.get_heading_style(),
                )
            self.assertEqual(self.app.toolbar.heading_entry.get(), "")
            self.assertEqual(self.app.quick_look.info_var.get(), "Quick Look (1 image)")
            self.assertFalse(self.app.doc_service.has_unsaved)

            self.app._append_capture(Image.new("RGB", (200, 100), "blue"), "Second")
            self.assertEqual(self.app.quick_look.info_var.get(), "Quick Look (2 images)")

            # Replace last image keeps count at 2 and preserves draft heading
            self.app.toolbar.heading_entry.insert(0, "Draft")
            with patch.object(self.root, "deiconify"):
                self.app._finish_replace_crop(Image.new("RGB", (300, 120), "green"))
            self.assertEqual(self.app.toolbar.heading_entry.get(), "Draft")
            self.assertEqual(self.app.quick_look.info_var.get(), "Quick Look (2 images)")
            self.assertFalse(self.app.doc_service.has_unsaved)

            # Resize Quick Look up and back down
            self.app.quick_look.resize(90)
            self.assertEqual(self.app.quick_look.width, init_w + 90)
            self.assertEqual(self.app.quick_look.height, init_h + 90)
            self.app.quick_look.resize(-90)
            self.assertEqual(self.app.quick_look.width, init_w)
            self.assertEqual(self.app.quick_look.height, init_h)

            # Open another document refreshes label and preview
            d2 = Document()
            d2.add_heading("Existing Heading", level=2)
            d2.save(path2)
            with patch("qasnapper.ui.app.filedialog.askopenfilename", return_value=path2):
                self.app.open_doc()
            self.assertEqual(self.app.toolbar.file_label_var.get(), "File: other.docx")
            self.assertEqual(self.app.quick_look.info_var.get(), "Quick Look (0 images)")

            # Save error marks unsaved indicator
            with patch.object(self.app.doc_service, "save", side_effect=PermissionError("locked")), \
                 patch("qasnapper.ui.app.messagebox.showerror") as mock_err:
                self.app._append_capture(Image.new("RGB", (50, 50), "gray"), "Locked")
                mock_err.assert_called_once()
            self.assertTrue(self.app.doc_service.has_unsaved)
            self.assertEqual(self.app.toolbar.file_label_var.get(), "File: other.docx *")

            # Toggle Quick Look closed
            self.app.toggle_preview()
            self.assertFalse(self.app.quick_look.is_open)
            self.assertEqual(self.app.toolbar.preview_btn.cget("text"), "Quick Look")

    def test_capture_error_restores_window_and_shows_help(self):
        with patch("qasnapper.ui.app.capture_full_screen", side_effect=ScreenCaptureError("blocked\nhelp")), \
             patch.object(self.root, "deiconify") as mock_restore, \
             patch("qasnapper.ui.app.messagebox.showerror") as mock_err:
            self.app._open_crop_overlay(lambda _img: None)

        mock_restore.assert_called_once()
        mock_err.assert_called_once()

    def test_startup_permission_check_requests_and_warns_when_denied(self):
        with patch("qasnapper.ui.app.check_screen_capture_permission", return_value=False), \
             patch("qasnapper.ui.app.request_screen_capture_permission", return_value=False), \
             patch("qasnapper.ui.app.messagebox.showwarning") as mock_warn:
            ensure_screen_capture_permission_on_launch()

        mock_warn.assert_called_once()

    def test_guided_tour_walks_all_steps_and_restores_styles(self):
        orig_new_bg = self.app.toolbar.new_btn.cget("bg")
        orig_open_bg = self.app.toolbar.open_btn.cget("bg")
        orig_entry_bg = self.app.toolbar.heading_entry.cget("bg")
        orig_check_bg = self.app.toolbar.clear_heading_check.cget("bg")

        self.app.start_tour()
        tour = self.app._active_tour
        self.assertIsNotNone(tour)
        self.assertTrue(tour.is_open)
        self.assertEqual(tour.title_var.get(), "New")
        self.assertEqual(tour.step_var.get(), "Step 1 of 14")
        self.assertEqual(self.app.toolbar.new_btn.cget("bg"), "#FFD54F")

        # Calling start_tour again reuses the open tour instead of duplicating it
        self.app.start_tour()
        self.assertIs(self.app._active_tour, tour)

        # Next moves to Open and restores New button color
        tour.next_step()
        self.assertEqual(tour.title_var.get(), "Open")
        self.assertEqual(self.app.toolbar.new_btn.cget("bg"), orig_new_bg)
        self.assertEqual(self.app.toolbar.open_btn.cget("bg"), "#FFD54F")

        # Back returns to New and restores Open button color
        tour.prev_step()
        self.assertEqual(tour.title_var.get(), "New")
        self.assertEqual(self.app.toolbar.open_btn.cget("bg"), orig_open_bg)

        # Step through all controls in reading order (left-to-right, top-to-bottom)
        expected_titles = [
            "New",
            "Open",
            "Clear heading",
            "Quick Look",
            "Use Case (Add)",
            "Pin Style (Use Case)",
            "Step Heading",
            "Full Screen",
            "Crop Snap",
            "Replace Last",
            "Save .docx",
            "Compact / Expand (− / +)",
            "Font, Size & Color",
            "Opacity",
        ]
        seen = []
        for idx in range(len(expected_titles)):
            seen.append(tour.title_var.get())
            if tour.title_var.get() == "Step Heading":
                self.assertEqual(self.app.toolbar.heading_entry.cget("bg"), "#FFF9C4")
            if idx == len(expected_titles) - 1:
                self.assertEqual(tour.next_btn.cget("text"), "Done")
            tour.next_step()

        self.assertEqual(seen, expected_titles)
        self.assertIsNone(self.app._active_tour)
        self.assertEqual(self.app.toolbar.new_btn.cget("bg"), orig_new_bg)
        self.assertEqual(self.app.toolbar.open_btn.cget("bg"), orig_open_bg)
        self.assertEqual(self.app.toolbar.heading_entry.cget("bg"), orig_entry_bg)
        self.assertEqual(self.app.toolbar.clear_heading_check.cget("bg"), orig_check_bg)

    def test_starting_capture_closes_active_tour(self):
        self.app.start_tour()
        self.assertIsNotNone(self.app._active_tour)
        with patch.object(self.root, "withdraw"), patch.object(self.root, "after"):
            self.app.snap_full()
        self.assertIsNone(self.app._active_tour)

    def test_clear_heading_checkbox_controls_clearing_after_capture(self):
        img = Image.new("RGB", (60, 40), "blue")

        # Default is checked: heading clears after capture
        self.assertTrue(self.app.toolbar.should_clear_heading())
        self.app.toolbar.heading_entry.insert(0, "TC01 - Login")
        self.app._append_capture(img, self.app.toolbar.get_heading_text())
        self.assertEqual(self.app.toolbar.heading_entry.get(), "")

        # Unchecked: heading stays so user can reuse/edit part of it
        self.app.toolbar.clear_heading_var.set(False)
        self.app.toolbar.heading_entry.insert(0, "TC02 - Checkout Step 1")
        self.app._append_capture(img, self.app.toolbar.get_heading_text())
        self.assertEqual(self.app.toolbar.heading_entry.get(), "TC02 - Checkout Step 1")

        # Re-checked: heading clears again on the next capture
        self.app.toolbar.clear_heading_var.set(True)
        self.app._append_capture(img, self.app.toolbar.get_heading_text())
        self.assertEqual(self.app.toolbar.heading_entry.get(), "")

    def test_new_doc_resets_state_and_respects_unsaved_prompt(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "existing.docx")
            with patch("qasnapper.ui.app.filedialog.asksaveasfilename", return_value=path), \
                 patch("qasnapper.ui.app.messagebox.showinfo"):
                self.app.save_doc()

            self.app.toggle_preview()
            self.app._append_capture(Image.new("RGB", (80, 60), "red"), "Old Step")
            self.assertEqual(self.app.quick_look.info_var.get(), "Quick Look (1 image)")
            self.assertFalse(self.app.doc_service.has_unsaved)

            # Saved file -> New resets immediately without prompting and keeps file on disk
            self.app.new_doc()
            self.assertIsNone(self.app.doc_service.current_file)
            self.assertFalse(self.app.doc_service.has_unsaved)
            self.assertEqual(self.app.toolbar.file_label_var.get(), "File: Not saved yet")
            self.assertEqual(self.app.quick_look.info_var.get(), "Quick Look (empty)")
            self.assertTrue(os.path.exists(path))

            # Unsaved capture + Cancel -> keeps current document
            self.app._append_capture(Image.new("RGB", (80, 60), "green"), "Unsaved")
            with patch("qasnapper.ui.app.messagebox.askyesnocancel", return_value=None):
                self.app.new_doc()
            self.assertTrue(self.app.doc_service.has_images())

            # Unsaved capture + Discard (No) -> resets cleanly
            with patch("qasnapper.ui.app.messagebox.askyesnocancel", return_value=False):
                self.app.new_doc()
            self.assertFalse(self.app.doc_service.has_images())
            self.assertFalse(self.app.doc_service.has_unsaved)

    def test_add_text_appends_to_doc_auto_saves_and_refreshes_preview(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "text_only.docx")
            with patch("qasnapper.ui.app.filedialog.asksaveasfilename", return_value=path), \
                 patch("qasnapper.ui.app.messagebox.showinfo"):
                self.app.save_doc()

            self.app.toggle_preview()

            # Blank input does nothing
            self.app.toolbar.text_entry.insert(0, "   ")
            self.app.add_text()
            self.assertEqual(len(self.app.doc_service.doc.paragraphs), 0)

            # Non-empty text with Clear heading checked (default): adds, clears, auto-saves
            self.app.toolbar.text_entry.insert(0, "UC-01: Login Flow")
            self.app.add_text()
            self.assertEqual(self.app.toolbar.text_entry.get(), "")
            self.assertFalse(self.app.doc_service.has_unsaved)
            self.assertEqual(self.app.quick_look.info_var.get(), "Quick Look (0 images)")

            # With Clear heading unchecked: keeps Use Case text for reuse/editing
            self.app.toolbar.clear_heading_var.set(False)
            self.app.toolbar.text_entry.insert(0, "UC-02: Checkout")
            self.app.add_text()
            self.assertEqual(self.app.toolbar.text_entry.get(), "UC-02: Checkout")

            reloaded = Document(path)
            self.assertEqual(
                [p.text for p in reloaded.paragraphs],
                ["UC-01: Login Flow", "UC-02: Checkout"],
            )
            self.assertEqual(len(reloaded.inline_shapes), 0)

    def test_on_close_blocks_exit_when_cancelled_and_saves_when_confirmed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "close_guard.docx")
            self.app._append_capture(Image.new("RGB", (40, 40), "blue"), "Before Close")
            self.assertTrue(self.app.doc_service.has_unsaved)

            # Cancel keeps window open and preserves unsaved work
            with patch("qasnapper.ui.app.messagebox.askyesnocancel", return_value=None), \
                 patch.object(self.root, "destroy") as mock_destroy:
                self.app.on_close()
                mock_destroy.assert_not_called()
            self.assertTrue(self.app.doc_service.has_unsaved)

            # Yes saves first, then destroys window
            with patch("qasnapper.ui.app.messagebox.askyesnocancel", return_value=True), \
                 patch("qasnapper.ui.app.filedialog.asksaveasfilename", return_value=path), \
                 patch("qasnapper.ui.app.messagebox.showinfo"), \
                 patch.object(self.root, "destroy") as mock_destroy:
                self.app.on_close()
                mock_destroy.assert_called_once()
            self.assertTrue(os.path.exists(path))
            self.assertFalse(self.app.doc_service.has_unsaved)

    def test_external_modification_offers_save_as_instead_of_overwriting(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig_path = os.path.join(tmp, "orig.docx")
            copy_path = os.path.join(tmp, "copy.docx")
            with patch("qasnapper.ui.app.filedialog.asksaveasfilename", return_value=orig_path), \
                 patch("qasnapper.ui.app.messagebox.showinfo"):
                self.app.save_doc()

            with patch.object(self.app.doc_service, "has_external_modification", return_value=True), \
                 patch("qasnapper.ui.app.messagebox.askyesno", return_value=False), \
                 patch("qasnapper.ui.app.filedialog.asksaveasfilename", return_value=copy_path):
                self.app._append_capture(Image.new("RGB", (40, 40), "red"), "Safe Copy")

            self.assertEqual(self.app.doc_service.current_file, copy_path)
            self.assertTrue(os.path.exists(copy_path))

    def test_pin_use_case_style_locks_style_and_resets_cleanly(self):
        from docx.shared import Pt, RGBColor

        # Pin Arial 18pt Red for Use Case
        self.app.toolbar.font_name_var.set("Arial")
        self.app.toolbar.font_size_var.set("18")
        self.app.toolbar.set_font_color("#C62828")
        self.app.toolbar.toggle_pin_use_case_style()

        self.assertEqual(self.app.toolbar.pin_style_btn.cget("text"), "Reset")
        self.assertEqual(self.app.toolbar.pinned_style_var.get(), "Arial 18pt")
        self.assertEqual(self.app.toolbar.pinned_color_swatch.cget("bg"), "#C62828")

        # Change live font controls for Step Headings
        self.app.toolbar.font_name_var.set("Georgia")
        self.app.toolbar.font_size_var.set("11")
        self.app.toolbar.set_font_color("#2E7D32")

        self.app.toolbar.text_entry.insert(0, "UC-10: Pinned Style")
        self.app.add_text()
        self.app._append_capture(Image.new("RGB", (40, 40), "blue"), "Step 1")

        # Reset pin -> next Use Case follows live Georgia 11pt Green
        self.app.toolbar.toggle_pin_use_case_style()
        self.assertEqual(self.app.toolbar.pin_style_btn.cget("text"), "Pin Style")
        self.assertIsNone(self.app.toolbar.pinned_use_case_style)
        self.assertEqual(self.app.toolbar.pinned_style_var.get(), "")

        self.app.toolbar.text_entry.insert(0, "UC-11: Live Style")
        self.app.add_text()

        paragraphs = self.app.doc_service.doc.paragraphs
        uc_pinned = paragraphs[0].runs[0]
        step_run = paragraphs[1].runs[0]
        uc_live = paragraphs[4].runs[0]

        self.assertEqual((uc_pinned.font.name, uc_pinned.font.size, uc_pinned.font.color.rgb), ("Arial", Pt(18), RGBColor(0xC6, 0x28, 0x28)))
        self.assertEqual((step_run.font.name, step_run.font.size, step_run.font.color.rgb), ("Georgia", Pt(11), RGBColor(0x2E, 0x7D, 0x32)))
        self.assertEqual((uc_live.font.name, uc_live.font.size, uc_live.font.color.rgb), ("Georgia", Pt(11), RGBColor(0x2E, 0x7D, 0x32)))

    def test_unadded_use_case_prompts_once_per_edit_before_screenshot(self):
        self.app.toolbar.text_entry.insert(0, "UC-20: Forgot Add")
        self.assertTrue(self.app.toolbar.has_unadded_use_case())

        # Cancel aborts screenshot and keeps dirty state
        with patch("qasnapper.ui.app.messagebox.askyesnocancel", return_value=None), \
             patch.object(self.root, "withdraw") as mock_withdraw:
            self.app.snap_full()
            mock_withdraw.assert_not_called()
        self.assertTrue(self.app.toolbar.has_unadded_use_case())

        # No skips adding, proceeds with screenshot, and suppresses repeat prompts
        with patch("qasnapper.ui.app.messagebox.askyesnocancel", return_value=False) as mock_ask, \
             patch.object(self.root, "withdraw"), \
             patch.object(self.root, "after"):
            self.app.snap_full()
            self.app.snap_crop()
        mock_ask.assert_called_once()
        self.assertFalse(self.app.toolbar.has_unadded_use_case())
        self.assertEqual(len(self.app.doc_service.doc.paragraphs), 0)

        # Editing Use Case again re-arms prompt; Yes adds it (and clears if checked)
        self.app.toolbar.text_entry.insert(tk.END, " Edited")
        self.assertTrue(self.app.toolbar.has_unadded_use_case())
        with patch("qasnapper.ui.app.messagebox.askyesnocancel", return_value=True) as mock_ask, \
             patch.object(self.root, "withdraw") as mock_withdraw, \
             patch.object(self.root, "after"):
            self.app.snap_crop()
        mock_ask.assert_called_once()
        mock_withdraw.assert_called_once()
        self.assertEqual(self.app.toolbar.text_entry.get(), "")
        self.assertEqual(
            [p.text for p in self.app.doc_service.doc.paragraphs],
            ["UC-20: Forgot Add Edited"],
        )

    def test_progressive_compact_modes_hide_and_restore_controls(self):
        t = self.app.toolbar
        self.assertEqual(t.compact_level, 0)
        self.assertEqual(t.expand_btn.cget("state"), "disabled")
        self.assertEqual(t.compact_btn.cget("state"), "normal")

        # Level 1 (Focus): Use Case + Step Heading + Full/Crop/Save; File/Replace/Pin/Style hidden
        t.step_compact()
        self.assertEqual(t.compact_level, 1)
        self.assertFalse(bool(t.file_frame.winfo_manager()))
        self.assertTrue(bool(t.text_frame.winfo_manager()))
        self.assertFalse(bool(t.pin_style_btn.winfo_manager()))
        self.assertTrue(bool(t.heading_entry.winfo_manager()))
        self.assertTrue(bool(t.save_btn.winfo_manager()))
        self.assertFalse(bool(t.replace_btn.winfo_manager()))
        self.assertFalse(bool(t.style_frame.winfo_manager()))

        # Level 2 (Snap + Heading + Save): Step Heading + Full/Crop/Save
        t.step_compact()
        self.assertEqual(t.compact_level, 2)
        self.assertFalse(bool(t.text_frame.winfo_manager()))
        self.assertTrue(bool(t.heading_entry.winfo_manager()))
        self.assertTrue(bool(t.save_btn.winfo_manager()))
        self.assertTrue(bool(t.full_btn.winfo_manager()))
        self.assertTrue(bool(t.crop_btn.winfo_manager()))

        # Level 3 (Mini): Full Screen + Crop Snap + Expand/Compact only
        t.step_compact()
        self.assertEqual(t.compact_level, 3)
        self.assertFalse(bool(t.heading_entry.winfo_manager()))
        self.assertFalse(bool(t.save_btn.winfo_manager()))
        self.assertTrue(bool(t.full_btn.winfo_manager()))
        self.assertTrue(bool(t.crop_btn.winfo_manager()))
        self.assertEqual(t.compact_btn.cget("state"), "disabled")
        self.assertEqual(t.expand_btn.cget("state"), "normal")

        # Expand back all the way to Level 0 (Full)
        t.step_expand()
        t.step_expand()
        t.step_expand()
        self.assertEqual(t.compact_level, 0)
        self.assertTrue(bool(t.file_frame.winfo_manager()))
        self.assertTrue(bool(t.text_frame.winfo_manager()))
        self.assertTrue(bool(t.pin_style_btn.winfo_manager()))
        self.assertTrue(bool(t.replace_btn.winfo_manager()))
        self.assertTrue(bool(t.style_frame.winfo_manager()))

    def test_opacity_slider_updates_window_alpha_and_clamps_range(self):
        t = self.app.toolbar
        self.assertEqual(t.opacity_value_var.get(), "100%")

        with patch.object(self.root, "attributes", wraps=self.root.attributes) as mock_attrs:
            t.set_opacity_percent(55)
            self.assertEqual(t.opacity_value_var.get(), "55%")
            mock_attrs.assert_any_call("-alpha", 0.55)

            # Clamps below minimum (35%) and above maximum (100%)
            t.set_opacity_percent(10)
            self.assertEqual(t.opacity_value_var.get(), "35%")
            mock_attrs.assert_any_call("-alpha", 0.35)

            t.set_opacity_percent(150)
            self.assertEqual(t.opacity_value_var.get(), "100%")
            mock_attrs.assert_any_call("-alpha", 1.0)

    def test_entering_compact_mode_auto_hides_quick_look(self):
        self.app.toggle_preview()
        self.assertTrue(self.app.quick_look.is_open)
        self.assertEqual(self.app.toolbar.preview_btn.cget("text"), "Hide Look")

        self.app.toolbar.step_compact()
        self.assertEqual(self.app.toolbar.compact_level, 1)
        self.assertFalse(self.app.quick_look.is_open)
        self.assertEqual(self.app.toolbar.preview_btn.cget("text"), "Quick Look")

    def test_deleted_active_file_warns_on_close_and_supports_save_as(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "deleted_later.docx")
            copy_path = os.path.join(tmp, "rescued.docx")
            with patch("qasnapper.ui.app.filedialog.asksaveasfilename", return_value=path), \
                 patch("qasnapper.ui.app.messagebox.showinfo"):
                self.app.save_doc()

            self.app._append_capture(Image.new("RGB", (40, 40), "blue"), "Important Step")
            self.assertFalse(self.app.doc_service.has_unsaved)

            # Delete file externally while QASnapper is open
            os.remove(path)

            # Closing with Cancel keeps app open
            with patch("qasnapper.ui.app.messagebox.askyesnocancel", return_value=None), \
                 patch.object(self.root, "destroy") as mock_destroy:
                self.app.on_close()
                mock_destroy.assert_not_called()

            # Closing with Yes -> Save As rescues the document to a new path
            with patch("qasnapper.ui.app.messagebox.askyesnocancel", side_effect=[True, False]), \
                 patch("qasnapper.ui.app.filedialog.asksaveasfilename", return_value=copy_path), \
                 patch("qasnapper.ui.app.messagebox.showinfo"), \
                 patch.object(self.root, "destroy") as mock_destroy:
                self.app.on_close()
                mock_destroy.assert_called_once()

            self.assertTrue(os.path.exists(copy_path))
            self.assertFalse(os.path.exists(path))

    def test_missing_parent_folder_prompts_save_as_on_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            sub_dir = os.path.join(tmp, "gone_folder")
            os.makedirs(sub_dir)
            path = os.path.join(sub_dir, "report.docx")
            copy_path = os.path.join(tmp, "safe_report.docx")
            with patch("qasnapper.ui.app.filedialog.asksaveasfilename", return_value=path), \
                 patch("qasnapper.ui.app.messagebox.showinfo"):
                self.app.save_doc()

            os.remove(path)
            os.rmdir(sub_dir)

            with patch("qasnapper.ui.app.messagebox.askyesno", return_value=True), \
                 patch("qasnapper.ui.app.filedialog.asksaveasfilename", return_value=copy_path), \
                 patch("qasnapper.ui.app.messagebox.showinfo"):
                self.assertTrue(self.app.save_doc())

            self.assertEqual(self.app.doc_service.current_file, copy_path)
            self.assertTrue(os.path.exists(copy_path))

    def test_pin_use_case_style_locks_style_and_resets_cleanly(self):
        from docx.shared import Pt, RGBColor

        # Pin Arial 18pt Red for Use Case
        self.app.toolbar.font_name_var.set("Arial")
        self.app.toolbar.font_size_var.set("18")
        self.app.toolbar.set_font_color("#C62828")
        self.app.toolbar.toggle_pin_use_case_style()

        self.assertEqual(self.app.toolbar.pin_style_btn.cget("text"), "Reset")
        self.assertEqual(self.app.toolbar.pinned_style_var.get(), "Arial 18pt")
        self.assertEqual(self.app.toolbar.pinned_color_swatch.cget("bg"), "#C62828")

        # Change live font controls for Step Headings
        self.app.toolbar.font_name_var.set("Georgia")
        self.app.toolbar.font_size_var.set("11")
        self.app.toolbar.set_font_color("#2E7D32")

        self.app.toolbar.text_entry.insert(0, "UC-10: Pinned Style")
        self.app.add_text()
        self.app._append_capture(Image.new("RGB", (40, 40), "blue"), "Step 1")

        # Reset pin -> next Use Case follows live Georgia 11pt Green
        self.app.toolbar.toggle_pin_use_case_style()
        self.assertEqual(self.app.toolbar.pin_style_btn.cget("text"), "Pin Style")
        self.assertIsNone(self.app.toolbar.pinned_use_case_style)
        self.assertEqual(self.app.toolbar.pinned_style_var.get(), "")

        self.app.toolbar.text_entry.insert(0, "UC-11: Live Style")
        self.app.add_text()

        paragraphs = self.app.doc_service.doc.paragraphs
        uc_pinned = paragraphs[0].runs[0]
        step_run = paragraphs[1].runs[0]
        uc_live = paragraphs[4].runs[0]

        self.assertEqual((uc_pinned.font.name, uc_pinned.font.size, uc_pinned.font.color.rgb), ("Arial", Pt(18), RGBColor(0xC6, 0x28, 0x28)))
        self.assertEqual((step_run.font.name, step_run.font.size, step_run.font.color.rgb), ("Georgia", Pt(11), RGBColor(0x2E, 0x7D, 0x32)))
        self.assertEqual((uc_live.font.name, uc_live.font.size, uc_live.font.color.rgb), ("Georgia", Pt(11), RGBColor(0x2E, 0x7D, 0x32)))

    def test_unadded_use_case_prompts_once_per_edit_before_screenshot(self):
        self.app.toolbar.text_entry.insert(0, "UC-20: Forgot Add")
        self.assertTrue(self.app.toolbar.has_unadded_use_case())

        # Cancel aborts screenshot and keeps dirty state
        with patch("qasnapper.ui.app.messagebox.askyesnocancel", return_value=None), \
             patch.object(self.root, "withdraw") as mock_withdraw:
            self.app.snap_full()
            mock_withdraw.assert_not_called()
        self.assertTrue(self.app.toolbar.has_unadded_use_case())

        # No skips adding, proceeds with screenshot, and suppresses repeat prompts
        with patch("qasnapper.ui.app.messagebox.askyesnocancel", return_value=False) as mock_ask, \
             patch.object(self.root, "withdraw"), \
             patch.object(self.root, "after"):
            self.app.snap_full()
            self.app.snap_crop()
        mock_ask.assert_called_once()
        self.assertFalse(self.app.toolbar.has_unadded_use_case())
        self.assertEqual(len(self.app.doc_service.doc.paragraphs), 0)

        # Editing Use Case again re-arms prompt; Yes adds it (and clears if checked)
        self.app.toolbar.text_entry.insert(tk.END, " Edited")
        self.assertTrue(self.app.toolbar.has_unadded_use_case())
        with patch("qasnapper.ui.app.messagebox.askyesnocancel", return_value=True) as mock_ask, \
             patch.object(self.root, "withdraw") as mock_withdraw, \
             patch.object(self.root, "after"):
            self.app.snap_crop()
        mock_ask.assert_called_once()
        mock_withdraw.assert_called_once()
        self.assertEqual(self.app.toolbar.text_entry.get(), "")
        self.assertEqual(
            [p.text for p in self.app.doc_service.doc.paragraphs],
            ["UC-20: Forgot Add Edited"],
        )

    def test_progressive_compact_modes_hide_and_restore_controls(self):
        t = self.app.toolbar
        self.assertEqual(t.compact_level, 0)
        self.assertEqual(t.expand_btn.cget("state"), "disabled")
        self.assertEqual(t.compact_btn.cget("state"), "normal")

        # Level 1 (Focus): Use Case + Step Heading + Full/Crop/Save; File/Replace/Pin/Style hidden
        t.step_compact()
        self.assertEqual(t.compact_level, 1)
        self.assertFalse(bool(t.file_frame.winfo_manager()))
        self.assertTrue(bool(t.text_frame.winfo_manager()))
        self.assertFalse(bool(t.pin_style_btn.winfo_manager()))
        self.assertTrue(bool(t.heading_entry.winfo_manager()))
        self.assertTrue(bool(t.save_btn.winfo_manager()))
        self.assertFalse(bool(t.replace_btn.winfo_manager()))
        self.assertFalse(bool(t.style_frame.winfo_manager()))

        # Level 2 (Snap + Heading + Save): Step Heading + Full/Crop/Save
        t.step_compact()
        self.assertEqual(t.compact_level, 2)
        self.assertFalse(bool(t.text_frame.winfo_manager()))
        self.assertTrue(bool(t.heading_entry.winfo_manager()))
        self.assertTrue(bool(t.save_btn.winfo_manager()))
        self.assertTrue(bool(t.full_btn.winfo_manager()))
        self.assertTrue(bool(t.crop_btn.winfo_manager()))

        # Level 3 (Mini): Full Screen + Crop Snap + Expand/Compact only
        t.step_compact()
        self.assertEqual(t.compact_level, 3)
        self.assertFalse(bool(t.heading_entry.winfo_manager()))
        self.assertFalse(bool(t.save_btn.winfo_manager()))
        self.assertTrue(bool(t.full_btn.winfo_manager()))
        self.assertTrue(bool(t.crop_btn.winfo_manager()))
        self.assertEqual(t.compact_btn.cget("state"), "disabled")
        self.assertEqual(t.expand_btn.cget("state"), "normal")

        # Expand back all the way to Level 0 (Full)
        t.step_expand()
        t.step_expand()
        t.step_expand()
        self.assertEqual(t.compact_level, 0)
        self.assertTrue(bool(t.file_frame.winfo_manager()))
        self.assertTrue(bool(t.text_frame.winfo_manager()))
        self.assertTrue(bool(t.pin_style_btn.winfo_manager()))
        self.assertTrue(bool(t.replace_btn.winfo_manager()))
        self.assertTrue(bool(t.style_frame.winfo_manager()))

    def test_opacity_slider_updates_window_alpha_and_clamps_range(self):
        t = self.app.toolbar
        self.assertEqual(t.opacity_value_var.get(), "100%")

        with patch.object(self.root, "attributes", wraps=self.root.attributes) as mock_attrs:
            t.set_opacity_percent(55)
            self.assertEqual(t.opacity_value_var.get(), "55%")
            mock_attrs.assert_any_call("-alpha", 0.55)

            # Clamps below minimum (35%) and above maximum (100%)
            t.set_opacity_percent(10)
            self.assertEqual(t.opacity_value_var.get(), "35%")
            mock_attrs.assert_any_call("-alpha", 0.35)

            t.set_opacity_percent(150)
            self.assertEqual(t.opacity_value_var.get(), "100%")
            mock_attrs.assert_any_call("-alpha", 1.0)

    def test_entering_compact_mode_auto_hides_quick_look(self):
        self.app.toggle_preview()
        self.assertTrue(self.app.quick_look.is_open)
        self.assertEqual(self.app.toolbar.preview_btn.cget("text"), "Hide Look")

        self.app.toolbar.step_compact()
        self.assertEqual(self.app.toolbar.compact_level, 1)
        self.assertFalse(self.app.quick_look.is_open)
        self.assertEqual(self.app.toolbar.preview_btn.cget("text"), "Quick Look")


if __name__ == "__main__":
    unittest.main()
