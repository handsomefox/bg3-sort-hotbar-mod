"""Classification and order of real spells, passives and items, from game data."""

from conftest import SORCERER, WARLOCK, bar, item, passive, spell

PALADIN = "ff4d9497-023c-434a-bd14-82fc367e991c"
MONK = "c4598bdb-fc07-40dd-a62c-90cc138bd76f"


def plan(mod, elements, classes=(SORCERER, WARLOCK), width=8, height=4, **overrides):
    """Returns the planned labels in slot order, and the slot of each label."""
    settings = mod.require("Shared/Settings.lua")
    facts_module = mod.require("Shared/Facts.lua")
    game = mod.require("Server/Game.lua")
    planner = mod.require("Shared/Plan.lua")
    options = settings.Defaults()
    for key, value in overrides.items():
        options[key] = value
    facts = facts_module.New(game, mod.table(list(classes)))
    entries, _rows, _columns = planner.Bar(mod.table(bar(1, elements, width, height)), facts, options)
    result = sorted((entries[i].slot, entries[i].label) for i in range(1, len(entries) + 1))
    return [label for _, label in result], dict((label, slot) for slot, label in result)


def shuffled(*elements):
    """Gives the elements reversed slots, so the sort has to move them."""
    count = len(elements)
    return [{**el, "Slot": count - 1 - i} for i, el in enumerate(elements)]


def test_weapon_attacks_melee_then_ranged_main_hand_first(mod):
    labels, _ = plan(
        mod,
        shuffled(
            spell("Target_UnarmedAttack", 0, "WeaponSpell"),
            spell("Projectile_OffhandAttack", 0, "WeaponSpell"),
            spell("Projectile_MainHandAttack", 0, "WeaponSpell"),
            spell("Target_OffhandAttack", 0, "WeaponSpell"),
            spell("Target_MainHandAttack", 0, "WeaponSpell"),
        ),
    )
    assert labels == [
        "Target_MainHandAttack",
        "Target_OffhandAttack",
        "Projectile_MainHandAttack",
        "Projectile_OffhandAttack",
        "Target_UnarmedAttack",
    ]


def test_common_actions_follow_a_fixed_order(mod):
    common = ["Target_Dip", "Shout_Hide", "Projectile_Jump", "Throw_Throw", "Target_Shove", "Shout_Dash"]
    labels, _ = plan(mod, shuffled(*(spell(p, 0, "SpellSet") for p in common)))
    assert labels == ["Projectile_Jump", "Shout_Dash", "Shout_Hide", "Target_Shove", "Throw_Throw", "Target_Dip"]


def test_weapon_actions_are_separate_from_equipment_spells_and_free_recasts(mod):
    labels, slots = plan(
        mod,
        shuffled(
            spell("Target_SpeakWithDead_FreeRecast", 0, "Boost"),
            spell("Projectile_PiercingShot", 0, "Boost"),
            spell("Target_MistyStep", 0, "Boost"),
            spell("Target_Topple", 0, "Boost"),
        ),
    )
    # Melee weapon actions first, then ranged; equipment spells; temporary recasts last.
    assert labels == ["Target_Topple", "Projectile_PiercingShot", "Target_MistyStep", "Target_SpeakWithDead_FreeRecast"]
    assert slots["Target_MistyStep"] == 4  # a new group starts a new column (4 rows)


def test_multiclass_features_group_by_class_in_the_order_taken(mod):
    labels, slots = plan(
        mod,
        shuffled(
            spell("Target_HexbladesCurse", 0, "ProgressionSubClass", "8fb57960-eb92-48f5-b99d-ab36519e4d4f"),
            spell("Shout_CreateSorceryPoints", 0, "ProgressionClass", SORCERER),
            spell("Shout_Hexblade_Bind", 0, "ProgressionSubClass", "8fb57960-eb92-48f5-b99d-ab36519e4d4f"),
            spell("Shout_CreateSpellSlot", 0, "ProgressionClass", SORCERER),
        ),
        classes=(WARLOCK, SORCERER),
    )
    # Warlock was taken first, so its features (from the Hexblade subclass) lead.
    assert labels[:2] == ["Shout_Hexblade_Bind", "Target_HexbladesCurse"]
    assert set(labels[2:]) == {"Shout_CreateSpellSlot", "Shout_CreateSorceryPoints"}
    assert slots["Shout_CreateSpellSlot"] >= 4


def test_class_features_come_before_cantrips_and_spells_by_level(mod):
    labels, slots = plan(
        mod,
        shuffled(
            spell("Projectile_ScorchingRay", 0, "ProgressionClass", SORCERER),
            spell("Projectile_MagicMissile", 0, "ProgressionClass", SORCERER),
            spell("Projectile_FireBolt", 0, "ProgressionClass", SORCERER),
            spell("Shout_CreateSpellSlot", 0, "ProgressionClass", SORCERER),
            spell("Target_Sleep", 0, "ProgressionSubClass", "36286b0a-26f9-4b4e-9311-fd1404301d20"),
        ),
    )
    assert labels == [
        "Shout_CreateSpellSlot",
        "Projectile_FireBolt",
        "Projectile_MagicMissile",  # level 1: damage before control
        "Target_Sleep",
        "Projectile_ScorchingRay",
    ]
    assert [slots[x] for x in labels] == [0, 4, 8, 9, 12]


def test_by_class_mode_keeps_each_class_spells_together(mod):
    elements = shuffled(
        spell("Target_Hex", 0, "ProgressionSubClass", "8fb57960-eb92-48f5-b99d-ab36519e4d4f"),
        spell("Projectile_EldritchBlast", 0, "ProgressionClass", WARLOCK),
        spell("Projectile_MagicMissile", 0, "ProgressionClass", SORCERER),
        spell("Projectile_FireBolt", 0, "ProgressionClass", SORCERER),
    )
    by_level, _ = plan(mod, elements)
    by_class, _ = plan(mod, elements, multiclass="class")
    assert by_level == ["Projectile_EldritchBlast", "Projectile_FireBolt", "Projectile_MagicMissile", "Target_Hex"]
    assert by_class == ["Projectile_FireBolt", "Projectile_MagicMissile", "Projectile_EldritchBlast", "Target_Hex"]


def test_monk_ki_abilities_group_after_plain_actions(mod):
    labels, _ = plan(
        mod,
        shuffled(
            spell("Target_FlurryOfBlows", 0, "ProgressionClass", MONK),
            spell("Target_StunningStrike", 0, "ProgressionClass", MONK),
            spell("Shout_Dash_StepOfTheWind", 0, "ProgressionClass", MONK),
            spell("Shout_PatientDefense", 0, "ProgressionClass", MONK),
        ),
        classes=(MONK,),
    )
    assert labels[0] == "Target_StunningStrike"
    assert set(labels[1:]) == {"Target_FlurryOfBlows", "Shout_Dash_StepOfTheWind", "Shout_PatientDefense"}


def test_paladin_features_then_spells(mod):
    labels, slots = plan(
        mod,
        shuffled(
            spell("Target_CureWounds", 0, "ProgressionClass", PALADIN),
            spell("Target_Smite_Divine", 0, "ProgressionClass", PALADIN),
            spell("Target_Bless", 0, "ProgressionClass", PALADIN),
            spell("Target_LayOnHands", 0, "ProgressionClass", PALADIN),
            spell("Shout_DivineSense", 0, "ProgressionClass", PALADIN),
        ),
        classes=(PALADIN,),
    )
    # Smite is not a spell in BG3: it is a class action. Lay on Hands spends its own charges.
    assert labels == [
        "Target_Smite_Divine",
        "Shout_DivineSense",
        "Target_LayOnHands",
        "Target_Bless",
        "Target_CureWounds",
    ]
    assert slots["Target_Bless"] == 4


def test_race_illithid_and_story_spells_keep_their_own_groups(mod):
    labels, _ = plan(
        mod,
        shuffled(
            spell("Target_GLO_DangerousBook_SpeakWithDead", 0, "Osiris"),
            spell("Target_TAD_MindSanctuary", 0, "TadpoleTree"),
            spell("Zone_BreathWeapon_Cold", 0, "ProgressionRace", "dff74c31-2ddc-4270-9615-01a1438ee61c"),
        ),
    )
    assert labels == ["Zone_BreathWeapon_Cold", "Target_TAD_MindSanctuary", "Target_GLO_DangerousBook_SpeakWithDead"]


def test_toggles_non_lethal_then_others_then_metamagic(mod):
    labels, _ = plan(
        mod,
        shuffled(
            passive("Metamagic_Twinned", 0),
            passive("Sharpshooter_AllIn", 0),
            passive("Metamagic_Distant", 0),
            passive("NonLethal", 0),
        ),
        height=1,
        width=10,
    )
    assert labels == ["NonLethal", "Sharpshooter_AllIn", "Metamagic_Distant", "Metamagic_Twinned"]


def test_items_by_kind_then_rarity(mod):
    mod.item("i-heal", "OBJ_Potion_Healing", rarity=0, value=12)
    mod.item("i-heal-sup", "OBJ_Potion_Healing_Superior", rarity=2, value=120)
    mod.item("i-speed", "OBJ_Potion_Of_Speed", rarity=2)
    mod.item("i-elixir", "ALCH_Solution_Elixir_Bloodlust", rarity=1)
    mod.item("i-oil", "ALCH_Solution_Oil_Frost", rarity=2)
    mod.item("i-fireball", "OBJ_Scroll_Fireball", rarity=2, spell="Projectile_Fireball")
    mod.item("i-missile", "OBJ_Scroll_MagicMissile", rarity=1, spell="Projectile_MagicMissile")
    mod.item("i-web", "ALCH_Solution_Grenade_Web", rarity=1)
    mod.item("i-water", "CONS_DRINK_Water_Bottle", tags=["GRENADE"])
    mod.item("i-arrow", "OBJ_ArrowOfFire", rarity=1)
    handles = [
        "i-arrow",
        "i-water",
        "i-missile",
        "i-oil",
        "i-heal",
        "i-fireball",
        "i-speed",
        "i-web",
        "i-elixir",
        "i-heal-sup",
    ]
    labels, _ = plan(mod, [item(h, i) for i, h in enumerate(handles)], width=12, height=2, spacing="packed")
    assert labels == [
        "OBJ_Potion_Healing_Superior",  # healing potions, rarest first
        "OBJ_Potion_Healing",
        "OBJ_Potion_Of_Speed",
        "ALCH_Solution_Elixir_Bloodlust",
        "ALCH_Solution_Oil_Frost",
        "OBJ_Scroll_MagicMissile",  # scrolls by spell level, like the spell bar
        "OBJ_Scroll_Fireball",
        "ALCH_Solution_Grenade_Web",  # grenades (a water bottle is thrown as a grenade)
        "CONS_DRINK_Water_Bottle",
        "OBJ_ArrowOfFire",
    ]


def test_display_names_order_spells_within_a_group(mod):
    # Both are level 0 damage cantrips costing an action: English names decide.
    labels, _ = plan(
        mod,
        shuffled(
            spell("Projectile_RayOfFrost", 0, "ProgressionClass", SORCERER),
            spell("Target_ChillTouch", 0, "ProgressionClass", SORCERER),
        ),
    )
    assert labels == ["Target_ChillTouch", "Projectile_RayOfFrost"]


def test_unknown_spells_still_sort(mod):
    labels, _ = plan(
        mod,
        shuffled(
            spell("Target_SomeModdedSpell", 0, "ProgressionClass", SORCERER),
            spell("Projectile_FireBolt", 0, "ProgressionClass", SORCERER),
        ),
    )
    assert sorted(labels) == ["Projectile_FireBolt", "Target_SomeModdedSpell"]
