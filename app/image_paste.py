"""Windows Terminal bridge for Ctrl+V in an interactive Claude GPT console.

No keyboard hooks. Register the single chord only for a matching foreground
console with a picture available. Clipboard bitmaps stay with Claude Code.
"""

import ctypes as ct
import json
import os
import subprocess
import sys
import time
from ctypes import wintypes as wt
from pathlib import Path

kernel = ct.WinDLL("kernel32", use_last_error=True)
user = ct.WinDLL("user32", use_last_error=True)
shell = ct.WinDLL("shell32", use_last_error=True)
kernel.GetConsoleWindow.restype = wt.HWND
kernel.OpenProcess.restype = wt.HANDLE
kernel.CreateFileW.restype = wt.HANDLE
kernel.CloseHandle.argtypes = [wt.HANDLE]
kernel.QueryFullProcessImageNameW.argtypes = [
    wt.HANDLE,
    wt.DWORD,
    wt.LPWSTR,
    ct.POINTER(wt.DWORD),
]
kernel.WriteConsoleInputW.argtypes = [
    wt.HANDLE,
    ct.c_void_p,
    wt.DWORD,
    ct.POINTER(wt.DWORD),
]
user.GetForegroundWindow.restype = wt.HWND
user.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ct.c_int]
user.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ct.c_int]
user.GetClipboardData.restype = wt.HANDLE
shell.DragQueryFileW.argtypes = [wt.HANDLE, ct.c_uint, wt.LPWSTR, ct.c_uint]
PNG = user.RegisterClipboardFormatW("PNG")
CF_HDROP = 15
WM_HOTKEY = 0x0312
CHORD = 0x4347
PICTURES = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
INVALID = wt.HANDLE(-1).value


class InputRecord(ct.Structure):
    _fields_ = [
        ("type", wt.WORD),
        ("down", wt.BOOL),
        ("repeat", wt.WORD),
        ("key", wt.WORD),
        ("scan", wt.WORD),
        ("char", wt.WCHAR),
        ("state", wt.DWORD),
    ]


def console_pids():
    pids = (wt.DWORD * 128)()
    count = kernel.GetConsoleProcessList(pids, len(pids))
    return set(pids[:count]) if count <= len(pids) else set()


def client(pid):
    h = kernel.OpenProcess(0x1000, False, pid)
    if not h:
        return False
    try:
        path = ct.create_unicode_buffer(32768)
        size = wt.DWORD(len(path))
        if not kernel.QueryFullProcessImageNameW(h, 0, path, ct.byref(size)):
            return False
        return Path(path.value).name.lower() in {
            "claude.exe",
            "claude.aot.exe",
            "claude.orig.exe",
            "node.exe",
        }
    finally:
        kernel.CloseHandle(h)


def console_title():
    title = ct.create_unicode_buffer(4096)
    kernel.GetConsoleTitleW(title, len(title))
    return title.value


def focused(token):
    window = user.GetForegroundWindow()
    if not window:
        return False
    if window == kernel.GetConsoleWindow():
        return True
    buf = ct.create_unicode_buffer(512)
    user.GetClassNameW(window, buf, len(buf))
    if buf.value != "CASCADIA_HOSTING_WINDOW_CLASS":
        return False
    user.GetWindowTextW(window, buf, len(buf))
    return token in buf.value and console_title() == token


def image_available():
    return any(user.IsClipboardFormatAvailable(fmt) for fmt in (8, 17, 2, PNG) if fmt)


def picture_paths():
    if not user.IsClipboardFormatAvailable(CF_HDROP) or not user.OpenClipboard(None):
        return []
    try:
        drop = user.GetClipboardData(CF_HDROP)
        if not drop:
            return []
        count = shell.DragQueryFileW(drop, 0xFFFFFFFF, None, 0)
        if not 0 < count <= 12:
            return []
        paths = []
        buf = ct.create_unicode_buffer(32768)
        for i in range(count):
            if not shell.DragQueryFileW(drop, i, buf, len(buf)):
                return []
            p = buf.value
            if (
                Path(p).suffix.lower() not in PICTURES
                or not Path(p).is_absolute()
                or p.startswith("\\\\")
                or '"' in p
                or not p.isprintable()
            ):
                return []
            paths.append(p)
        return paths
    finally:
        user.CloseClipboard()


def paste_text(paths):
    if not paths:
        return ""
    # The bracketed paste is a file reference, never Enter or a shell command.
    refs = " ".join('@"' + p.replace("\\", "/") + '"' for p in paths) + " "
    return "\x1b[200~" + refs + "\x1b[201~"


def write_input(handle, text):
    # Write only to our console, even if another window takes focus mid-paste.
    units = text.encode("utf-16-le")
    events = (InputRecord * len(units))()
    for i in range(0, len(units), 2):
        char = chr(int.from_bytes(units[i : i + 2], "little"))
        key = 0x1B if char == "\x1b" else 0x56 if char == "v" else 0
        for offset in (0, 1):
            events[i + offset] = InputRecord(1, offset == 0, 1, key, 0, char, 0)
    done = wt.DWORD()
    return bool(
        kernel.WriteConsoleInputW(handle, events, len(events), ct.byref(done))
        and done.value == len(events)
    )


def watch(baseline):
    deadline = time.monotonic() + 40
    pid = None
    while time.monotonic() < deadline:
        pid = next((p for p in console_pids() - baseline if client(p)), None)
        if pid:
            break
        time.sleep(0.10)
    if not pid:
        return
    handle = kernel.CreateFileW("CONIN$", 0x40000000, 3, None, 3, 0, None)
    if handle in (None, INVALID):
        return
    tag = "Claude GPT [" + str(pid) + "]"
    previous = None
    registered = False
    msg = wt.MSG()
    try:
        while pid in console_pids():
            bitmap = image_available()
            possible = bitmap or user.IsClipboardFormatAvailable(CF_HDROP)
            if possible and os.environ.get("WT_SESSION") and console_title() != tag:
                previous = console_title()
                kernel.SetConsoleTitleW(tag)
            if not possible and previous is not None:
                if console_title() == tag:
                    kernel.SetConsoleTitleW(previous)
                previous = None
            wanted = possible and focused(tag)
            if wanted and not registered:
                # MOD_CONTROL | MOD_NOREPEAT
                registered = bool(user.RegisterHotKey(None, CHORD, 0x4002, 0x56))
            elif not wanted and registered:
                user.UnregisterHotKey(None, CHORD)
                registered = False
            while user.PeekMessageW(ct.byref(msg), None, WM_HOTKEY, WM_HOTKEY, 1):
                if msg.wParam != CHORD or not focused(tag) or pid not in console_pids():
                    continue
                text = "\x1bv" if image_available() else paste_text(picture_paths())
                if text and focused(tag):
                    write_input(handle, text)
            time.sleep(0.025 if possible else 0.075)
    finally:
        if registered:
            user.UnregisterHotKey(None, CHORD)
        if previous is not None and console_title() == tag:
            kernel.SetConsoleTitleW(previous)
        kernel.CloseHandle(handle)


def launch():
    if not sys.stdin.isatty() or not kernel.GetConsoleWindow():
        return
    if os.environ.get("CLAUDE_GPT_PASTE", "1") == "0":
        return
    try:
        prefs = json.loads(Path(__file__).with_name("panel-prefs.json").read_bytes())
        if isinstance(prefs, dict) and prefs.get("paste") is False:
            return
    except (OSError, ValueError):
        pass
    baseline = console_pids()
    if not baseline:
        return
    subprocess.Popen(
        [
            sys.executable,
            "-I",
            str(Path(__file__).resolve()),
            "--watch",
            *map(str, baseline),
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
    )


if __name__ == "__main__":
    if sys.argv[1:2] == ["--watch"]:
        watch(set(map(int, sys.argv[2:])))
    else:
        launch()
