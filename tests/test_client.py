"""The client: MCM buttons and hotkeys send requests and show the server's answer."""

import json

import pytest

from conftest import HOST, ROOT, SORCERER, WARLOCK, lua_list

BLUEPRINT = ROOT / "mod" / "Mods" / "HotbarSorter" / "MCM_blueprint.json"

FAKE_MCM = r"""
BUTTONS, HOTKEYS, FEEDBACK, NOTIFIED = {}, {}, {}, {}
MCM = {
    EventButton = {
        RegisterCallback = function(id, f) BUTTONS[id] = f end,
        ShowFeedback = function(id, message, kind) FEEDBACK[#FEEDBACK + 1] = id .. "|" .. kind .. "|" .. message end,
    },
    Keybinding = { SetCallback = function(id, f) HOTKEYS[id] = f end },
}
local function notify(kind)
    return function(id, title, message, options)
        NOTIFIED[#NOTIFIED + 1] = kind .. "|" .. title .. "|" .. message .. "|" .. tostring(options.duration)
    end
end
NotificationManager = { ShowSuccess = notify("success"), ShowWarning = notify("warning") }
"""


def settings():
    data = json.loads(BLUEPRINT.read_text(encoding="utf-8"))
    return [s for tab in data["Tabs"] for section in tab["Sections"] for s in section["Settings"]]


@pytest.fixture
def client(mod, hotbar):
    mod.character(HOST, hotbar["Containers"]["DefaultBarContainer"], classes=(SORCERER, WARLOCK), control=True)
    mod.g.HOST_CHARACTER = HOST
    mod.require("Server/Init.lua")
    mod.lua.execute(FAKE_MCM)
    mod.require("Client/Init.lua")
    return mod


def test_every_button_and_hotkey_is_registered(client):
    assert set(client.g.BUTTONS.keys()) == {"sort_current", "sort_all", "undo_sort"}
    assert set(client.g.HOTKEYS.keys()) == {"sort_current_hotkey", "sort_all_hotkey", "undo_sort_hotkey"}


def test_button_shows_progress_then_the_answer(client):
    client.g.BUTTONS["sort_current"]()
    assert lua_list(client.g.FEEDBACK) == ["sort_current|info|Sorting...", "sort_current|success|Sorted Tav."]


def test_hotkey_sorts_and_shows_a_notification(client):
    client.g.HOTKEYS["sort_current_hotkey"](None)
    assert lua_list(client.g.NOTIFIED) == ["success|Hotbar Sorter|Sorted Tav.|4"]
    client.g.HOTKEYS["undo_sort_hotkey"](None)
    client.g.HOTKEYS["undo_sort_hotkey"](None)
    assert lua_list(client.g.NOTIFIED)[1:] == [
        "success|Hotbar Sorter|Restored 1 character.|4",
        "warning|Hotbar Sorter|Nothing to undo in this session.|4",
    ]


def test_hotkeys_are_unbound_by_default():
    hotkeys = [s for s in settings() if s["Type"] == "keybinding_v2"]
    assert len(hotkeys) == 3
    for hotkey in hotkeys:
        assert hotkey["Default"]["Keyboard"] == {"Key": "", "ModifierKeys": []}
        assert hotkey["Options"]["ShouldTriggerOnKeyDown"] is True
        assert hotkey["Options"]["ShouldTriggerOnRepeat"] is False


def test_without_mcm_the_client_points_to_the_console(mod):
    mod.require("Client/Init.lua")
    assert "Use the console: !hbsort" in mod.printed()[-1]


def sections_with_only_hotkeys(blueprint: dict) -> list[str]:
    """MCM draws every section header but skips keybinding_v2 settings, which live on its hotkeys page."""
    return [
        section["SectionId"]
        for tab in blueprint["Tabs"]
        for section in tab["Sections"]
        if all(s["Type"] == "keybinding_v2" for s in section["Settings"])
    ]


def test_no_section_shows_up_empty_on_the_mod_page():
    assert sections_with_only_hotkeys(json.loads(BLUEPRINT.read_text(encoding="utf-8"))) == []
