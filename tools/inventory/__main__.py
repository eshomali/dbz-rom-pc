"""Run with python -B -m tools.inventory from the project root."""

import argparse
import json
from pathlib import Path

from . import baseline, legacy1, legacy2
from .rom import Image, Invalid, read_image, require


def inventory(paths: list[Path], base: Path | None = None):
    # Identify every input before interpreting any tables. Never choose between duplicates.
    images: dict[str, tuple[str, Image]] = {}
    for i, path in enumerate(paths, 1):
        try:
            title, digest, image = read_image(path)
            require(title not in images, "duplicate " + title + " input")
            images[title] = (digest, image)
        except Invalid as exc:
            raise Invalid(f"input {i} - {exc}") from None
    if base is not None:
        require("buu" in images, "--base needs its matching Buu image")

    report = {"schema": 1, "titles": {}}
    for title, (digest, image) in sorted(images.items()):
        records = {"sha1": digest, "code": image.data[0xAC:0xB0].decode("ascii"),
                   "revision": image.byte(0xBC), "reader": 1}
        if title == "legacy1":
            records.update(legacy1.scan(image))
        elif title == "legacy2":
            records.update(legacy2.scan(image))
        elif base is not None:
            records.update(baseline.scan(base, digest))
        else:
            records["coverage"] = "identity only, supply --base to audit the imported pack"
        report["titles"][title] = records
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Count campaign records locally. No content is exported.")
    parser.add_argument("images", nargs="+", type=Path, metavar="IMAGE")
    parser.add_argument("--base", type=Path, help="existing Buu content/base directory")
    args = parser.parse_args(argv)
    try:
        result = inventory(args.images, args.base)
    except Invalid as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
