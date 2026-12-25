"""Unit tests for screenshot scaling helpers and RegionSelector."""

import tkinter as tk
import unittest
from unittest.mock import MagicMock, patch

from PIL import Image

from qasnapper.capture import (
    RegionSelector,
    ScreenCaptureError,
    capture_full_screen,
    scale_crop_box,
)
from qasnapper.capture.screen import fit_image_to_screen


class ScreenHelpersTest(unittest.TestCase):
    def test_fit_image_returns_same_object_when_matching(self):
        img = Image.new("RGB", (1920, 1080), "black")
        fitted = fit_image_to_screen(img, 1920, 1080)
        self.assertIs(fitted, img)

    def test_fit_image_resizes_when_dpi_differs(self):
        img = Image.new("RGB", (1920, 1080), "black")
        fitted = fit_image_to_screen(img, 1280, 720)
        self.assertEqual(fitted.size, (1280, 720))

    def test_scale_crop_box_handles_reverse_drag_and_clamping(self):
        box = scale_crop_box(
            start_x=1300,
            start_y=750,
            end_x=-20,
            end_y=360,
            image_size=(1920, 1080),
            screen_size=(1280, 720),
        )
        self.assertEqual(box, (0, 540, 1920, 1080))

    def test_capture_full_screen_uses_linux_fallback_when_imagegrab_fails(self):
        def fake_run(cmd, **_kwargs):
            Image.new("RGB", (64, 48), (10, 20, 30)).save(cmd[-1])
            return MagicMock(returncode=0)

        with patch("qasnapper.capture.screen.sys.platform", "linux"), \
             patch("qasnapper.capture.screen.ImageGrab.grab", side_effect=OSError("no x11")), \
             patch("qasnapper.capture.screen.shutil.which", side_effect=lambda name: f"/usr/bin/{name}" if name == "grim" else None), \
             patch("qasnapper.capture.screen.subprocess.run", side_effect=fake_run):
            img = capture_full_screen()

        self.assertEqual(img.size, (64, 48))
        self.assertEqual(img.getpixel((0, 0)), (10, 20, 30))

    def test_capture_full_screen_raises_helpful_error_when_all_backends_fail(self):
        with patch("qasnapper.capture.screen.sys.platform", "linux"), \
             patch("qasnapper.capture.screen.ImageGrab.grab", side_effect=OSError("blocked")), \
             patch("qasnapper.capture.screen.shutil.which", return_value=None):
            with self.assertRaises(ScreenCaptureError) as ctx:
                capture_full_screen()

        self.assertIn("gnome-screenshot", str(ctx.exception))


class RegionSelectorTest(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()

    def tearDown(self):
        self.root.destroy()

    def test_crops_full_resolution_region_under_dpi_mismatch(self):
        big_img = Image.new("RGB", (1920, 1080), "green")
        captured = []

        with patch("qasnapper.capture.region_selector.capture_full_screen", return_value=big_img), \
             patch.object(tk.Toplevel, "winfo_screenwidth", return_value=1280), \
             patch.object(tk.Toplevel, "winfo_screenheight", return_value=720):
            selector = RegionSelector(self.root, captured.append)
            selector.start_x, selector.start_y = 640, 360
            event = MagicMock(x=1280, y=720)
            selector.on_release(event)

        self.assertEqual(len(captured), 1)
        self.assertEqual(captured[0].size, (960, 540))

    def test_cancel_and_tiny_click_return_none(self):
        big_img = Image.new("RGB", (800, 600), "white")
        captured = []

        with patch("qasnapper.capture.region_selector.capture_full_screen", return_value=big_img):
            selector = RegionSelector(self.root, captured.append)
            selector.start_x, selector.start_y = 100, 100
            selector.on_release(MagicMock(x=102, y=102))

            selector2 = RegionSelector(self.root, captured.append)
            selector2.on_cancel(MagicMock())

        self.assertEqual(captured, [None, None])

    def test_accepts_precaptured_screenshot_without_grabbing(self):
        preset = Image.new("RGB", (320, 200), "purple")
        captured = []

        with patch("qasnapper.capture.region_selector.capture_full_screen") as mock_grab:
            selector = RegionSelector(self.root, captured.append, screenshot=preset)
            selector.on_cancel(MagicMock())

        mock_grab.assert_not_called()
        self.assertEqual(captured, [None])


if __name__ == "__main__":
    unittest.main()
