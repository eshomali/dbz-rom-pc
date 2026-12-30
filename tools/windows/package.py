"""Make an offline Windows candidate from a tested build. No content tree is an input."""
import argparse
import hashlib
from importlib.metadata import distribution
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[2]
PLAYER = ("Play Buu's Fury.exe", "Play Trilogy.exe", "bin/buus-fury.exe", "bin/wf-extract.exe", "bin/wf-legacy.exe")
SETUP = "Trilogy Setup.exe"
NOTICES = ("LICENSE.txt", "licenses/Python.txt", "licenses/Tk.txt", "licenses/PyInstaller.txt")
FILES = (*PLAYER, SETUP, *NOTICES, "START HERE.txt")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def assemble(dest, files):
    if set(files) != set(FILES):
        raise ValueError("Package must contain exactly the approved programs, notices and player guide.")
    dest.mkdir()
    for name, source in files.items():
        if not source.is_file() or source.is_symlink():
            raise ValueError(f"Missing or linked package input: {name}")
        target = dest / name
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(source, target)
    record = {name: digest(dest / name) for name in sorted(FILES)}
    (dest / "SHA256.json").write_text(json.dumps(record, indent=2) + "\n", encoding="ascii")
    return record


def archive(dest, target, record):
    # Only read the named files, even when the candidate has already been played.
    if set(record) != set(FILES):
        raise ValueError("Unexpected package manifest")
    with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED) as z:
        for name in (*FILES, "SHA256.json"):
            z.write(dest / name, name)
    with zipfile.ZipFile(target) as z:
        if set(z.namelist()) != {*FILES, "SHA256.json"} or json.loads(z.read("SHA256.json")) != record:
            raise ValueError("Archive manifest mismatch")
        for name, expected in record.items():
            if hashlib.sha256(z.read(name)).hexdigest() != expected:
                raise ValueError(f"Archive mismatch: {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", help="New local folder name under dist")
    args = parser.parse_args()
    if not args.name or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_. " for c in args.name) or args.name.strip(" .") != args.name:
        parser.error("Use a plain folder name")
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    dest = dist / args.name
    target = dist / (args.name + ".zip")
    if dest.exists() or target.exists():
        parser.error("Choose a new name. Existing installations are never replaced.")
    checks = ROOT / "checks"
    checks.mkdir(exist_ok=True)
    base = Path(sys.base_prefix)
    tools = distribution("pyinstaller")
    license_path = next(f for f in tools.files if str(f).endswith("/licenses/COPYING.txt"))
    with tempfile.TemporaryDirectory(dir=checks, prefix="package-") as folder:
        work = Path(folder)
        env = dict(os.environ, TEMP=folder, TMP=folder, PYINSTALLER_CONFIG_DIR=folder)
        subprocess.run([sys.executable, "-I", "-m", "PyInstaller", "--onefile", "--windowed", "--noupx",
                        "--name", Path(SETUP).stem, "--paths", ROOT, "--distpath", work / "build",
                        "--workpath", work / "work", "--specpath", work, ROOT / "tools/windows/app.py"],
                       cwd=work, env=env, check=True)
        files = {n: ROOT / n for n in PLAYER}
        files.update({SETUP: work / "build" / SETUP, "START HERE.txt": ROOT / "tools/windows/guide.txt",
                      "LICENSE.txt": ROOT / "engine/LICENSE", "licenses/Python.txt": base / "LICENSE.txt",
                      "licenses/Tk.txt": base / "tcl/tk8.6/license.terms",
                      "licenses/PyInstaller.txt": tools.locate_file(license_path)})
        candidate = work / "ready"
        record = assemble(candidate, files)
        package = work / "candidate.zip"
        archive(candidate, package, record)
        candidate.rename(dest)
        package.rename(target)
    print(dest)
    print("Player", record["bin/buus-fury.exe"])
    print("ZIP", digest(target))


if __name__ == "__main__":
    main()
