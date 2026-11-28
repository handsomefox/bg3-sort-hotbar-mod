-- Puts each hotbar slot into a group and gives it an order inside that group.
--
-- A group is a (major, sub) pair. Groups sort by major, then sub, and the layout starts each group
-- on a new column when there is room. Inside a group, slots sort by their keys.

local Classify = {}

Classify.Major = {
    Attack = 1, -- weapon attacks: melee main hand, off hand, ranged, unarmed
    WeaponAction = 2, -- Topple, Piercing Shot and other weapon actions
    Common = 3, -- Jump, Dash, Disengage, Hide, Shove, Help, Throw, Improvised Weapon, Dip
    ClassFeature = 4, -- class actions that are not spells (sub: class, in the order taken)
    Spell = 5, -- cantrips and spells (sub: spell level, or class then level)
    Race = 6,
    Illithid = 7,
    Feat = 8,
    Equipment = 9, -- actions and spells granted by equipment
    Situational = 10, -- story spells, free recasts, shapeshift and other temporary actions
    Toggle = 11, -- toggled passives (sub: Non-Lethal, other toggles, Metamagic)
    Item = 12, -- items (sub: item kind)
}

local MAJOR_NAME = {}
for name, value in pairs(Classify.Major) do
    MAJOR_NAME[value] = name
end

-- The common actions, in the order they go on the bar.
Classify.CommonOrder = {
    "Projectile_Jump",
    "Shout_Dash",
    "Shout_Disengage",
    "Shout_Hide",
    "Target_Shove",
    "Target_Help",
    "Throw_Throw",
    "Throw_ImprovisedWeapon",
    "Target_Dip",
}
local COMMON_RANK = {}
for i, name in ipairs(Classify.CommonOrder) do
    COMMON_RANK[name] = i
end

local INTENT_RANK = {
    Damage = 1,
    Control = 2,
    Debuff = 3,
    Summon = 4,
    Buff = 5,
    Healing = 6,
    Utility = 7,
}

Classify.ItemKind = {
    HealingPotion = 1,
    Potion = 2,
    Elixir = 3,
    Coating = 4,
    Scroll = 5,
    Grenade = 6,
    Throwable = 7,
    Arrow = 8,
    Consumable = 9,
    Other = 10,
}

local CLASS_SOURCES = {
    ProgressionClass = true,
    ProgressionSubClass = true,
    Learned = true,
    BaseStats = true,
    Progression = true,
}

local SITUATIONAL_SOURCES = {
    Osiris = true,
    Anubis = true,
    Behavior = true,
    Debug = true,
    Template = true,
    SpellSet2 = true,
    Shapeshift = true,
    Functor = true,
    Explosion = true,
    CreateExplosion = true,
    AiTest = true,
    RandomCast = true,
    StormAction = true,
    GameActionCreateSurface = true,
}

local function costRank(costs)
    if costs.action then
        return 1
    elseif costs.bonus then
        return 2
    elseif costs.reaction then
        return 3
    end
    return 4
end

local function sortName(name)
    return tostring(name or ""):lower()
end

local function entry(major, sub, keys, label)
    return { major = major, sub = sub or 0, keys = keys, label = label }
end

local function attackRank(prototype, spell)
    local lower = prototype:lower()
    if lower:find("unarmed") then
        return 5
    end
    local ranged = spell.spellType == "Projectile" or spell.weaponTypes.Ammunition or lower:find("^projectile_")
    local offhand = lower:find("offhand") ~= nil
    return (ranged and 3 or 1) + (offhand and 1 or 0)
end

local function isWeaponAction(spell)
    if spell.isSpell or spell.temporary then
        return false
    end
    return spell.flags.IsDefaultWeaponAction == true or next(spell.weaponTypes) ~= nil
end

local function classifySpell(element, facts, options)
    local id = element.SpellId
    local prototype = tostring(id.Prototype)
    local source = tostring(id.SourceType or "")
    local spell = facts:Spell(prototype)
    local cost = costRank(spell.costs)
    local name = sortName(spell.name)
    local label = prototype

    if source == "WeaponSpell" or source == "WeaponAttack" or source == "UnarmedAttack" or source == "Guaranteed" then
        return entry(Classify.Major.Attack, 0, { attackRank(prototype, spell), name }, label)
    end
    if spell.temporary then
        return entry(Classify.Major.Situational, 0, { cost, name }, label)
    end
    if source == "SpellSet" then
        return entry(Classify.Major.Common, 0, { COMMON_RANK[prototype] or 99, name }, label)
    end
    if source == "ProgressionRace" then
        return entry(Classify.Major.Race, 0, { spell.level, cost, name }, label)
    end
    if source == "TadpoleTree" then
        return entry(Classify.Major.Illithid, 0, { cost, name }, label)
    end
    if source == "Boost" or source == "UseAction" or source == "EquippedItem" then
        if source == "Boost" and isWeaponAction(spell) then
            local ranged = spell.weaponTypes.Ammunition or spell.spellType == "Projectile"
            return entry(Classify.Major.WeaponAction, 0, { ranged and 2 or 1, cost, name }, label)
        end
        return entry(Classify.Major.Equipment, 0, { spell.level, cost, name }, label)
    end
    if CLASS_SOURCES[source] or source == "Feat" or source == "Boost2" then
        local class = facts:Class(id.ProgressionSource)
        if spell.isSpell then
            local intent = INTENT_RANK[spell.intent] or 8
            local sub = spell.level
            if options.multiclass == "class" then
                sub = class.rank * 100 + spell.level
            end
            return entry(Classify.Major.Spell, sub, { intent, cost, name }, label)
        end
        if (source == "Feat" or source == "Boost2") and class.key == "" then
            return entry(Classify.Major.Feat, 0, { cost, name }, label)
        end
        -- Class features: plain actions first, then those that spend a class resource (Ki, Rage,
        -- Superiority Dice...), grouped by resource, then those that spend spell slots (smites).
        local resource = spell.costs.resource
        local resourceRank = resource and 2 or (spell.costs.slot and 3 or 1)
        return entry(Classify.Major.ClassFeature, class.rank, { resourceRank, resource or "", cost, name }, label)
    end
    if SITUATIONAL_SOURCES[source] then
        return entry(Classify.Major.Situational, 0, { cost, name }, label)
    end
    return entry(Classify.Major.Situational, 1, { cost, name }, label)
end

local function classifyPassive(element, facts)
    local id = tostring(element.Passive)
    local passive = facts:Passive(id)
    local family = 2
    if passive.toggleGroup == "NonLethal" or id == "NonLethal" then
        family = 1
    elseif passive.toggleGroup == "Metamagic" or passive.properties.MetaMagic or id:find("^Metamagic_") then
        family = 3
    end
    return entry(Classify.Major.Toggle, family, { sortName(passive.name) }, id)
end

--- The kind of an item, from its stats, tags and names.
function Classify.ItemKindOf(item)
    local kinds = Classify.ItemKind
    local names = (item.statsId .. " " .. item.template):lower()
    if item.tags.GRENADE or item.useType == "Grenade" then
        return kinds.Grenade
    end
    if item.useType == "Arrow" or names:find("arrow") then
        return kinds.Arrow
    end
    if item.useType == "Scroll" or names:find("scroll") then
        return kinds.Scroll
    end
    if item.useType == "Potion" or names:find("potion") or names:find("elixir") then
        if item.category:find("PotionHealing") then
            return kinds.HealingPotion
        end
        if names:find("elixir") then
            return kinds.Elixir
        end
        if item.tags.COATING or names:find("_oil") or names:find("coating") then
            return kinds.Coating
        end
        return kinds.Potion
    end
    if item.useType == "Throwable" then
        return kinds.Throwable
    end
    if item.useType == "Consumable" or item.category:find("Food") or item.category:find("Drink") then
        return kinds.Consumable
    end
    return kinds.Other
end

local function classifyItem(element, facts)
    local item = facts:Item(element.Item)
    local kind = Classify.ItemKindOf(item)
    local name = sortName(item.name)
    local keys
    if kind == Classify.ItemKind.Scroll then
        -- Scrolls follow the spell bar: lowest spell level first.
        keys = { item.scrollLevel, -item.rarity, name }
    else
        -- Everything else: the rarest, then the most valuable, first.
        keys = { -item.rarity, -item.value, name }
    end
    return entry(Classify.Major.Item, kind, keys, item.statsId ~= "" and item.statsId or name)
end

--- Classifies one hotbar slot.
---@param element table A hotbar slot: SpellId, Passive, Item, Slot.
---@param facts table A Facts instance for the slot's character.
---@param options table Sort options (multiclass).
function Classify.Element(element, facts, options)
    local passive = element.Passive
    if passive ~= nil and tostring(passive) ~= "" then
        return classifyPassive(element, facts)
    end
    local id = element.SpellId
    local prototype = id and id.Prototype
    if prototype ~= nil and tostring(prototype) ~= "" then
        return classifySpell(element, facts, options)
    end
    return classifyItem(element, facts)
end

--- A readable name for a group, for previews and logs.
function Classify.GroupName(major, sub)
    local name = MAJOR_NAME[major] or tostring(major)
    if major == Classify.Major.Spell then
        local level = sub % 100
        local prefix = sub >= 100 and ("Class" .. math.floor(sub / 100) .. " ") or ""
        return prefix .. (level == 0 and "Cantrip" or ("Level" .. level))
    end
    if major == Classify.Major.ClassFeature then
        return name .. " #" .. sub
    end
    if major == Classify.Major.Item then
        for kind, value in pairs(Classify.ItemKind) do
            if value == sub then
                return name .. " " .. kind
            end
        end
    end
    return name
end

return Classify
