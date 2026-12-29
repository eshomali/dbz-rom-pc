"""Opt-in upgrade of three omitted item icons. Use the stock Windows extractor locally."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import stat
import subprocess
from tempfile import TemporaryDirectory, mkdtemp

from tools.inventory.rom import Invalid, read_image, require

ROOT = Path(__file__).resolve().parents[1]
CHECKS = ROOT / "checks"
SIZES = {9: (32, 16), 35: (16, 8), 36: (16, 8)}
NEW = tuple(f"icons/supply/{item:03}.png" for item in SIZES)
INDEX = "icons/index.json"
SHEET = "effects/field_items/sheet.png"
META = "effects/field_items/effect.json"
CHANGED = (INDEX, SHEET, META, "files.json", "pack.json")
# SHA-256 of sorted path, zero byte and SHA-256(file) for each base file.
# Original and later stock US imports differ only in the exhibit scripts.
VANILLA = {
    "4329d5a281d8042b723115aa6b5786990e056c738376000dd44b71d9d700a1f2":
        "299c39a1f95eff94a3b30c9295e2807ea0eaee5ee5490870c752f1c02822188f",
    "c53ff707507facba0293f6c7e2710714f7a92851526078dd61ee7140da654280":
        "0cd9d812ef06271a6d8c801a7012cd004d4c0a19bbb7a68e23f4a2c7d19b11ec",
}


def fingerprint(files):
    digest = sha256()
    for path in sorted(files):
        digest.update(path.encode("utf8") + b"\0" + files[path])
    return digest.hexdigest()


def safe(path):
    try:
        status = path.lstat()
    except FileNotFoundError:
        return
    redirected = stat.S_ISLNK(status.st_mode) or (getattr(status, "st_file_attributes", 0)
                                                & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    require(not redirected, "redirected path refused")


def target(path):
    base = Path(os.path.abspath(path))
    require(base == ROOT / "userdata/content/base" or
            (base.is_relative_to(CHECKS) and base.parts[-2:] == ("content", "base")),
            "choose the installed base or a private checks/.../content/base copy")
    for folder in (base, *base.parents):
        if folder == ROOT:
            break
        safe(folder)
    require(base.is_dir() and base.resolve() == base, "base folder missing or redirected")
    return base


def inventory(base):
    def fail(error):
        raise error

    files = {}
    for folder, dirs, names in os.walk(base, followlinks=False, onerror=fail):
        for name in dirs:
            safe(Path(folder) / name)
        for name in names:
            path = Path(folder) / name
            safe(path)
            files[path.relative_to(base).as_posix()] = sha256(path.read_bytes()).digest()
    return files


def rendered(data):
    try:
        from PIL import Image
    except ImportError as error:
        raise Invalid("install Pillow to verify item images") from error
    with Image.open(BytesIO(data)) as im:
        return im.convert("RGBA")


def frame(atlas, record):
    x, y = record["x"], record["y"]
    return atlas.crop((x, y, x + record["w"], y + record["h"]))


def check_images(base, fresh):
    """Compare all item images and field cells even if the sheet has been repacked."""
    def menu(folder):
        return {(r["kind"], r["index"]): r for r in json.loads((folder / INDEX).read_bytes())
                if r["kind"] in ("supply", "equipment")}

    old, current = menu(base), menu(fresh)
    require(len(old) == 242 and set(current) == set(old) | {("supply", n) for n in SIZES},
            "use the updated wf-extract build with all 245 icons")
    a, b = (rendered((folder / SHEET).read_bytes()) for folder in (base, fresh))
    before, after = (json.loads((folder / META).read_bytes())["frames"] for folder in (base, fresh))
    for key, row in current.items():
        kind, index = key
        k = index + (100 if kind == "equipment" else 0)
        prior, field = frame(a, before[k]), frame(b, after[k])
        path = f"icons/{kind}/{index:03}.png"
        require(row["png"] == path, "unexpected icon path")
        if key in old:
            require(old[key] == row and prior == field, "existing placement or field image changed")
            require((base / path).read_bytes() == (fresh / path).read_bytes(), "existing icon changed")
        else:
            image = rendered((fresh / path).read_bytes())
            require(prior.getbbox() is None and image.getbbox() and image.size == SIZES[index]
                    and image == field and len(row["sub_box"]) == 4, "invalid replacement image")


def pretty(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf8")


def replacements(base, fresh):
    check_images(base, fresh)
    files = json.loads((base / "files.json").read_bytes())
    pack = json.loads((base / "pack.json").read_bytes())
    generated = json.loads((fresh / "pack.json").read_bytes())
    require(pack["source_rom"] == generated["source_rom"] and pack["generated_by"] == generated["generated_by"],
            "different extractor or image")
    require(pack["files_per_category"]["items"] == 330 and generated["files_per_category"]["items"] == 333,
            "unexpected item count")
    pack["files_per_category"]["items"] = 333
    changes = {p: (fresh / p).read_bytes() for p in (*NEW, INDEX, SHEET, META)}
    changes["pack.json"] = pretty(pack)
    changes["files.json"] = pretty(sorted(files + list(NEW)))
    return changes


def publish(base, writes, original, expected, workspace):
    """Keep durable originals and restore the previous state on any failed write or verification."""
    saved = {name: (base / name).read_bytes() if name in original else None for name in writes}
    for name, data in saved.items():
        if data is not None:
            require(sha256(data).digest() == original[name], "base changed during verification")
    backup = Path(mkdtemp(prefix="icon-backup-", dir=CHECKS))
    for name, data in saved.items():
        if data is not None:
            path = backup / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            require(path.read_bytes() == data, "backup readback failed")
    (backup / "repair.json").write_bytes(pretty(dict(before=fingerprint(original), after=expected)))
    print(f"Backup {backup.relative_to(ROOT)}", flush=True)
    done = []
    try:
        for n, (name, data) in enumerate(writes.items()):
            target_path = base / name
            safe(target_path)
            prior = saved[name]
            if prior is not None:
                require(target_path.read_bytes() == prior, "file changed before replacement")
            stage = workspace / f"pending-{n}"
            if data is None:
                target_path.rename(stage)
            else:
                stage.write_bytes(data)
                if prior is None:
                    require(not target_path.exists(), "existing icon would be overwritten")
                    stage.rename(target_path)
                else:
                    stage.replace(target_path)
            done.append(name)
        require(fingerprint(inventory(base)) == expected, "post-repair verification failed")
    except BaseException:
        for name in reversed(done):
            dest = base / name
            if saved[name] is None:
                dest.unlink()
            else:
                original_file = workspace / "original"
                original_file.write_bytes(saved[name])
                original_file.replace(dest)
        raise


def repair(path, image, extractor, apply=False, restore=None):
    base = target(path)
    game, digest, _ = read_image(image)
    require(game == "buu", "expected the supported US Buu's Fury image")
    files = inventory(base)
    before = fingerprint(files)
    require(before in VANILLA or before in VANILLA.values(), "base differs from verified stock imports")
    pack = json.loads((base / "pack.json").read_bytes())
    require(pack["source_rom"]["sha1"] == digest, "image does not match the installed pack")
    if restore is None and before in VANILLA.values():
        print("All three icons are already installed. No changes.")
        return
    safe(CHECKS)
    CHECKS.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=CHECKS, prefix="verify-icons-") as work:
        workspace = Path(work)
        if restore is None:
            require(extractor.resolve() in (ROOT / "bin/wf-extract.exe", ROOT / ".cache/target/release/wf-extract.exe")
                    and extractor.is_file(), "build and use this checkout's updated wf-extract first")
            subprocess.run([str(extractor.resolve()), str(image.resolve()), str(workspace), "--only", "items,effects"],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            writes = replacements(base, workspace / "base")
            expected = VANILLA[before]
            print("Verified 242 existing menu icons and field frames. Three new images match the source.")
        else:
            safe(restore)
            backup = restore.resolve()
            require(backup.parent == CHECKS and backup.name.startswith("icon-backup-"), "unexpected backup path")
            require(set(inventory(backup)) == {*CHANGED, "repair.json"}, "unexpected backup files")
            manifest = json.loads((backup / "repair.json").read_bytes())
            expected = manifest["before"]
            require(expected in VANILLA and VANILLA[expected] == before == manifest["after"],
                    "backup does not match this repaired installation")
            writes = {p: (backup / p).read_bytes() for p in CHANGED}
            writes.update(dict.fromkeys(NEW))
        proposed = files.copy()
        for name, data in writes.items():
            if data is None:
                proposed.pop(name)
            else:
                proposed[name] = sha256(data).digest()
        require(fingerprint(proposed) == expected, "candidate differs from verified stock output")
        if apply:
            publish(base, writes, files, expected, workspace)
            print("Restored original icons and manifests." if restore else "Repaired 3 icons and 5 index or sheet files.")
        else:
            print("Dry run passed. No installation changes. Add --apply to write.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--base", type=Path, default=ROOT / "userdata/content/base")
    parser.add_argument("--extractor", type=Path, default=ROOT / "bin/wf-extract.exe")
    parser.add_argument("--apply", action="store_true", help="Write changes after all checks")
    parser.add_argument("--restore", type=Path, help="Undo a verified repair from its backup")
    args = parser.parse_args()
    try:
        repair(args.base, args.image, args.extractor, args.apply, args.restore)
    except subprocess.CalledProcessError as error:
        parser.error(f"wf-extract exited with status {error.returncode}")
    except (Invalid, OSError, KeyError, json.JSONDecodeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
