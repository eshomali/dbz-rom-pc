"""Private, silent clips and contact sheets from Windows gameplay, no staged poses."""
from datetime import datetime
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from campaign import CONTINUE, QUICK, ROOT, check, run
from legacy_one import ARGS

STEP = 3
FPS = 60 // STEP


def media(output, shots, ffmpeg):
    # The engine writes the unscaled 240 by 160 framebuffer, including the HUD.
    # Number the input in display order. Keep only the finished diagnostic media.
    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        for i, shot in enumerate(shots):
            shutil.copyfile(shot, Path(folder) / f"{i:04}.png")
        args = [ffmpeg, "-nostdin", "-loglevel", "error", "-framerate", str(FPS),
                "-i", str(Path(folder) / "%04d.png"), "-an"]
        for scale in (1, 2):
            subprocess.run([*args, "-vf", f"scale=iw*{scale}:ih*{scale}:flags=neighbor",
                            "-pix_fmt", "yuv444p", "-c:v", "libx264", "-crf", "0", "-preset", "veryfast",
                            str(output.with_name(f"{output.name}-{scale}x.mp4"))], check=True)
        sample = "+".join(f"eq(n\\,{round(i * (len(shots) - 1) / 7)})" for i in range(8))
        subprocess.run([*args, "-vf", f"select={sample},tile=4x2",
                        "-frames:v", "1", str(output.with_suffix(".png"))], check=True)


def capture(output, fixture, name, frames, targets, ffmpeg):
    script = fixture / name
    profile = output / script.stem
    if name == "second.txt":
        slot = Path("saves/legacy-one/slot1.sav")
        (profile / slot).parent.mkdir(parents=True)
        shutil.copyfile(fixture / slot, profile / slot)
    launcher = CONTINUE if name == "second.txt" else QUICK
    with tempfile.TemporaryDirectory(dir=output) as folder:
        run(profile, *ARGS, "--launcher-keys", launcher, "--input-file", script,
            "--frames", str(frames), "--size", "480x320", "--dump", folder, "--dump-every", str(STEP))
        with (Path(folder) / "state.jsonl").open(encoding="utf8") as stream:
            states = [json.loads(row) for row in stream]
        for key, title in targets.items():
            seen = [i for i, state in enumerate(states) if any(e["ty"] == key for e in state["enemies"])]
            check(len(seen) >= 8, f"Missing fight {key}. Check the fixture and capture window.")
            section = states[max(0, seen[0] - FPS):seen[-1] + FPS + 1]
            shots = [Path(folder) / f"f{state['dump']:06}.png" for state in section]
            media(output / title, shots, ffmpeg)
            print(title, section[0]["dump"], section[-1]["dump"], len(shots), flush=True)


def main(first, second):
    ffmpeg = shutil.which("ffmpeg")
    check(ffmpeg, "Install FFmpeg with libx264 for the optional private clips")
    fixtures = [Path(p).resolve(strict=True) for p in (first, second)]
    check(all(p.is_relative_to(ROOT / "checks") for p in fixtures), "Use test fixtures under checks")
    output = ROOT / "checks/r4" / datetime.now().strftime("motion-%Y%m%d-%H%M%S-%f")
    output.mkdir(parents=True)
    print(output, flush=True)
    capture(output, fixtures[0], "buttons.txt", 19020,
            {513: "raditz", 523: "bubbles", 524: "mallet"}, ffmpeg)
    capture(output, fixtures[1], "second.txt", 16500,
            {584: "mentor", 589: "landing", 596: "convoy", 656: "nest"}, ffmpeg)
    shutil.copyfile(ROOT / "tools/r4_motion.html", output / "index.html")


if __name__ == "__main__":
    main(*sys.argv[1:])
