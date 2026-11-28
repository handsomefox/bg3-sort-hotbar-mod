"""Builds the mod package from mod/ with LSLib and checks it.

Writes dist/HotbarSorter.pak and dist/HotbarSorter-v<version>.zip (the .pak, for mod managers), then
reads the package back and compares every file with its source.

Usage:
  uv run python tools/pack.py             build and verify
  uv run python tools/pack.py --version   print the version from meta.lsx
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import lslib

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "mod"
FOLDER = "HotbarSorter"
META = MOD / "Mods" / FOLDER / "meta.lsx"
DIST = ROOT / "dist"

# Fixed zip timestamps keep the archive reproducible.
ZIP_TIME = (2026, 1, 1, 0, 0, 0)


def decode_version(value: int) -> tuple[int, int, int, int]:
    """Splits a Version64 into (major, minor, revision, build)."""
    return (value >> 55, (value >> 47) & 0xFF, (value >> 31) & 0xFFFF, value & 0x7FFFFFFF)


def module_info() -> dict[str, str]:
    for node in ET.parse(META).iter("node"):
        if node.get("id") == "ModuleInfo":
            return {str(a.get("id")): str(a.get("value")) for a in node.findall("attribute")}
    sys.exit(f"error: {META} has no ModuleInfo")


def version() -> str:
    major, minor, revision, build = decode_version(int(module_info()["Version64"]))
    text = f"{major}.{minor}.{revision}"
    return f"{text}.{build}" if build else text


def source_files() -> dict[str, Path]:
    files = {}
    for path in sorted(MOD.rglob("*")):
        relative = path.relative_to(MOD)
        if path.is_file() and not any(part.startswith(".") for part in relative.parts):
            files[relative.as_posix()] = path
    return files


def build() -> list[Path]:
    info = module_info()
    if info.get("Folder") != FOLDER:
        sys.exit(f"error: meta.lsx Folder is {info.get('Folder')!r}, expected {FOLDER!r}")
    files = source_files()
    DIST.mkdir(exist_ok=True)
    pak = DIST / f"{FOLDER}.pak"

    # LSLib skips any file with a dot-named folder anywhere in its absolute path, so pack a copy.
    with tempfile.TemporaryDirectory(prefix="hotbarsorter-") as temp:
        stage = Path(temp) / "stage"
        for name, path in files.items():
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
        pak.unlink(missing_ok=True)
        lslib.create_package(stage, pak)

    packed = lslib.read_package(pak)
    if set(packed) != set(files):
        sys.exit(f"error: package files differ from mod/: {sorted(set(packed) ^ set(files))}")
    for name, path in files.items():
        if packed[name] != path.read_bytes():
            sys.exit(f"error: {name} differs in the package")

    archive = DIST / f"{FOLDER}-v{version()}.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        entry = zipfile.ZipInfo(pak.name, date_time=ZIP_TIME)
        entry.compress_type = zipfile.ZIP_DEFLATED
        entry.external_attr = 0o644 << 16
        zf.writestr(entry, pak.read_bytes())

    for output in (pak, archive):
        digest = hashlib.sha256(output.read_bytes()).hexdigest()
        print(f"{output.relative_to(ROOT)}  {output.stat().st_size} bytes  sha256 {digest}")
    print(f"packed {len(files)} files, version {version()}")
    return [pak, archive]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", action="store_true", help="print the mod version and exit")
    args = parser.parse_args()
    if args.version:
        print(version())
        return
    build()


if __name__ == "__main__":
    main()
