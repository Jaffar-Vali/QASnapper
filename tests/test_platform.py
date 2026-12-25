"""Unit tests for cross-platform permission checks and help messages."""

import os
import unittest
from unittest.mock import MagicMock, patch

from qasnapper import platform_utils


class PlatformUtilsTest(unittest.TestCase):
    def test_non_macos_permission_checks_return_true(self):
        with patch.object(platform_utils.sys, "platform", "win32"):
            self.assertTrue(platform_utils.check_screen_capture_permission())
            self.assertTrue(platform_utils.request_screen_capture_permission())

    def test_macos_permission_calls_core_graphics(self):
        mock_cg = MagicMock()
        mock_cg.CGPreflightScreenCaptureAccess.return_value = False
        mock_cg.CGRequestScreenCaptureAccess.return_value = True

        with patch.object(platform_utils.sys, "platform", "darwin"), \
             patch.object(platform_utils, "_load_core_graphics", return_value=mock_cg):
            self.assertFalse(platform_utils.check_screen_capture_permission())
            self.assertTrue(platform_utils.request_screen_capture_permission())

    def test_wayland_detection_and_help_messages(self):
        with patch.object(platform_utils.sys, "platform", "linux"), \
             patch.dict(os.environ, {"XDG_SESSION_TYPE": "wayland"}, clear=True):
            self.assertTrue(platform_utils.is_wayland_session())
            msg = platform_utils.get_screen_capture_help_message()
            self.assertIn("Wayland", msg)
            self.assertIn("gnome-screenshot", msg)

        with patch.object(platform_utils.sys, "platform", "darwin"):
            msg = platform_utils.get_screen_capture_help_message()
            self.assertIn("Screen Recording", msg)


if __name__ == "__main__":
    unittest.main()
