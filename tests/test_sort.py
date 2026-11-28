"""End to end: the server sorts real hotbars through the net channel and the console command."""

import pytest

from conftest import HOST, HOST_USER, SORCERER, WARLOCK, bar, lua_list, spell

COMPANION = "2c76687d-93a2-477b-8b18-8a14b549304c"
CAMP = "3ed74f06-3c60-42dc-83f6-f034cb47c679"
SUMMON = "aaaaaaaa-0000-0000-0000-000000000001"
OTHER_PLAYER = "bbbbbbbb-0000-0000-0000-000000000002"


def snapshot(entity):
    """(controller, index) -> [(identity, slot)] for every bar."""
    bars = entity.HotbarContainer.Containers.DefaultBarContainer
    result = {}
    for b in lua_list(bars):
        result[(b.Controller, b.Index)] = [
            (el.SpellId.Prototype or el.Passive or str(el.Item), el.Slot) for el in lua_list(b.Elements)
        ]
    return result


def request(mod, action, peer=HOST_USER):
    channel = mod.g.CHANNELS["HotbarSorterRequest"]
    return channel.requestHandler(mod.table({"Action": action}), peer)


@pytest.fixture
def server(mod, hotbar):
    bars = hotbar["Containers"]["DefaultBarContainer"]
    host = mod.character(HOST, bars, classes=(SORCERER, WARLOCK), name="Tav", control=True)
    mod.g.HOST_CHARACTER = HOST
    mod.g.OSI_DB.Players = mod.table([[f"S_Player_Tav_{HOST}"]])
    mod.require("Server/Init.lua")
    return host


def set_rows(mod, rows):
    mod.lua.execute(
        """
        local rows = ...
        local Settings = Ext.Require("Shared/Settings.lua")
        Settings.Current = function() local o = Settings.Defaults(); o.rows = rows; return o end
        """,
        rows,
    )


@pytest.mark.parametrize("rows", [2, 3, 4])
def test_sort_keeps_every_slot_and_moves_only_sorted_bars(mod, server, rows):
    set_rows(mod, rows)
    before = snapshot(server)
    response = request(mod, "sort_current")
    assert response.Ok, response.Message
    after = snapshot(server)

    for key, slots in before.items():
        controller, index = key
        if controller == 0 and index in (0, 1, 2, 3):
            # Same slots, new positions: nothing added, lost or duplicated.
            assert sorted(i for i, _ in after[key]) == sorted(i for i, _ in slots)
            positions = [s for _, s in after[key]]
            assert len(set(positions)) == len(positions)
            assert all(s >= 0 for s in positions)
        else:
            # The custom bar and every controller bar are untouched.
            assert after[key] == slots


@pytest.mark.parametrize("rows", [2, 3, 4])
def test_sorting_twice_changes_nothing(mod, server, rows):
    set_rows(mod, rows)
    request(mod, "sort_current")
    first = snapshot(server)
    request(mod, "sort_current")
    assert snapshot(server) == first


def test_sorted_bars_fit_the_visible_grid_when_they_can(mod, server):
    set_rows(mod, 4)
    request(mod, "sort_current")
    for b in lua_list(server.HotbarContainer.Containers.DefaultBarContainer):
        if b.Controller == 0 and b.Index in (0, 1, 3) and len(b.Elements) <= b.Width * 4:
            assert max(el.Slot for el in lua_list(b.Elements)) < b.Width * 4


def test_class_bar_order_for_the_dumped_character(mod, server):
    set_rows(mod, 4)
    request(mod, "sort_current")
    class_bar = next(
        b for b in lua_list(server.HotbarContainer.Containers.DefaultBarContainer) if b.Controller == 0 and b.Index == 1
    )
    order = [el.SpellId.Prototype or el.Passive for el in sorted(lua_list(class_bar.Elements), key=lambda e: e.Slot)]
    assert order == [
        "Shout_CreateSpellSlot",
        "Shout_CreateSorceryPoints",
        "Shout_Hexblade_Bind",
        "Target_HexbladesCurse",
        "Target_ChillTouch",
        "Projectile_EldritchBlast",
        "Projectile_FireBolt",
        "Projectile_RayOfFrost",
        "Target_Friends",
        "Target_MinorIllusion",
        "Projectile_ChromaticOrb",
        "Projectile_MagicMissile",
        "Target_Sleep",
        "Target_Hex",
        "Target_CloudOfDaggers",
        "Projectile_ScorchingRay",
        "Metamagic_Distant",
        "Metamagic_Twinned",
    ]


def test_sort_replicates_the_hotbar(mod, server):
    request(mod, "sort_current")
    assert lua_list(mod.g.REPLICATED) == [f"{HOST}:HotbarContainer"]


def test_undo_restores_the_previous_slots(mod, server):
    before = snapshot(server)
    request(mod, "sort_current")
    assert snapshot(server) != before
    response = request(mod, "undo")
    assert response.Ok, response.Message
    assert snapshot(server) == before
    assert not request(mod, "undo").Ok  # nothing left to undo


def test_undo_skips_a_bar_that_changed_since_the_sort(mod, server):
    request(mod, "sort_current")
    common = next(
        b for b in lua_list(server.HotbarContainer.Containers.DefaultBarContainer) if b.Controller == 0 and b.Index == 0
    )
    sorted_common = [el.Slot for el in lua_list(common.Elements)]
    common.Elements[len(common.Elements) + 1] = mod.table(spell("Shout_Dash", 30, "SpellSet"))
    response = request(mod, "undo")
    assert "Not restored" in response.Message
    assert [el.Slot for el in lua_list(common.Elements)][: len(sorted_common)] == sorted_common


def test_sort_all_includes_camp_and_skips_summons_and_other_players(mod, server):
    companion_bar = [bar(1, [spell("Projectile_FireBolt", 3), spell("Shout_CreateSpellSlot", 0)])]
    mod.character(COMPANION, companion_bar, name="Karlach")
    mod.character(CAMP, [bar(1, [spell("Projectile_FireBolt", 5)])], name="Shadowheart", user=None)
    mod.character(SUMMON, [bar(1, [spell("Projectile_FireBolt", 5)])], name="Wolf")
    mod.character(OTHER_PLAYER, [bar(1, [spell("Projectile_FireBolt", 5)])], name="Friend", user=131073)
    mod.g.SUMMONS[SUMMON] = True
    mod.g.OSI_DB.Players = mod.table(
        [[f"S_Player_Tav_{HOST}"], [f"S_Player_Karlach_{COMPANION}"], [SUMMON], [OTHER_PLAYER]]
    )
    mod.g.OSI_DB.PartOfTheTeam = mod.table([[f"S_Player_ShadowHeart_{CAMP}"], [f"S_Player_Karlach_{COMPANION}"]])

    response = request(mod, "sort_all")
    assert response.Ok, response.Message
    assert response.Message == "Sorted 3 characters."
    camp_slots = [
        el.Slot for el in lua_list(mod.g.ENTITIES[CAMP].HotbarContainer.Containers.DefaultBarContainer[1].Elements)
    ]
    assert camp_slots == [0]
    for skipped in (SUMMON, OTHER_PLAYER):
        bars = mod.g.ENTITIES[skipped].HotbarContainer.Containers.DefaultBarContainer
        assert bars[1].Elements[1].Slot == 5


def test_sort_all_without_camp(mod, server):
    mod.character(CAMP, [bar(1, [spell("Projectile_FireBolt", 5)])], name="Shadowheart", user=None)
    mod.g.OSI_DB.PartOfTheTeam = mod.table([[f"S_Player_ShadowHeart_{CAMP}"]])
    mod.lua.execute(
        """
        local Settings = Ext.Require("Shared/Settings.lua")
        Settings.Current = function() local o = Settings.Defaults(); o.includeCamp = false; return o end
        """
    )
    assert request(mod, "sort_all").Message == "Sorted Tav."
    assert mod.g.ENTITIES[CAMP].HotbarContainer.Containers.DefaultBarContainer[1].Elements[1].Slot == 5


def test_characters_without_a_hotbar_are_reported(mod, server):
    mod.g.ENTITIES[CAMP] = mod.table({"Uuid": {"EntityUuid": CAMP}})
    mod.g.OSI_DB.PartOfTheTeam = mod.table([[CAMP]])
    response = request(mod, "sort_all")
    assert response.Ok
    assert "Skipped" in response.Message and "no hotbar" in response.Message


def test_current_character_belongs_to_the_requesting_player(mod, server):
    mod.character(OTHER_PLAYER, [bar(1, [spell("Projectile_FireBolt", 5)])], name="Friend", user=131073, control=True)
    assert request(mod, "sort_current", peer=131072).Message == "Sorted Friend."


def test_console_preview_changes_nothing(mod, server):
    before = snapshot(server)
    mod.g.COMMANDS["hbsort"](None, "preview")
    assert snapshot(server) == before
    printed = "\n".join(mod.printed())
    assert "Preview for Tav" in printed
    assert "Cantrip" in printed and "Level2" in printed


def test_console_usage(mod, server):
    mod.g.COMMANDS["hbsort"](None, "nonsense")
    assert "Usage: !hbsort" in mod.printed()[-1]


def test_errors_are_reported_not_raised(mod, server):
    mod.lua.execute('Ext.Require("Server/Sorter.lua").Sort = function() error("boom") end')
    response = request(mod, "sort_current")
    assert not response.Ok
    assert "boom" in "\n".join(mod.printed()) or "boom" in response.Message


def test_peer_ids_convert_to_user_ids(mod):
    characters = mod.require("Server/Characters.lua")
    assert characters.UserId(65536) == 65537
    assert characters.UserId(65537) == 65537  # a user ID stays the same
    assert characters.UserId(131072) == 131073
    assert characters.UserId(None) is None


def test_osiris_names_reduce_to_guids(mod):
    characters = mod.require("Server/Characters.lua")
    assert characters.Guid(f"S_Player_Karlach_{COMPANION}") == COMPANION
    assert characters.Guid(COMPANION) == COMPANION
    assert characters.Guid("not a guid") is None


def test_a_player_without_a_character_never_sorts_the_host(mod, server):
    response = request(mod, "sort_current", peer=196608)  # a third player who controls nothing
    assert not response.Ok
    assert response.Message == "No character to sort."


def test_console_sorts_the_host_without_client_control(mod, hotbar):
    bars = hotbar["Containers"]["DefaultBarContainer"]
    mod.character(HOST, bars, classes=(SORCERER, WARLOCK), name="Tav")
    mod.g.HOST_CHARACTER = f"S_Player_Tav_{HOST}"
    mod.require("Server/Init.lua")
    mod.g.COMMANDS["hbsort"](None, "current")
    assert mod.printed()[-1] == "[HotbarSorter] Sorted Tav."


def test_undo_after_sorting_twice_restores_the_original(mod, server):
    before = snapshot(server)
    request(mod, "sort_current")
    second = request(mod, "sort_current")
    assert second.Message == "Already sorted."
    assert request(mod, "undo").Ok
    assert snapshot(server) == before


def test_sort_all_after_sort_current_keeps_undo_for_the_original(mod, server):
    before = snapshot(server)
    request(mod, "sort_current")
    request(mod, "sort_all")
    request(mod, "undo")
    assert snapshot(server) == before
