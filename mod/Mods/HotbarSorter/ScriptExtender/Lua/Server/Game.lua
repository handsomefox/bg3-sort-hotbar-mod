-- The game adapter that Facts reads through: stats, localization, class descriptions and items.

local Game = {}

function Game.Stat(name)
    return Ext.Stats.Get(name)
end

function Game.Translate(handle)
    return Ext.Loca.GetTranslatedString(handle)
end

function Game.ClassDescription(guid)
    return Ext.StaticData.Get(guid, "ClassDescription")
end

local tagNames = {}
local function tagName(guid)
    local key = tostring(guid)
    if tagNames[key] == nil then
        local name = ""
        pcall(function()
            local tag = Ext.StaticData.Get(guid, "Tag")
            if tag then
                name = tostring(tag.Name)
            end
        end)
        tagNames[key] = name
    end
    return tagNames[key]
end

--- Raw facts about an item entity. Every read is guarded: a missing component leaves its field nil.
function Game.Item(handle)
    local entity = handle
    if type(handle) ~= "userdata" then
        entity = Ext.Entity.Get(handle)
    end
    if entity == nil then
        return nil
    end
    local raw = { Tags = {}, UseSpells = {} }
    pcall(function()
        raw.StatsId = entity.Data.StatsId
    end)
    pcall(function()
        raw.TemplateName = entity.ServerItem.Template.Name
    end)
    pcall(function()
        raw.Rarity = entity.Value.Rarity
        raw.Value = entity.Value.Value
    end)
    pcall(function()
        raw.Name = entity.DisplayName.Name:Get()
    end)
    pcall(function()
        for _, guid in ipairs(entity.Tag.Tags) do
            local name = tagName(guid)
            if name ~= "" then
                raw.Tags[#raw.Tags + 1] = name
            end
        end
    end)
    -- A scroll's spell is in its template's use actions; the Object stat has no spell field.
    pcall(function()
        for _, action in ipairs(entity.ServerItem.Template.OnUsePeaceActions) do
            local spell = action.Spell
            if spell ~= nil and tostring(spell) ~= "" then
                raw.UseSpells[#raw.UseSpells + 1] = tostring(spell)
            end
        end
    end)
    if raw.StatsId ~= nil and raw.StatsId ~= "" then
        pcall(function()
            local stat = Ext.Stats.Get(raw.StatsId)
            -- Only Object stats have these fields; reading them on weapons logs warnings.
            if stat ~= nil and stat.ModifierList == "Object" then
                raw.ItemUseType = stat.ItemUseType
                raw.ObjectCategory = stat.ObjectCategory
            end
        end)
    end
    return raw
end

--- The character's class UUIDs in the order the classes were taken.
function Game.ClassOrder(entity)
    local order = {}
    pcall(function()
        for _, info in ipairs(entity.Classes.Classes) do
            order[#order + 1] = tostring(info.ClassUUID)
        end
    end)
    return order
end

--- The character's display name, or its UUID.
function Game.CharacterName(entity, uuid)
    local name
    pcall(function()
        name = entity.DisplayName.Name:Get()
    end)
    if type(name) ~= "string" or name == "" then
        pcall(function()
            name = Ext.Loca.GetTranslatedString(Osi.GetDisplayName(uuid))
        end)
    end
    if type(name) ~= "string" or name == "" then
        return tostring(uuid)
    end
    return name
end

return Game
