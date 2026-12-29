"""Hold heavy work while a game is being played.

Rendering, encoding, speech, transcription, Blender, layout sweeps and test
runs fill every core for minutes. That can make a game on the same PC freeze
for seconds at a time, so each of those steps first calls wait_while_playing(),
which waits while a game runs and returns once it closes. A step that has
already started is never interrupted. Buffer posting, stats and reports never
call it, so scheduled posts go out on time.

A game is either a program run from a Steam library (a path with
steamapps/common in it) or a foreground window that covers its whole monitor
with no title bar, which is how full-screen and borderless games, and
full-screen video, show.

The check reads the process list and the foreground window straight from
Windows through ctypes. It starts no programs: starting dozens of short
programs a minute can itself stall a PC.

Set TIKTOK_GAME_HOLD=off to run without the check.
"""
import os
import sys
import time

POLL_SECONDS = 15.0

# Steam keeps redistributable installers and controller layouts beside the
# games; running one is not playing.
NOT_GAMES = ("steamworks shared", "steam controller configs")

# The desktop and taskbar cover the monitor too.
SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}

WS_CAPTION = 0x00C00000


def steam_game(path):
    """The game's folder name if this program runs from a Steam library."""
    parts = path.replace("/", "\\").lower().split("\\")
    for k in range(len(parts) - 2):
        if parts[k] == "steamapps" and parts[k + 1] == "common" and k + 3 < len(parts):
            name = path.replace("/", "\\").split("\\")[k + 2]
            return None if name.lower() in NOT_GAMES else name
    return None


def covers_monitor(window, monitor, style, cls):
    """Whether a window (left, top, right, bottom) fills its monitor's whole
    area with no title bar. A maximised window keeps its title bar, so it never
    counts, even with the taskbar hidden."""
    if cls in SHELL_CLASSES or style & WS_CAPTION == WS_CAPTION:
        return False
    l, t, r, b = window
    ml, mt, mr, mb = monitor
    return l <= ml and t <= mt and r >= mr and b >= mb


def _windows():
    import ctypes
    from ctypes import wintypes
    return ctypes, wintypes


def process_paths():
    """Every running program's full path that this user may read."""
    if sys.platform != "win32":
        return []
    ctypes, wintypes = _windows()
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = wintypes.HANDLE
    size = 1024
    while True:
        pids = (wintypes.DWORD * size)()
        got = wintypes.DWORD()
        if not k32.K32EnumProcesses(pids, ctypes.sizeof(pids), ctypes.byref(got)):
            return []
        n = got.value // ctypes.sizeof(wintypes.DWORD)
        if n < size:
            break
        size *= 2
    paths = []
    buf = ctypes.create_unicode_buffer(1024)
    for pid in pids[:n]:
        h = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            continue
        try:
            length = wintypes.DWORD(len(buf))
            if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(length)):
                paths.append(buf.value)
        finally:
            k32.CloseHandle(h)
    return paths


def foreground_window():
    """(title, window rect, monitor rect, style, class) of the window in
    front, or None."""
    if sys.platform != "win32":
        return None
    ctypes, wintypes = _windows()
    u32 = ctypes.WinDLL("user32", use_last_error=True)
    u32.GetForegroundWindow.restype = wintypes.HWND
    u32.MonitorFromWindow.restype = wintypes.HANDLE
    u32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    u32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    u32.GetWindowLongW.restype = ctypes.c_long

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                    ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

    hwnd = u32.GetForegroundWindow()
    if not hwnd or not u32.IsWindowVisible(hwnd) or u32.IsIconic(hwnd):
        return None
    rect = wintypes.RECT()
    if not u32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return None
    mon = u32.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
    info = MONITORINFO()
    info.cbSize = ctypes.sizeof(MONITORINFO)
    if not mon or not u32.GetMonitorInfoW(mon, ctypes.byref(info)):
        return None
    cls = ctypes.create_unicode_buffer(256)
    u32.GetClassNameW(hwnd, cls, 256)
    title = ctypes.create_unicode_buffer(256)
    u32.GetWindowTextW(hwnd, title, 256)
    m = info.rcMonitor
    return (title.value, (rect.left, rect.top, rect.right, rect.bottom),
            (m.left, m.top, m.right, m.bottom), u32.GetWindowLongW(hwnd, -16) & 0xFFFFFFFF,
            cls.value)


def game_now():
    """What is being played, in a few words, or None."""
    for path in process_paths():
        name = steam_game(path)
        if name:
            return f"Steam game {name}"
    win = foreground_window()
    if win and covers_monitor(*win[1:]):
        return f"full-screen window {win[0] or win[4]!r}"
    return None


def enabled():
    return os.environ.get("TIKTOK_GAME_HOLD", "").strip().lower() not in ("off", "0", "no", "false")


def wait_while_playing(step, poll=POLL_SECONDS):
    """Wait while a game runs, then return the seconds waited. Says once when
    it starts holding the step and once when it lets it go."""
    if not enabled():
        return 0.0
    game = game_now()
    if not game:
        return 0.0
    start = time.monotonic()
    print(f"game check: holding {step} while {game} runs", file=sys.stderr, flush=True)
    while game:
        time.sleep(poll)
        game = game_now()
    waited = time.monotonic() - start
    print(f"game check: game closed after {waited / 60:.1f} min, starting {step}",
          file=sys.stderr, flush=True)
    return waited
