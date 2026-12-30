"""Offline, per-folder Windows content installation. Never write a player slot."""
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import ctypes
from ctypes import wintypes
import json
import os
import shutil
import stat
import subprocess
import tempfile

from tools.audit import r2_readings, r3_dialogue
from tools.inventory.rom import Invalid, read_image, require


TITLES = {"legacy1": "The Legacy of Goku", "legacy2": "The Legacy of Goku II", "buu": "Buu’s Fury"}
LAYERS = {"base": None, "legacy-one": 1, "legacy-two": 1, "legacy-art": 5, "legacy-travel": 1}
CLASSIC = "Enter,Enter"
TRILOGY = "Enter,ArrowDown,ArrowDown,ArrowDown,ArrowDown,Enter"


def identify(files):
    found = {}
    for path in files:
        try:
            key, _, _ = read_image(path)
        except Invalid as exc:
            raise Invalid(f"{path.name} — {exc}. Select the standalone US game.") from exc
        require(key not in found, f"Two files match {TITLES[key]}. Choose one copy.")
        found[key] = path.absolute()
    missing = [name for key, name in TITLES.items() if key not in found]
    require(not missing, "Still needed — " + ", ".join(missing))
    return found


def plain(path):
    """Never follow a junction or symlink at a setup-owned path."""
    try:
        attr = path.lstat()
    except FileNotFoundError:
        return False
    require(not (getattr(attr, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
            and not stat.S_ISLNK(attr.st_mode), f"Move the linked folder or file out of the way first — {path}")
    return True


def directory(path):
    if not plain(path):
        path.mkdir()
    require(path.is_dir(), f"Expected a folder at {path}")


@contextmanager
def exclusive(data):
    directory(data)
    path = data / ".trilogy.lock"
    plain(path)
    api = ctypes.WinDLL("kernel32", use_last_error=True)
    create = api.CreateFileW
    create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                       wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    create.restype = wintypes.HANDLE
    # OPEN_ALWAYS, no sharing. Launchers hold shared handles while in play.
    handle = create(str(path), 0xC0000000, 0, None, 4, 0x80, None)
    if handle == wintypes.HANDLE(-1).value:
        code = ctypes.get_last_error()
        if code == 32:
            raise Invalid("Close the game or other setup window, then try again.")
        raise ctypes.WinError(code)
    try:
        yield
    finally:
        api.CloseHandle.argtypes = [wintypes.HANDLE]
        api.CloseHandle(handle)


def copy_entry(source, target):
    require(plain(source), f"Missing file during upgrade — {source.name}")
    if source.is_dir():
        directory(target)
        for entry in source.iterdir():
            copy_entry(entry, target / entry.name)
    else:
        require(source.is_file(), f"Cannot preserve {source.name}")
        shutil.copy2(source, target)


def manifest(layer):
    path = layer / "pack.json"
    require(plain(layer) and plain(path), f"Missing {layer.name}/pack.json. Check your installation.")
    try:
        info = json.loads(path.read_bytes())
    except (UnicodeError, ValueError) as exc:
        raise Invalid(f"Unreadable {layer.name}/pack.json. Preserve your edits before reinstalling.") from exc
    require(isinstance(info, dict) and info.get("id") == layer.name and info.get("format_version") == 1,
            f"Unrecognized pack in {layer.name}. Preserve it before reinstalling.")
    return info


def preserve(live, target):
    if not plain(live):
        return
    require(live.is_dir(), "The content location must be a folder.")
    for item in live.iterdir():
        require(item.name == item.name.lower() or item.name.lower() not in LAYERS,
                f"Unexpected capitalization in {item.name}. Use the original pack name.")
        if item.name in LAYERS:
            # Never replace a folder belonging to a different pack.
            manifest(item)
        elif item.name == ".base-swap-previous":
            raise Invalid("Finish Classic recovery with Play Buu's Fury before upgrading.")
        elif not item.name.startswith((".base-previous-", ".legacy-previous-", ".base-import-", ".legacy-import-")):
            # Historical copies and abandoned imports stay with the archived tree.
            copy_entry(item, target / item.name)


def archive(data):
    backups = data / "pack-backups"
    directory(backups)
    return backups / datetime.now().strftime("%Y%m%d-%H%M%S-%f")


def recover(data):
    """A crash can leave either side of the two same-volume renames outstanding."""
    previous = data / ".trilogy-previous"
    if not plain(previous):
        return None
    require(previous.is_dir(), "The interrupted installation is not a folder.")
    live = data / "content"
    if not plain(live):
        previous.rename(live)
        return "Previous installation recovered."
    # A complete new installation has already been published.
    require(live.is_dir(), "Cannot archive the previous installation. Check userdata/content.")
    previous.rename(archive(data))
    return "Finished archiving the previous installation."


def activate(data, ready):
    live, previous = data / "content", data / ".trilogy-previous"
    require(plain(ready) and ready.is_dir() and not plain(previous), "Finish recovery first.")
    if not plain(live):
        ready.rename(live)
        return None
    require(live.is_dir(), "Expected a content folder.")
    backup = archive(data)
    live.rename(previous)
    try:
        ready.rename(live)
    except OSError:
        previous.rename(live)
        raise
    try:
        previous.rename(backup)
    except OSError as exc:
        raise Invalid("Content installed. Reopen setup to archive the previous version.") from exc
    return backup.name


def invoke(root, name, args, label):
    exe = root / "bin" / name
    require(exe.is_file(), f"Missing bin/{name}. Extract the complete Windows build.")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("WF_", "_PYI_"))}
    flags = subprocess.CREATE_NO_WINDOW
    if name in ("wf-extract.exe", "wf-legacy.exe"):
        # Yield CPU time to foreground play during bulk content creation.
        flags |= subprocess.BELOW_NORMAL_PRIORITY_CLASS
    try:
        p = subprocess.run([exe, *args], cwd=root, env=env, capture_output=True, timeout=600,
                           creationflags=flags)
    except subprocess.TimeoutExpired as exc:
        raise Invalid(f"{label} timed out. Check free space and close other game windows.") from exc
    text = (p.stdout + p.stderr).decode("utf8", errors="replace")
    if p.returncode:
        raise Invalid(f"{label} failed.\n{text.strip()[-700:]}")
    return text


def generate(root, content, inputs, progress):
    one, two, buu = (inputs[k] for k in TITLES)
    require(not plain(content / "base"), "The import destination must be empty.")
    progress("Importing Buu’s Fury", 12)
    invoke(root, "wf-extract.exe", [buu, content], "Buu’s Fury import")
    for flag, paths, title, percent in [
        ("one", [one, two], "Legacy I", 38), ("two", [two], "Legacy II", 49),
        ("travel", [two], "Legacy II travel", 60), ("art", [one, two], "Trilogy artwork", 68),
    ]:
        progress("Importing " + title, percent)
        invoke(root, "wf-legacy.exe", ["--campaign-" + flag, *paths, content], title)
    progress("Checking conversations and field notes", 75)
    layer = content / "legacy-one"
    notes = r2_readings.inspect(one, layer)
    r2_readings.validate(notes)
    with (layer / "field-notes.json").open("xb") as stream:
        stream.write(notes)
    r3_dialogue.inspect(one, layer, install=True)


def enabled_mods(data, content):
    mods = content / "mods"
    if not plain(mods):
        return []
    require(mods.is_dir(), "Expected a folder at content/mods.")
    settings = data / "settings.json"
    disabled = []
    if plain(settings):
        try:
            prefs = json.loads(settings.read_bytes())
        except (UnicodeError, ValueError) as exc:
            raise Invalid("Check userdata/settings.json before upgrading Classic mods.") from exc
        disabled = prefs.get("disabled_mods", []) if isinstance(prefs, dict) else None
        require(isinstance(disabled, list) and all(isinstance(n, str) for n in disabled),
                "Check disabled_mods in userdata/settings.json.")
    return sorted((p for p in mods.iterdir() if p.name not in disabled and plain(p) and p.is_dir()),
                  key=lambda path: path.name)


def inspect_slots(title, report):
    for name in ("slot1.sav", "slot2.sav", "slot3.sav", "options.sav"):
        rows = [line for line in report.splitlines() if line.startswith(name + ": ")]
        require(len(rows) == 1, f"Incomplete {title} save report. Check the player version.")
        state = rows[0].split(": ", 1)[1]
        if state not in ("missing", "valid") and not state.startswith("valid play_frames="):
            raise Invalid(f"{title} cannot load an existing save.\n{rows[0]}\n"
                          "Check your overrides and use the save recovery guide before switching content.")


def verify(root, content, scratch, progress):
    require(plain(content), "Choose the three games to install Trilogy.")
    for name, revision in LAYERS.items():
        info = manifest(content / name)
        if revision:
            require(info.get("revision") == revision, f"Reimport {name}. Expected revision {revision}.")
    for name, reader in (("field-notes.json", r2_readings), ("dialogue.json", r3_dialogue)):
        path = content / "legacy-one" / name
        require(plain(path), f"Missing {name}. Reimport the three games.")
        reader.validate(path.read_bytes())
    for name in ("dialogue-index.json", "dialogue-ending.json"):
        require(plain(content / "legacy-one" / name), f"Missing {name}. Reimport the three games.")
    require(not plain(content / ".base-swap-previous"), "Finish the interrupted Classic import first.")
    common = ["--headless", "--content", content]
    for title, keys, mode, percent in [("Classic", CLASSIC, [], 81),
                                       ("Trilogy", TRILOGY, ["--campaign", "legacy-one"], 90)]:
        progress("Starting " + title + " in a temporary profile", percent)
        log = invoke(root, "buus-fury.exe", [*common, "--data", scratch, "--no-mods", *mode,
                     "--launcher-keys", keys, "--frames", "180"], title)
        require("180 steps (" in log, f"{title} could not enter gameplay.")
        # The native report decodes slots without opening a writable session.
        report = invoke(root, "buus-fury.exe", [*common, "--data", root / "userdata", *mode, "--save-report"],
                        title + " save inspection")
        inspect_slots(title, report)
    active = enabled_mods(root / "userdata", content)
    if active:
        progress("Checking enabled Classic mods", 97)
        invoke(root, "buus-fury.exe", [*common, "--data", scratch, "--modcheck", *active], "Classic mod check")


def execute(root, action, files=(), progress=lambda *_: None):
    data = root / "userdata"
    inputs = identify(files) if action == "install" else None
    with exclusive(data):
        message = recover(data)
        if action == "recover":
            return message or "No interrupted installation found."
        live = data / "content"
        with tempfile.TemporaryDirectory(dir=data, prefix=".trilogy-stage-", ignore_cleanup_errors=True) as folder:
            work = Path(folder)
            if action == "install":
                progress("Preserving existing mods and overrides", 5)
                ready = work / "content"
                ready.mkdir()
                preserve(live, ready)
                generate(root, ready, inputs, progress)
            elif action == "restore":
                backups = data / "pack-backups"
                require(plain(backups) and backups.is_dir(), "No previous installation found.")
                choices = sorted((p for p in backups.iterdir() if p.name.replace("-", "").isdigit()
                                  and len(p.name) == 22 and p.is_dir()), reverse=True)
                require(choices, "No previous installation found.")
                ready = choices[0]
            else:
                require(action == "check", "Unknown setup action.")
                ready = live
            verify(root, ready, work / "preview", progress)
            if action == "check":
                return "Classic and Trilogy opened successfully. Save checks passed."
            progress("Activating verified content", 99)
            backup = activate(data, ready)
            return "Ready to play." + (f" Previous content saved in userdata/pack-backups/{backup}." if backup else "")
