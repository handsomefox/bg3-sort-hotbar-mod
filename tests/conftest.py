"""Runs the mod's Lua in Lua 5.4 (lupa) with a fake Script Extender and Osiris.

The fake serves real game data from tests/fixtures: stats, English names, class descriptions and a
hotbar dumped from the game. See tools/fixtures.py.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from lupa import lua54

ROOT = Path(__file__).resolve().parent.parent
LUA_ROOT = ROOT / "mod" / "Mods" / "HotbarSorter" / "ScriptExtender" / "Lua"
FIXTURES = Path(__file__).resolve().parent / "fixtures"

SORCERER = "784001e2-c96d-4153-beb6-2adbef5abc92"
WARLOCK = "b4225a4b-4bbe-4d97-9e3c-4719dbd1487c"
HOST = "11111111-1111-1111-1111-111111111111"
HOST_USER = 65537

PRELUDE = r"""
local root, fixtures = ...
FIXTURES = fixtures
local loaded = {}
PRINTED = {}
REPLICATED = {}
ENTITIES = {}
CHANNELS = {}
COMMANDS = {}
OSI_DB = { Players = {}, PartOfTheTeam = {} }
SUMMONS = {}
HOST_CHARACTER = nil

ModuleUUID = "87a8ad63-bdd8-4698-8ee6-b05cc8ff4540"

local function channel(module, name)
    local c = { Module = module, Name = name }
    function c:SetRequestHandler(f) self.requestHandler = f end
    function c:SetHandler(f) self.handler = f end
    function c:RequestToServer(payload, callback)
        callback(self.requestHandler(payload, HOST_USER_PEER))
    end
    CHANNELS[name] = c
    return c
end

Ext = {
    Require = function(path)
        if loaded[path] == nil then
            local chunk = assert(loadfile(root .. "/" .. path))
            loaded[path] = { chunk() }
        end
        return table.unpack(loaded[path])
    end,
    Stats = { Get = function(name) return fixtures.stats[name] end },
    Loca = { GetTranslatedString = function(handle) return fixtures.loca[handle] end },
    StaticData = {
        Get = function(guid, kind)
            if kind == "ClassDescription" then return fixtures.classes[guid] end
            if kind == "Tag" then return fixtures.tags[guid] end
            return nil
        end,
    },
    Utils = { Print = function(text) PRINTED[#PRINTED + 1] = text end },
    Entity = {
        Get = function(id) return ENTITIES[tostring(id)] end,
        GetAllEntitiesWithComponent = function(name)
            local list = {}
            for _, e in pairs(ENTITIES) do
                if e[name] ~= nil then list[#list + 1] = e end
            end
            return list
        end,
    },
    Net = { CreateChannel = channel },
    RegisterConsoleCommand = function(name, f) COMMANDS[name] = f end,
}

local function db(name)
    return { Get = function(self, _) return OSI_DB[name] end }
end

Osi = {
    GetHostCharacter = function() return HOST_CHARACTER end,
    IsSummon = function(guid) return SUMMONS[guid] and 1 or 0 end,
    GetDisplayName = function(_) return nil end,
    DB_Players = db("Players"),
    DB_PartOfTheTeam = db("PartOfTheTeam"),
}
"""


def to_lua(lua, value):
    """Converts JSON-like Python data to Lua tables, with 1-based lists."""
    if isinstance(value, dict):
        table = lua.table()
        for k, v in value.items():
            if v is not None:
                table[k] = to_lua(lua, v)
        return table
    if isinstance(value, list):
        table = lua.table()
        for i, v in enumerate(value, 1):
            table[i] = to_lua(lua, v)
        return table
    return value


def load_fixture(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class Mod:
    """One Lua state with the fake game loaded."""

    def __init__(self):
        self.lua = lua54.LuaRuntime(unpack_returned_tuples=True)
        fixtures = {
            "stats": load_fixture("stats.json"),
            "loca": load_fixture("loca.json"),
            "classes": load_fixture("classes.json"),
            "tags": {},
        }
        self.lua.execute(PRELUDE, str(LUA_ROOT), to_lua(self.lua, fixtures))
        self.g = self.lua.globals()
        self.g.HOST_USER_PEER = HOST_USER

    def require(self, path: str):
        return self.g.Ext.Require(path)

    def table(self, value):
        return to_lua(self.lua, value)

    def character(
        self,
        uuid: str,
        bars: list[dict],
        classes: tuple[str, ...] = (),
        name: str = "Tav",
        user: int | None = HOST_USER,
        control: bool = False,
    ):
        """Registers a character entity with a hotbar and returns it."""
        entity = self.table(
            {
                "Uuid": {"EntityUuid": uuid},
                "HotbarContainer": {"ActiveContainer": "DefaultBarContainer", "Containers": {}},
                "Classes": {"Classes": [{"ClassUUID": c} for c in classes]},
            }
        )
        entity.HotbarContainer.Containers.DefaultBarContainer = self.table(bars)
        self.lua.execute(
            """
            local e, name, user, control = ...
            e.DisplayName = { Name = { Get = function() return name end } }
            if user then e.UserReservedFor = { UserID = user } end
            if control then e.ClientControl = {} end
            function e:Replicate(component)
                REPLICATED[#REPLICATED + 1] = self.Uuid.EntityUuid .. ":" .. component
            end
            """,
            entity,
            name,
            user,
            control,
        )
        self.g.ENTITIES[uuid] = entity
        return entity

    def item(self, handle: str, stats_id: str, rarity: int = 0, value: int = 0, name: str | None = None, **extra):
        """Registers an item entity; the hotbar refers to it by handle."""
        data = {
            "Data": {"StatsId": stats_id},
            "Value": {"Rarity": rarity, "Value": value},
            "ServerItem": {"Template": {"Name": extra.get("template", stats_id), "OnUsePeaceActions": []}},
        }
        if extra.get("spell"):
            data["ServerItem"]["Template"]["OnUsePeaceActions"] = [{"Spell": extra["spell"]}]
        if extra.get("tags"):
            guids = []
            for tag in extra["tags"]:
                guid = f"tag-{tag}"
                self.g.FIXTURES.tags[guid] = self.table({"Name": tag})
                guids.append(guid)
            data["Tag"] = {"Tags": guids}
        entity = self.table(data)
        if name:
            self.lua.execute(
                "local e, n = ...; e.DisplayName = { Name = { Get = function() return n end } }", entity, name
            )
        self.g.ENTITIES[handle] = entity
        return entity

    def printed(self) -> list[str]:
        return [self.g.PRINTED[i] for i in range(1, len(self.g.PRINTED) + 1)]


def lua_list(table) -> list:
    return [table[i] for i in range(1, len(table) + 1)] if table is not None else []


@pytest.fixture
def mod() -> Mod:
    return Mod()


@pytest.fixture
def hotbar() -> dict:
    return copy.deepcopy(load_fixture("hotbar.json"))


def spell(prototype: str, slot: int, source: str = "ProgressionClass", progression: str = "") -> dict:
    """A hotbar slot holding a spell."""
    return {
        "Slot": slot,
        "Passive": "",
        "SpellId": {"Prototype": prototype, "SourceType": source, "ProgressionSource": progression},
    }


def passive(name: str, slot: int) -> dict:
    return {"Slot": slot, "Passive": name, "SpellId": {"Prototype": "", "SourceType": "Sentinel"}}


def item(handle: str, slot: int) -> dict:
    return {"Slot": slot, "Passive": "", "Item": handle, "SpellId": {"Prototype": "", "SourceType": "Sentinel"}}


def bar(index: int, elements: list[dict], width: int = 8, height: int = 4, controller: int = 0) -> dict:
    return {"Index": index, "Controller": controller, "Width": width, "Height": height, "Elements": elements}
