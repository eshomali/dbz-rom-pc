"""Run a wrapped Win32 game on a private, never activated test desktop."""
import ctypes as c
from ctypes import wintypes as w
from contextlib import contextmanager
import subprocess
import time
import uuid

from PIL import Image

from campaign import check


user = c.WinDLL("user32", use_last_error=True)
kernel = c.WinDLL("kernel32", use_last_error=True)
gdi = c.WinDLL("gdi32", use_last_error=True)
H = w.HANDLE
S = w.LPCWSTR
N = w.DWORD
P = c.c_void_p
callback = c.WINFUNCTYPE(w.BOOL, H, w.LPARAM)


class Startup(c.Structure):
    _fields_ = [("cb", N), ("reserved", S), ("desktop", S), ("title", S),
                ("options", N * 8), ("show", w.WORD), ("count", w.WORD), ("extra", P),
                ("stdin", H), ("stdout", H), ("stderr", H)]


class Process(c.Structure):
    _fields_ = [("handle", H), ("thread", H), ("pid", N), ("tid", N)]


class BasicLimits(c.Structure):
    _fields_ = [("times", c.c_longlong * 2), ("flags", N), ("working_set", c.c_size_t * 2),
                ("active", N), ("affinity", c.c_size_t), ("priority", N), ("scheduling", N)]


class ExtendedLimits(c.Structure):
    _fields_ = [("basic", BasicLimits), ("io", c.c_ulonglong * 6), ("memory", c.c_size_t * 4)]


def api(dll, name, result, *args):
    call = getattr(dll, name)
    call.argtypes = args
    call.restype = result
    return call


def require(result):
    if not result:
        raise c.WinError(c.get_last_error())
    return result


desktop = api(user, "CreateDesktopW", H, S, P, P, N, N, P)
close_desktop = api(user, "CloseDesktop", w.BOOL, H)
enum_windows = api(user, "EnumDesktopWindows", w.BOOL, H, callback, w.LPARAM)
enum_children = api(user, "EnumChildWindows", w.BOOL, H, callback, w.LPARAM)
get_text = api(user, "GetWindowTextW", c.c_int, H, w.LPWSTR, c.c_int)
get_class = api(user, "GetClassNameW", c.c_int, H, w.LPWSTR, c.c_int)
visible = api(user, "IsWindowVisible", w.BOOL, H)
post = api(user, "PostMessageW", w.BOOL, H, N, w.WPARAM, w.LPARAM)
start = api(kernel, "CreateProcessW", w.BOOL, S, w.LPWSTR, P, P, w.BOOL, N, P, S, P, P)
close = api(kernel, "CloseHandle", w.BOOL, H)
wait = api(kernel, "WaitForSingleObject", N, H, N)
exit_code = api(kernel, "GetExitCodeProcess", w.BOOL, H, P)
new_job = api(kernel, "CreateJobObjectW", H, P, S)
set_job = api(kernel, "SetInformationJobObject", w.BOOL, H, N, P, N)
assign = api(kernel, "AssignProcessToJobObject", w.BOOL, H, H)
end_job = api(kernel, "TerminateJobObject", w.BOOL, H, N)
resume = api(kernel, "ResumeThread", N, H)
stop = api(kernel, "TerminateProcess", w.BOOL, H, N)
get_rect = api(user, "GetClientRect", w.BOOL, H, P)
get_dc = api(user, "GetDC", H, H)
release_dc = api(user, "ReleaseDC", w.BOOL, H, H)
compatible = api(gdi, "CreateCompatibleDC", H, H)
bitmap = api(gdi, "CreateCompatibleBitmap", H, H, c.c_int, c.c_int)
select = api(gdi, "SelectObject", H, H, H)
delete = api(gdi, "DeleteObject", w.BOOL, H)
delete_dc = api(gdi, "DeleteDC", w.BOOL, H)
capture = api(user, "PrintWindow", w.BOOL, H, H, N)
bits = api(gdi, "GetBitmapBits", w.LONG, H, w.LONG, P)


def read_text(hwnd, get=get_text):
    buf = c.create_unicode_buffer(2048)
    get(hwnd, buf, len(buf))
    return buf.value


def windows(handle, enum=enum_windows):
    result = []

    @callback
    def collect(hwnd, unused):
        if visible(hwnd):
            result.append((hwnd, read_text(hwnd, get_class), read_text(hwnd)))
        return True

    enum(handle, collect, 0)
    return result


def image(hwnd):
    rect = w.RECT()
    require(get_rect(hwnd, c.byref(rect)))
    width, height = rect.right, rect.bottom
    dc = require(get_dc(hwnd))
    try:
        mem = require(compatible(dc))
        try:
            bmp = require(bitmap(dc, width, height))
            try:
                old = require(select(mem, bmp))
                try:
                    require(capture(hwnd, mem, 3))
                finally:
                    select(mem, old)
                pixels = c.create_string_buffer(width * height * 4)
                check(bits(bmp, len(pixels), pixels) == len(pixels), "Expected a 32-bit desktop")
                return Image.frombytes("RGB", (width, height), pixels.raw, "raw", "BGRX")
            finally:
                delete(bmp)
        finally:
            delete_dc(mem)
    finally:
        release_dc(hwnd, dc)


def send(hwnd, key):
    vk, scan = {"enter": (13, 0x1C), "down": (40, 0x150), "up": (38, 0x148),
                "back": (27, 1), "x": (88, 0x2D), "z": (90, 0x2C)}[key]
    code = 1 + (scan << 16)
    require(post(hwnd, 0x100, vk, code))
    time.sleep(.09)
    require(post(hwnd, 0x101, vk, code | 0xC0000000))
    time.sleep(.24)


@contextmanager
def launch(exe, cwd, *args, include_desktop=False):
    """Never switch desktops or send global keyboard events."""
    name = "R9-" + uuid.uuid4().hex
    desk = require(desktop(name, None, None, 0, 0x1FF, None))
    proc = Process()
    job = None
    try:
        job = require(new_job(None, None))
        # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE also covers sudden loss of Python.
        limits = ExtendedLimits()
        limits.basic.flags = 0x2000
        require(set_job(job, 9, c.byref(limits), c.sizeof(limits)))
        startup = Startup(cb=c.sizeof(Startup), desktop=name)
        line = c.create_unicode_buffer(subprocess.list2cmdline([str(exe), *map(str, args)]))
        require(start(str(exe), line, None, None, False, 4, None, str(cwd),
                      c.byref(startup), c.byref(proc)))
        if not assign(job, proc.handle):
            stop(proc.handle, 1)
            raise c.WinError(c.get_last_error())
        check(resume(proc.thread) == 1, "Could not start launcher")
        deadline = time.monotonic() + 600
        while time.monotonic() < deadline:
            for hwnd, cls, title in windows(desk):
                if cls == "#32770" or title:
                    window = (hwnd, cls, title, proc.handle)
                    yield (*window, desk) if include_desktop else window
                    return
            check(wait(proc.handle, 0) != 0, f"{exe.name} exited before opening")
            time.sleep(.1)
        raise TimeoutError(f"No window on the test desktop for {exe.name}")
    finally:
        if job:
            # A failed wrapper may already have exited with a game still
            # attached to this desktop. Close all members of our job.
            end_job(job, 1)
            if proc.handle and wait(proc.handle, 0) != 0:
                wait(proc.handle, 5000)
            close(job)
        for h in (proc.thread, proc.handle):
            if h:
                close(h)
        close_desktop(desk)


def finish(hwnd, proc, expected=0):
    require(post(hwnd, 0x10, 0, 0))
    check(wait(proc, 15000) == 0, "Launcher did not exit")
    code = N()
    require(exit_code(proc, c.byref(code)))
    check(code.value == expected, f"Launcher returned {code.value}, expected {expected}")
