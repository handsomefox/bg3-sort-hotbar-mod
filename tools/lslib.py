"""Loads LSLib (Norbyte/lslib) from .tools/lslib through pythonnet on the .NET 8 runtime.

LSLib's own `divine` command line rejects Linux paths, so the tools call the library directly.
Run `scripts/install-tools.sh lslib` first.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LSLIB_DIR = ROOT / ".tools" / "lslib"

_loaded = False


def load():
    """Loads LSLib once and returns the LSLib.LS module."""
    global _loaded
    if not _loaded:
        dll = LSLIB_DIR / "LSLib.dll"
        if not dll.is_file():
            sys.exit(f"error: {dll} is missing; run scripts/install-tools.sh lslib")
        from pythonnet import load as load_runtime

        load_runtime("coreclr")
        import clr

        sys.path.append(str(LSLIB_DIR))
        clr.AddReference(str(dll))
        _loaded = True
    import LSLib.LS as ls

    return ls


def create_package(source: Path, package: Path) -> None:
    """Packs every file under source into a version 18 (Baldur's Gate 3) package with LZ4."""
    ls = load()
    from LSLib.LS.Enums import PackageVersion

    build = ls.PackageBuildData()
    build.Version = PackageVersion.V18
    build.Compression = ls.CompressionMethod.LZ4
    build.CompressionLevel = ls.LSCompressionLevel.Default
    package.parent.mkdir(parents=True, exist_ok=True)
    ls.Packager().CreatePackage(str(package), str(source), build).Wait()


def read_package(package: Path) -> dict[str, bytes]:
    """Returns the name and contents of every file in a package."""
    ls = load()
    reader = ls.PackageReader()
    pkg = reader.Read(str(package))
    files = {}
    try:
        for info in pkg.Files:
            stream = info.CreateContentReader()
            try:
                data = bytearray()
                import System

                buffer = System.Array.CreateInstance(System.Byte, 65536)
                while True:
                    count = stream.Read(buffer, 0, buffer.Length)
                    if count <= 0:
                        break
                    data.extend(bytes(buffer)[:count])
            finally:
                stream.Dispose()
            files[str(info.Name)] = bytes(data)
    finally:
        pkg.Dispose()
    return files


def read_loca(path: Path) -> dict[str, str]:
    """Returns handle -> text from a .loca or .xml localization file."""
    ls = load()
    resource = ls.LocaUtils.Load(str(path))
    return {str(entry.Key): str(entry.Text) for entry in resource.Entries}
