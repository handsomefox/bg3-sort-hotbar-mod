-- Sorts a character's hotbar and keeps what it changed so Undo can put it back.

local Facts = Ext.Require("Shared/Facts.lua")
local Plan = Ext.Require("Shared/Plan.lua")

local Sorter = {}

-- Undo data for the current session: backups[uuid] = { container, bars = { [barIndex] = { ... } } }.
Sorter.backups = {}

-- Only the keyboard and mouse hotbar is sorted. Controller layouts use other indexes and sizes.
local KEYBOARD = 0

local function hotbarOf(entity)
    local container
    pcall(function()
        container = entity.HotbarContainer
    end)
    return container
end

local function activeBars(hotbar)
    local name = tostring(hotbar.ActiveContainer or "")
    local bars = hotbar.Containers[name]
    if bars == nil then
        name = "DefaultBarContainer"
        bars = hotbar.Containers[name]
    end
    return bars, name
end

-- A slot's identity, used to check that a bar still holds the same slots before Undo.
local function identity(element)
    local passive = tostring(element.Passive or "")
    if passive ~= "" then
        return "passive:" .. passive
    end
    local prototype = element.SpellId and tostring(element.SpellId.Prototype or "") or ""
    if prototype ~= "" then
        return "spell:" .. prototype
    end
    return "item:" .. tostring(element.Item)
end

local function replicate(entity)
    local ok = pcall(function()
        entity:Replicate("HotbarContainer")
    end)
    return ok
end

--- Plans (and unless dryRun, applies) the sort for one character.
---@param game table The game adapter (Server/Game.lua).
---@param uuid string Character UUID.
---@param options table Sort options from Settings.
---@param dryRun boolean|nil Plan only.
---@return table report { ok, uuid, name, moved, bars, plans, error }
function Sorter.Sort(game, uuid, options, dryRun)
    local entity = Ext.Entity.Get(uuid)
    if entity == nil then
        return { ok = false, uuid = uuid, name = tostring(uuid), error = "character not loaded" }
    end
    local name = game.CharacterName(entity, uuid)
    local hotbar = hotbarOf(entity)
    if hotbar == nil then
        return { ok = false, uuid = uuid, name = name, error = "no hotbar" }
    end
    local bars, containerName = activeBars(hotbar)
    if bars == nil then
        return { ok = false, uuid = uuid, name = name, error = "no hotbar" }
    end

    local facts = Facts.New(game, game.ClassOrder(entity))
    local backup = { container = containerName, bars = {} }
    local report = { ok = true, uuid = uuid, name = name, moved = 0, bars = 0, plans = {} }

    for _, bar in ipairs(bars) do
        local index = tonumber(bar.Index)
        if tonumber(bar.Controller) == KEYBOARD and options.bars[index] then
            local entries, rows, columns = Plan.Bar(bar, facts, options)
            report.bars = report.bars + 1
            report.plans[#report.plans + 1] = { index = index, rows = rows, columns = columns, entries = entries }
            if not dryRun then
                local saved = { slots = {}, ids = {} }
                for i, element in ipairs(bar.Elements) do
                    saved.slots[i] = element.Slot
                    saved.ids[i] = identity(element)
                end
                backup.bars[index] = saved
                for _, item in ipairs(entries) do
                    if item.element.Slot ~= item.slot then
                        item.element.Slot = item.slot
                        report.moved = report.moved + 1
                    end
                end
            end
        end
    end

    -- A sort that moves nothing keeps the older backup, so Undo still returns to the layout before
    -- the first sort.
    if not dryRun and report.moved > 0 then
        Sorter.backups[uuid] = backup
        report.replicated = replicate(entity)
    end
    return report
end

--- Restores the slots saved by the last sort of a character in this session.
---@return table report { ok, uuid, name, restored, skipped, error }
function Sorter.Undo(game, uuid)
    local backup = Sorter.backups[uuid]
    local entity = Ext.Entity.Get(uuid)
    local name = entity and game.CharacterName(entity, uuid) or tostring(uuid)
    if backup == nil then
        return { ok = false, uuid = uuid, name = name, error = "nothing to undo" }
    end
    local hotbar = entity and hotbarOf(entity)
    if hotbar == nil then
        return { ok = false, uuid = uuid, name = name, error = "no hotbar" }
    end
    local bars = hotbar.Containers[backup.container]
    if bars == nil then
        return { ok = false, uuid = uuid, name = name, error = "hotbar changed" }
    end

    local report = { ok = true, uuid = uuid, name = name, restored = 0, skipped = 0 }
    for _, bar in ipairs(bars) do
        local saved = tonumber(bar.Controller) == KEYBOARD and backup.bars[tonumber(bar.Index)]
        if saved then
            local same = #saved.ids == #bar.Elements
            if same then
                for i, element in ipairs(bar.Elements) do
                    if saved.ids[i] ~= identity(element) then
                        same = false
                        break
                    end
                end
            end
            if same then
                for i, element in ipairs(bar.Elements) do
                    element.Slot = saved.slots[i]
                end
                report.restored = report.restored + 1
            else
                -- The bar gained or lost slots since the sort; restoring would scramble it.
                report.skipped = report.skipped + 1
            end
        end
    end
    Sorter.backups[uuid] = nil
    replicate(entity)
    return report
end

return Sorter
