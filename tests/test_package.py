"""Package metadata, version agreement, and the built package."""

import json
import re
import tomllib
import xml.etree.ElementTree as ET

import pytest

import pack
from conftest import ROOT

META = ROOT / "mod" / "Mods" / "HotbarSorter" / "meta.lsx"
MCM_UUID = "755a8a72-407f-4f0d-9a33-274ac0f0b53d"


def module_info():
    return pack.module_info()


def test_version_agrees_everywhere():
    version = pack.version()
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    assert project == version
    headings = re.findall(r"^## (\S+)", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.MULTILINE)
    assert headings and headings[0] == version, "the newest CHANGELOG.md section must name the meta.lsx version"


def test_publish_version_matches_module_version():
    tree = ET.parse(META)
    publish = next(n for n in tree.iter("node") if n.get("id") == "PublishVersion")
    value = next(a.get("value") for a in publish.findall("attribute") if a.get("id") == "Version64")
    assert value == module_info()["Version64"]


def test_version64_encoding():
    assert pack.decode_version(140737488355328) == (0, 1, 0, 0)
    assert pack.decode_version(42080509018243072) == (1, 43, 0, 0)


def test_meta_names_the_mod_and_depends_on_mcm():
    info = module_info()
    assert info["Folder"] == "HotbarSorter"
    assert info["UUID"] == "87a8ad63-bdd8-4698-8ee6-b05cc8ff4540"
    tree = ET.parse(META)
    deps = [
        {a.get("id"): a.get("value") for a in n.findall("attribute")}
        for n in tree.iter("node")
        if n.get("id") == "ModuleShortDesc"
    ]
    assert [d["UUID"] for d in deps] == [MCM_UUID]


def test_script_extender_config_names_the_mod_table():
    config = json.loads((ROOT / "mod/Mods/HotbarSorter/ScriptExtender/Config.json").read_text(encoding="utf-8"))
    assert config["ModTable"] == "HotbarSorter"
    assert "Lua" in config["FeatureFlags"]


@pytest.mark.skipif(not (ROOT / ".tools/lslib/LSLib.dll").is_file(), reason="LSLib not installed")
def test_package_round_trip():
    import lslib

    pak, archive = pack.build()
    packed = lslib.read_package(pak)
    sources = pack.source_files()
    assert set(packed) == set(sources)
    assert all(packed[name] == path.read_bytes() for name, path in sources.items())
    assert archive.name == f"HotbarSorter-v{pack.version()}.zip"
