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
        self.assertTrue(text.endswith("... *"))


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


if __name__ == "__main__":
    unittest.main()
