"""Exercise the local bridge without reading or changing the user's clipboard."""

import os
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import Mock, patch

SOURCE = Path(__file__).resolve().parents[1] / "app/image_paste.py"


@unittest.skipUnless(sys.platform == "win32", "Uses Win32 console APIs")
class PasteTests(unittest.TestCase):
    def setUp(self):
        self.api = runpy.run_path(str(SOURCE))

    def test_ctrl_v_for_bitmap(self):
        self.assertEqual(self.bridge(True, True), ["\x1bv"])

    def test_plain_text_and_other_windows(self):
        self.assertEqual(self.bridge(False, True), [])
        self.assertEqual(self.bridge(True, False), [])

    def test_explorer_paths(self):
        result = self.bridge(
            False, True, [r"C:\Pictures\Фото 1.png", r"C:\Pictures\b.jpg"]
        )
        self.assertEqual(
            result,
            ['\x1b[200~@"C:/Pictures/Фото 1.png" @"C:/Pictures/b.jpg" \x1b[201~'],
        )
        self.assertNotIn("\r", result[0])
        self.assertNotIn("\n", result[0])

    def bridge(self, image, foreground, files=None):
        calls = []
        watch = self.api["watch"]
        user = Mock()
        user.IsClipboardFormatAvailable.return_value = bool(files)
        user.RegisterHotKey.return_value = 1
        user.PeekMessageW.side_effect = [int(foreground and (image or bool(files))), 0]
        msg = self.api["wt"].MSG()
        msg.wParam = self.api["CHORD"]
        # The target lives for one iteration, then disappears.
        sequence = (
            [{42}, {42}] + ([{42}] if foreground and (image or files) else []) + [set()]
        )
        kernel = Mock()
        kernel.CreateFileW.return_value = 7
        with (
            patch.dict(os.environ, {"WT_SESSION": ""}),
            patch.dict(
                watch.__globals__,
                {
                    "user": user,
                    "kernel": kernel,
                    "wt": Mock(MSG=lambda: msg),
                    "image_available": lambda: image,
                    "picture_paths": lambda: files,
                    "focused": lambda tag: foreground,
                    "console_pids": Mock(side_effect=sequence),
                    "client": lambda pid: pid == 42,
                    "write_input": lambda handle, text: calls.append(text),
                },
            ),
        ):
            watch(set())
        if foreground and (image or files):
            user.RegisterHotKey.assert_called_once_with(
                None, self.api["CHORD"], 0x4002, 0x56
            )
            user.UnregisterHotKey.assert_called_once()
        else:
            user.RegisterHotKey.assert_not_called()
        return calls
