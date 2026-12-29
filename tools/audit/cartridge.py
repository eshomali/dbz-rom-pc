"""Headless mGBA input playback for local Legacy source comparisons.

One game per process. No file access by the game, persistence, cheats, network
or audio output. Inspection uses libretro's published memory descriptors.
"""
import ctypes as c
import hashlib
from pathlib import Path

from tools.inventory.rom import Image, KNOWN, require

DEFAULT = Path(__file__).resolve().parents[2] / ".tools/mgba_libretro.dll"
KEYS = {"B": 0, "E": 2, "S": 3, "U": 4, "D": 5, "L": 6, "R": 7, "A": 8, "l": 10, "r": 11}
Ptr, Size, Uint = c.c_void_p, c.c_size_t, c.c_uint


class Info(c.Structure):
    _fields_ = [("path", c.c_char_p), ("data", Ptr), ("size", Size), ("meta", c.c_char_p)]


class Region(c.Structure):
    _fields_ = [("flags", c.c_uint64), ("ptr", Ptr), ("offset", Size), ("start", Size),
                ("select", Size), ("disconnect", Size), ("length", Size), ("space", c.c_char_p)]


class Maps(c.Structure):
    _fields_ = [("regions", c.POINTER(Region)), ("count", Uint)]


def pad(keys):
    require(isinstance(keys, str) and all(k in KEYS for k in keys)
            and len(set(keys)) == len(keys) and not {"L", "R"} <= set(keys)
            and not {"U", "D"} <= set(keys), "invalid GBA buttons")
    return sum(1 << KEYS[k] for k in keys)


class Game:
    active = False

    def __init__(self, image, core=DEFAULT):
        require(not Game.active, "only one running libretro game per process")
        image = image.data if isinstance(image, Image) else image
        self.source = hashlib.sha1(image, usedforsecurity=False).hexdigest()
        require(KNOWN.get(self.source) in ("legacy1", "legacy2"), "use a verified standalone US Legacy image")
        self.frame = self.buttons = 0
        self.regions = {}
        self.video = None
        self.fmt = 0
        self.callbacks = []
        path = Path(core).resolve(strict=True)
        self.digest = hashlib.sha256(path.read_bytes()).hexdigest()
        self.lib = c.CDLL(str(path))
        self._bind("init", None)
        self._bind("deinit", None)
        self._bind("run", None)
        self._bind("load_game", c.c_bool, c.POINTER(Info))
        self._bind("unload_game", None)
        self._bind("serialize_size", Size)
        self._bind("serialize", c.c_bool, Ptr, Size)
        self._bind("unserialize", c.c_bool, Ptr, Size)
        self._callback("environment", self._env, c.c_bool, Uint, Ptr)
        self._callback("video_refresh", self._video, None, Ptr, Uint, Uint, Size)
        self._callback("audio_sample", lambda *_: None, None, c.c_int16, c.c_int16)
        self._callback("audio_sample_batch", lambda _, n: n, Size, Ptr, Size)
        self._callback("input_poll", lambda: None, None)
        self._callback("input_state", self._input, c.c_int16, Uint, Uint, Uint, Uint)
        self.lib.retro_init()
        self.rom = c.create_string_buffer(image, len(image))
        info = Info(b"local.gba", c.addressof(self.rom), len(image), None)
        self.loaded = self.lib.retro_load_game(c.byref(info))
        self.closed = False
        Game.active = True
        if self.loaded:
            self._bind("reset", None)()
        if not self.loaded or not {0x02000000, 0x03000000} <= self.regions.keys():
            self.close()
            raise RuntimeError("mGBA did not publish both GBA memory regions")

    def _bind(self, name, result, *args):
        f = getattr(self.lib, "retro_" + name)
        f.restype = result
        f.argtypes = args
        return f

    def _callback(self, name, f, result, *args):
        signature = c.CFUNCTYPE(result, *args)
        self.callbacks.append(signature(f))
        self._bind("set_" + name, None, signature)(self.callbacks[-1])

    def _env(self, cmd, data):
        if cmd == 10:
            self.fmt = Uint.from_address(data).value
            return self.fmt in (0, 1, 2)
        if cmd == 36 or cmd == 0x10024:  # SET_MEMORY_MAPS, including experimental flag
            m = Maps.from_address(data)
            for i in range(m.count):
                r = m.regions[i]
                if r.ptr and r.length and 0x02000000 <= r.start <= 0x07000000:
                    self.regions[r.start] = (r.ptr + r.offset, r.length)
            return True
        return cmd in (51, 0x10033)  # GET_INPUT_BITMASKS

    def _input(self, port, device, index, key):
        if port or device != 1 or index:
            return 0
        return self.buttons if key == 256 else int(bool(self.buttons & (1 << key)))

    def _video(self, data, w, h, pitch):
        if data:
            self.video = (data, w, h, pitch)

    def screen(self):
        from PIL import Image as Picture
        require(self.loaded and self.video, "no frame")
        data, w, h, pitch = self.video
        return Picture.frombytes("RGB", (w, h), c.string_at(data, pitch * h),
                                 "raw", ("BGR;15", "BGRX", "BGR;16")[self.fmt], pitch, 1)

    def step(self, keys="", frames=1):
        require(self.loaded and type(frames) is int and frames >= 0, "invalid frame count")
        self.buttons = pad(keys)
        run = self.lib.retro_run
        for _ in range(frames):
            run()
        self.frame += frames

    def read(self, address, size):
        base = address & 0xFF000000
        pointer, length = self.regions.get(base, (0, 0))
        require(self.loaded and pointer and 0 <= size <= length - (address - base), "invalid GBA RAM range")
        return c.string_at(pointer + address - base, size)

    def u8(self, address):
        return self.read(address, 1)[0]

    def u16(self, address):
        return int.from_bytes(self.read(address, 2), "little")

    def u32(self, address):
        return int.from_bytes(self.read(address, 4), "little")

    def save(self):
        require(self.loaded, "closed game")
        length = self.lib.retro_serialize_size()
        data = c.create_string_buffer(length)
        require(length and self.lib.retro_serialize(data, length), "mGBA snapshot failed")
        return self.frame.to_bytes(8, "little") + data.raw

    def restore(self, snapshot):
        require(self.loaded and len(snapshot) == self.lib.retro_serialize_size() + 8
                and self.lib.retro_unserialize(snapshot[8:], len(snapshot) - 8), "mGBA restore failed")
        self.frame = int.from_bytes(snapshot[:8], "little")
        self.video = None

    def close(self):
        if self.closed:
            return
        self.closed = True
        if self.loaded:
            self.lib.retro_unload_game()
        self.lib.retro_deinit()
        self.loaded = Game.active = False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
