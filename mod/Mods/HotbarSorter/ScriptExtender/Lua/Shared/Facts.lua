-- Turns raw game data into the facts that Classify needs, with a cache per sort.
--
-- The game adapter (Server/Game.lua in the game, a fixture in tests) provides:
--   Stat(name)              -> stats object or nil; fields read as Script Extender returns them
--   Translate(handle)       -> localized text or nil
--   ClassDescription(guid)  -> { Name = string, ParentGuid = string } or nil
--   Item(handle)            -> raw item table (see Facts:Item) or nil

local Facts = {}
Facts.__index = Facts

local NULL_GUID = "00000000-0000-0000-0000-000000000000"

local BASIC_COSTS = {
    ActionPoint = true,
    BonusActionPoint = true,
    ReactionActionPoint = true,
    Movement = true,
}

--- Creates a fact source for one character.
---@param game table The game adapter.
---@param classOrder string[] The character's class UUIDs in the order the classes were taken.
function Facts.New(game, classOrder)
    local self = setmetatable({}, Facts)
    self.game = game
    self.classRank = {}
    for i, guid in ipairs(classOrder or {}) do
        self.classRank[guid] = i
    end
    self.spells = {}
    self.passives = {}
    self.items = {}
    self.classes = {}
    return self
end

local function read(object, field)
    if object == nil then
        return nil
    end
    local ok, value = pcall(function()
        return object[field]
    end)
    if ok then
        return value
    end
    return nil
end

-- Flags fields arrive as a list of names; accept a name-keyed set or a ";"-joined string too.
local function flagSet(value)
    local set = {}
    if type(value) == "table" then
        for k, v in pairs(value) do
            if type(k) == "number" then
                set[tostring(v)] = true
            elseif v then
                set[tostring(k)] = true
            end
        end
    elseif type(value) == "string" then
        for name in value:gmatch("[^;%s]+") do
            set[name] = true
        end
    end
    return set
end
Facts.FlagSet = flagSet

--- Parses a UseCosts string such as "BonusActionPoint:1;SorceryPoint:2".
---@return table costs { action, bonus, reaction, movement, slot: boolean, resource: string|nil }
function Facts.ParseCosts(text)
    local costs = { action = false, bonus = false, reaction = false, slot = false, resource = nil }
    if type(text) ~= "string" then
        return costs
    end
    for token in text:gmatch("[^;]+") do
        local name = token:match("^%s*([%w_]+)")
        if name == "ActionPoint" then
            costs.action = true
        elseif name == "BonusActionPoint" then
            costs.bonus = true
        elseif name == "ReactionActionPoint" then
            costs.reaction = true
        elseif name and name:find("^SpellSlot") then
            costs.slot = true
        elseif name and not BASIC_COSTS[name] and costs.resource == nil then
            costs.resource = name
        end
    end
    return costs
end

-- Prototype names look like "Target_Hex"; drop the spell type for a readable fallback name.
local function fallbackName(id)
    id = tostring(id or "")
    local stripped = id:match("^[A-Za-z]+_(.+)$")
    return stripped or id
end
Facts.FallbackName = fallbackName

function Facts:Translate(handle)
    if type(handle) ~= "string" or handle == "" then
        return nil
    end
    local ok, text = pcall(self.game.Translate, handle)
    if ok and type(text) == "string" and text ~= "" then
        return text
    end
    return nil
end

--- Facts about a spell prototype.
function Facts:Spell(prototype)
    local cached = self.spells[prototype]
    if cached then
        return cached
    end
    local ok, stat = pcall(self.game.Stat, prototype)
    if not ok then
        stat = nil
    end
    local flags = flagSet(read(stat, "SpellFlags"))
    local school = read(stat, "SpellSchool")
    local facts = {
        found = stat ~= nil,
        level = tonumber(read(stat, "Level")) or 0,
        school = type(school) == "string" and school or "None",
        flags = flags,
        costs = Facts.ParseCosts(read(stat, "UseCosts")),
        intent = read(stat, "VerbalIntent") or "",
        spellType = read(stat, "SpellType") or "",
        weaponTypes = flagSet(read(stat, "WeaponTypes")),
        cooldown = read(stat, "Cooldown") or "",
        name = self:Translate(read(stat, "DisplayName")) or fallbackName(prototype),
    }
    facts.weaponTypes.None = nil
    -- Flags are the reliable signal. A spell school is the fallback when flags are missing.
    if next(flags) ~= nil then
        facts.isSpell = flags.IsSpell == true
    else
        facts.isSpell = facts.school ~= "None" and facts.school ~= ""
    end
    facts.temporary = flags.Temporary == true
    self.spells[prototype] = facts
    return facts
end

--- Facts about a toggled passive.
function Facts:Passive(id)
    local cached = self.passives[id]
    if cached then
        return cached
    end
    local ok, stat = pcall(self.game.Stat, id)
    if not ok then
        stat = nil
    end
    local facts = {
        properties = flagSet(read(stat, "Properties")),
        toggleGroup = read(stat, "ToggleGroup") or "",
        name = self:Translate(read(stat, "DisplayName")) or fallbackName(id),
    }
    self.passives[id] = facts
    return facts
end

local SCROLL_LEVEL_PATTERN = "MagicScroll_(%d)"

--- Facts about an item on the hotbar. The adapter's raw table may hold:
--- StatsId, TemplateName, Name, Rarity, Value, Tags (list of tag names), UseSpells (list of spell names),
--- and the item stats fields ModifierList, ItemUseType and ObjectCategory.
function Facts:Item(handle)
    local key = tostring(handle)
    local cached = self.items[key]
    if cached then
        return cached
    end
    local ok, raw = pcall(self.game.Item, handle)
    if not ok or type(raw) ~= "table" then
        raw = {}
    end
    local tags = {}
    for _, tag in ipairs(raw.Tags or {}) do
        tags[tostring(tag):upper()] = true
    end
    local scrollLevel
    for _, spell in ipairs(raw.UseSpells or {}) do
        local level = self:Spell(spell).level
        if level and level > 0 then
            scrollLevel = level
            break
        end
    end
    local category = tostring(raw.ObjectCategory or "")
    if not scrollLevel then
        scrollLevel = tonumber(category:match(SCROLL_LEVEL_PATTERN))
    end
    local facts = {
        found = raw.StatsId ~= nil or raw.TemplateName ~= nil,
        statsId = tostring(raw.StatsId or ""),
        template = tostring(raw.TemplateName or ""),
        useType = tostring(raw.ItemUseType or ""),
        category = category,
        rarity = tonumber(raw.Rarity) or 0,
        value = tonumber(raw.Value) or 0,
        tags = tags,
        scrollLevel = scrollLevel or 0,
        name = (type(raw.Name) == "string" and raw.Name ~= "" and raw.Name) or fallbackName(raw.StatsId or key),
    }
    self.items[key] = facts
    return facts
end

--- The class that granted a spell: the class itself for subclass grants.
---@return table { key: string, rank: integer, name: string }
function Facts:Class(guid)
    guid = tostring(guid or "")
    local cached = self.classes[guid]
    if cached then
        return cached
    end
    local result = { key = "", rank = 99, name = "" }
    if guid ~= "" and guid ~= NULL_GUID then
        local ok, desc = pcall(self.game.ClassDescription, guid)
        local classGuid = guid
        local name = ""
        if ok and desc then
            name = tostring(read(desc, "Name") or "")
            local parent = read(desc, "ParentGuid")
            if parent and tostring(parent) ~= "" and tostring(parent) ~= NULL_GUID then
                classGuid = tostring(parent)
                local parentOk, parentDesc = pcall(self.game.ClassDescription, classGuid)
                if parentOk and parentDesc then
                    name = tostring(read(parentDesc, "Name") or name)
                end
            end
        end
        result = { key = classGuid, rank = self.classRank[classGuid] or 50, name = name }
    end
    self.classes[guid] = result
    return result
end

return Facts
