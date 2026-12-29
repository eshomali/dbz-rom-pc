"""Run the native input-only Story observer with private, isolated saves."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

from campaign import ROOT, check

KEYS = "ABESRLUDrl"


def commands(buttons):
    for token in buttons.split(","):
        match = re.fullmatch(r"(N|[ABESRLUDrl]+)([0-9]*)", token)
        if not match:
            raise ValueError(f"Invalid control {token}")
        key, count = match.groups()
        duration = int(count or 1)
        if not 1 <= duration <= 100_000 or len(set(key)) != len(key):
            raise ValueError(f"Invalid input {token}")
        yield sum(1 << i for i, c in enumerate(KEYS) if c in key), duration


def test_binary():
    tests = list((ROOT / ".cache/target/release").rglob("buus_fury-*.exe"))
    check(tests, "Run Build-Windows.ps1 -Test first")
    return max(tests, key=lambda p: p.stat().st_mtime_ns)


class Trace:
    def __init__(self, directory, start=None, binary=None, *, new_campaign=False):
        check(directory.resolve().is_relative_to((ROOT / "checks").resolve()), "Use a private checks folder")
        self.directory = directory
        directory.mkdir(parents=True)
        env = {k: v for k, v in os.environ.items()
               if k not in ("WF_CLASSIC", "WF_ROM", "WF_WINDOW")}
        env["WF_REPLAY_DIR"] = str(directory.resolve())
        if new_campaign:
            check(not start, "A new campaign cannot also load a save")
            env["WF_R4_PIXELS"] = "1"
        elif start:
            shutil.copyfile(start, directory / "start.sav")
        else:
            env["WF_CLASSIC"] = "1"
        self.child = subprocess.Popen(
            [Path(binary or test_binary()).resolve(), "--ignored", "--exact", "replay_test::trace_story",
             "--nocapture", "--test-threads=1"], cwd=directory.resolve(), env=env,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace")
        self.buttons = []
        try:
            self.state = self.receive()
        except BaseException:
            self.child.kill()
            self.child.wait()
            self.child.stdin.close()
            self.child.stdout.close()
            raise

    def receive(self):
        log = []
        for line in self.child.stdout:
            if "R1 {" in line:
                return json.loads(line.partition("R1 ")[2])
            log.append(line)
        raise RuntimeError("Trace stopped in " + str(self.directory) + "\n" + "".join(log[-15:]))

    def send(self, value):
        self.child.stdin.write(value + "\n")
        self.child.stdin.flush()
        self.state = self.receive()
        return self.state

    def play(self, buttons):
        message = " ".join(f"{key},{n}" for key, n in commands(buttons))
        self.buttons.append(buttons)
        return self.send(message)

    def rows(self):
        with (self.directory / "trace.jsonl").open("rb") as stream:
            for line in stream:
                yield json.loads(line)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        (self.directory / "buttons.txt").write_text(",".join(self.buttons), encoding="ascii")
        self.child.stdin.close()
        try:
            code = self.child.wait(timeout=15)
        except subprocess.TimeoutExpired:
            self.child.kill()
            self.child.wait()
            raise
        finally:
            self.child.stdout.close()
        if not exc_type:
            check(code == 0, f"Trace failed in {self.directory}")
