"""Portable checks for Windows log paths and native window selection."""

import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "core"))
sys.path.insert(0, str(ROOT / "windows"))
import windows_logs
import win32dock


class WindowsLogRoots(unittest.TestCase):
    def test_classic_and_store(self):
        base = Path("Test Folder") / "用户" / "Local"
        with patch.dict(os.environ, LOCALAPPDATA=str(base)):
            self.assertEqual(windows_logs.log_roots(), [
                base / "Codex/Logs",
                base / "Packages/OpenAI.Codex_2p2nqsd0c76g0/LocalCache/Local/Codex/Logs",
            ])

    def test_default_folder(self):
        with patch.dict(os.environ, clear=True), patch.object(
                Path, "home", return_value=Path("home")):
            self.assertEqual(windows_logs.log_roots()[0], Path("home/AppData/Local/Codex/Logs"))


class WindowLookup(unittest.TestCase):
    def test_image_names(self):
        for name in ["ChatGPT.exe", "Codex.exe"]:
            self.assertTrue(win32dock._desktop_image(
                "C:/Program Files/WindowsApps/OpenAI.Codex_1.0_x64__abc/app/" + name))
            self.assertTrue(win32dock._desktop_image("D:/Apps/Codex/" + name))
        self.assertFalse(win32dock._desktop_image(
            "C:/Program Files/WindowsApps/OpenAI.ChatGPT_1.0_x64__abc/app/ChatGPT.exe"))
        self.assertFalse(win32dock._desktop_image("C:/Browser/App.exe"))

    def test_foreground_selection_and_fallback(self):
        main = (0, 0, 1920, 1040)
        left = (-1440, 0, 0, 880)
        frame = (-1400, 30, -200, 810)
        foreign = os.getpid() + 10
        target = foreign + 1
        with patch.object(win32dock, "_Win32") as constructor:
            api = constructor.return_value
            api.callback.side_effect = lambda fn: fn
            api.enum.side_effect = lambda fn, _: [fn(hwnd, 0) for hwnd in (1, 2, 3, 4)]
            api.visible.return_value = True
            api.iconic.return_value = False
            api.related.return_value = None
            api.pid.side_effect = {1: foreign, 2: target, 3: target, 4: os.getpid()}.get
            api.is_desktop.side_effect = lambda pid: pid == target
            api.frame.side_effect = {2: main, 3: frame}.get
            api.workarea.side_effect = lambda hwnd: left if hwnd == 3 else main
            api.foreground.return_value = 3
            self.assertEqual(win32dock.locate(), (target, True, frame, left))
            api.foreground.return_value = 4
            self.assertEqual(win32dock.locate(), (target, True, main, main))
            api.foreground.return_value = 1
            self.assertEqual(win32dock.locate(), (target, False, main, main))
            api.iconic.return_value = True
            self.assertEqual(win32dock.locate(), (0, False, None, main))

    @unittest.skipUnless(sys.platform == "win32", "requires native Windows APIs")
    def test_native_lookup(self):
        win32dock.enable_dpi_awareness()
        pid, active, rect, area = win32dock.locate()
        self.assertIsInstance(pid, int)
        self.assertIsInstance(active, bool)
        self.assertEqual(len(area), 4)
        if rect is not None:
            self.assertEqual(len(rect), 4)


if __name__ == "__main__":
    unittest.main()
