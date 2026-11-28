"""Settings: defaults, MCM values, and agreement with MCM_blueprint.json."""

import json
import re

from conftest import LUA_ROOT, ROOT

BLUEPRINT = ROOT / "mod" / "Mods" / "HotbarSorter" / "MCM_blueprint.json"


def blueprint_settings():
    data = json.loads(BLUEPRINT.read_text(encoding="utf-8"))
    return {s["Id"]: s for tab in data["Tabs"] for section in tab["Sections"] for s in section["Settings"]}


def options(mod, values):
    settings = mod.require("Shared/Settings.lua")
    return settings.FromGetter(lambda key: values.get(key))


def test_defaults_sort_every_bar_but_custom(mod):
    o = options(mod, {})
    assert o.rows == 0
    assert o.spacing == "columns"
    assert o.multiclass == "level"
    assert o.includeCamp is True
    assert [o.bars[i] for i in range(5)] == [True, True, True, True, False]


def test_mcm_values_map_to_options(mod):
    o = options(
        mod,
        {
            "rows": "3 rows",
            "group_spacing": "Pack groups together",
            "multiclass_spells": "By class, then spell level",
            "include_camp": False,
            "sort_items_bar": False,
            "sort_custom_bar": True,
        },
    )
    assert (o.rows, o.spacing, o.multiclass, o.includeCamp) == (3, "packed", "class", False)
    assert [o.bars[i] for i in range(5)] == [True, True, False, True, True]


def test_unknown_values_fall_back_to_defaults(mod):
    o = options(mod, {"rows": "seven", "group_spacing": 3, "include_camp": "yes"})
    assert (o.rows, o.spacing, o.includeCamp) == (0, "columns", True)


def test_current_uses_defaults_without_mcm(mod):
    settings = mod.require("Shared/Settings.lua")
    assert settings.Current().rows == 0


def test_blueprint_matches_settings(mod):
    settings = mod.require("Shared/Settings.lua")
    defined = blueprint_settings()
    ids = {settings.Id[k] for k in settings.Id}
    assert ids <= defined.keys()

    choice_maps = {
        "rows": settings.RowsChoices,
        "group_spacing": settings.SpacingChoices,
        "multiclass_spells": settings.MulticlassChoices,
    }
    for setting_id, mapping in choice_maps.items():
        choices = defined[setting_id]["Options"]["Choices"]
        assert set(choices) == set(mapping.keys())
        assert defined[setting_id]["Default"] in choices

    # The defaults in the blueprint produce the same options as Settings.Defaults().
    o = options(mod, {k: v.get("Default") for k, v in defined.items()})
    d = settings.Defaults()
    assert (o.rows, o.spacing, o.multiclass, o.includeCamp) == (d.rows, d.spacing, d.multiclass, d.includeCamp)
    assert [o.bars[i] for i in range(5)] == [d.bars[i] for i in range(5)]


def test_client_buttons_and_hotkeys_exist_in_blueprint():
    client = (LUA_ROOT / "Client" / "Init.lua").read_text(encoding="utf-8")
    defined = blueprint_settings()
    buttons = set(re.findall(r'button = "([a-z_]+)"', client))
    hotkeys = set(re.findall(r'hotkey = "([a-z_]+)"', client))
    assert buttons == {k for k, v in defined.items() if v["Type"] == "event_button"}
    assert hotkeys == {k for k, v in defined.items() if v["Type"] == "keybinding_v2"}
