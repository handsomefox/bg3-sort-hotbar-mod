"""Regenerates tests/fixtures from game data extracted into ref/ (see AGENTS.md).

Writes:
  tests/fixtures/stats.json    resolved stats for the spells, passives and items the tests use
  tests/fixtures/loca.json     English text for those stats' display names
  tests/fixtures/classes.json  every class and subclass description: Name and ParentGuid
  tests/fixtures/hotbar.json   the keyboard and controller bars of a hotbar dump, trimmed (only with --dump)

Usage: uv run python tools/fixtures.py [--dump <HotbarContainer dump as JSON>]

Without --dump, the committed hotbar.json stays and only its spell and passive names are read.
"""

from __future__ import annotations

import argparse
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import lslib

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / "ref" / "game"
OUT = ROOT / "tests" / "fixtures"

# Stats folders in the game's load order; later definitions win.
STAT_DIRS = ["Shared", "Gustav", "GustavX"]

LIST_FIELDS = {"SpellFlags", "WeaponTypes", "Properties"}
INT_FIELDS = {"Level"}
EXPORT_FIELDS = {
    "SpellData": [
        "SpellType",
        "Level",
        "SpellSchool",
        "SpellFlags",
        "UseCosts",
        "VerbalIntent",
        "WeaponTypes",
        "Cooldown",
        "DisplayName",
    ],
    "PassiveData": ["Properties", "ToggleGroup", "DisplayName"],
    "Object": ["ItemUseType", "ObjectCategory", "DisplayName"],
}

# Spells, passives and items used by the tests beyond those in the hotbar dump.
EXTRA = [
    # Attacks and weapon actions
    "Target_OffhandAttack",
    "Projectile_OffhandAttack",
    "Target_UnarmedAttack",
    # Monk
    "Target_FlurryOfBlows",
    "Shout_PatientDefense",
    "Shout_Dash_StepOfTheWind",
    "Target_StunningStrike",
    # Paladin
    "Target_Smite_Divine",
    "Target_LayOnHands",
    "Shout_DivineSense",
    "Target_Bless",
    "Target_CureWounds",
    # Fighter (Battle Master)
    "Shout_ActionSurge",
    "Shout_SecondWind",
    "Target_TripAttack",
    "Target_MenacingAttack",
    # Bard
    "Target_BardicInspiration",
    "Target_ViciousMockery",
    "Target_HealingWord",
    "Zone_Thunderwave",
    # Barbarian and Druid
    "Shout_Rage",
    "Shout_WildShape",
    "Shout_Shillelagh",
    # Rogue
    "Shout_Dash_CunningAction",
    "Shout_Disengage_CunningAction",
    "Shout_Hide_BonusAction",
    # Wizard and cleric spells
    "Projectile_Fireball",
    "Target_MistyStep",
    "Projectile_GuidingBolt",
    "Shout_HealingWord_Mass",
    # Illithid
    "Target_TAD_MindSanctuary",
    # Passives
    "NonLethal",
    "Metamagic_Quickened",
    "Sharpshooter_AllIn",
    # Items
    "OBJ_Potion_Healing",
    "OBJ_Potion_Healing_Superior",
    "OBJ_Potion_Of_Speed",
    "ALCH_Solution_Elixir_Bloodlust",
    "ALCH_Solution_Oil_Frost",
    "ALCH_Solution_Grenade_Web",
    "OBJ_Scroll_Fireball",
    "OBJ_Scroll_MagicMissile",
    "OBJ_ArrowOfFire",
    "CONS_DRINK_Water_Bottle",
]

ENTRY = re.compile(r'^new entry "([^"]+)"')
TYPE = re.compile(r'^type "([^"]+)"')
USING = re.compile(r'^using "([^"]+)"')
DATA = re.compile(r'^data "([^"]+)" "(.*)"$')


class Stats:
    """Stats text files with "using" inheritance resolved like the game does."""

    def __init__(self, root: Path):
        self.defs: dict[str, list[dict[str, Any]]] = {}
        for folder in STAT_DIRS:
            for path in sorted((root / folder).glob("*.txt")):
                self._read(path)

    def _read(self, path: Path) -> None:
        current: dict[str, Any] | None = None
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if m := ENTRY.match(line):
                current = {"using": None, "type": None, "data": {}}
                self.defs.setdefault(m.group(1), []).append(current)
            elif current is None:
                continue
            elif m := TYPE.match(line):
                current["type"] = m.group(1)
            elif m := USING.match(line):
                current["using"] = m.group(1)
            elif m := DATA.match(line):
                current["data"][m.group(1)] = m.group(2)

    def resolve(self, name: str, version: int | None = None, depth: int = 0) -> dict | None:
        versions = self.defs.get(name)
        if not versions or depth > 50:
            return None
        if version is None:
            version = len(versions) - 1
        if version < 0:
            return None
        raw = versions[version]
        base: dict = {}
        if raw["using"] == name:
            base = self.resolve(name, version - 1, depth + 1) or {}
        elif raw["using"]:
            base = self.resolve(raw["using"], None, depth + 1) or {}
        merged = {**base, **raw["data"]}
        merged["_type"] = raw["type"] or base.get("_type")
        return merged


def convert(field: str, value: str):
    if field in LIST_FIELDS:
        return [v for v in (s.strip() for s in value.split(";")) if v]
    if field in INT_FIELDS:
        return int(value or 0)
    if field == "DisplayName":
        return value.split(";")[0]
    return value


def load_classes() -> dict[str, dict]:
    classes = {}
    for path in sorted((REF / "progressions").glob("*/*ClassDescriptions.lsx")):
        for node in ET.parse(path).iter("node"):
            if node.get("id") != "ClassDescription":
                continue
            attrs = {a.get("id"): a.get("value") for a in node.findall("attribute")}
            classes[attrs["UUID"]] = {"Name": attrs.get("Name"), "ParentGuid": attrs.get("ParentGuid")}
    return dict(sorted(classes.items()))


def trim_dump(dump: dict) -> dict:
    bars = []
    items: dict[str, str] = {}
    for bar in dump["Containers"]["DefaultBarContainer"]:
        elements = []
        for el in bar["Elements"]:
            # Entity handles come from one save. Keep only which slots hold the same item.
            item = el.get("Item")
            if item is not None:
                item = items.setdefault(str(item), f"item-{len(items) + 1}")
            spell = el.get("SpellId") or {}
            elements.append(
                {
                    "Slot": el["Slot"],
                    "Passive": el.get("Passive") or "",
                    "Item": item,
                    "SpellId": {
                        "Prototype": spell.get("Prototype") or "",
                        "SourceType": spell.get("SourceType") or "",
                        "ProgressionSource": spell.get("ProgressionSource") or "",
                    },
                }
            )
        bars.append(
            {
                "Index": bar["Index"],
                "Controller": bar["Controller"],
                "Width": bar["Width"],
                "Height": bar["Height"],
                "Elements": elements,
            }
        )
    return {"ActiveContainer": dump["ActiveContainer"], "Containers": {"DefaultBarContainer": bars}}


def write(name: str, data) -> None:
    path = OUT / name
    path.write_text(json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {path.relative_to(ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dump", type=Path, help="a HotbarContainer dump to replace tests/fixtures/hotbar.json")
    args = parser.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    if args.dump:
        hotbar = trim_dump(json.loads(args.dump.read_text(encoding="utf-8")))
    else:
        hotbar = json.loads((OUT / "hotbar.json").read_text(encoding="utf-8"))
    names = set(EXTRA)
    for bar in hotbar["Containers"]["DefaultBarContainer"]:
        for el in bar["Elements"]:
            names.add(el["SpellId"]["Prototype"])
            names.add(el["Passive"])
    names.discard("")

    stats = Stats(REF / "stats")
    exported = {}
    for name in sorted(names):
        resolved = stats.resolve(name)
        if resolved is None:
            raise SystemExit(f"error: no stats entry named {name}")
        fields = EXPORT_FIELDS.get(resolved["_type"], [])
        exported[name] = {"ModifierList": resolved["_type"]} | {
            f: convert(f, resolved[f]) for f in fields if f in resolved
        }

    handles = {entry["DisplayName"] for entry in exported.values() if entry.get("DisplayName")}
    loca_all = lslib.read_loca(REF / "loca" / "english.loca")
    loca = {h: loca_all[h] for h in sorted(handles) if h in loca_all}

    write("stats.json", exported)
    write("loca.json", loca)
    write("classes.json", load_classes())
    if args.dump:
        write("hotbar.json", hotbar)


if __name__ == "__main__":
    main()
