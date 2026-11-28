-- Server entry: answers the MCM buttons and the "!hbsort" console command.

local Settings = Ext.Require("Shared/Settings.lua")
local Net = Ext.Require("Shared/Net.lua")
local Game = Ext.Require("Server/Game.lua")
local Characters = Ext.Require("Server/Characters.lua")
local Sorter = Ext.Require("Server/Sorter.lua")
local Plan = Ext.Require("Shared/Plan.lua")

local Server = {}

local PREFIX = "[HotbarSorter] "

local function log(fmt, ...)
    Ext.Utils.Print(PREFIX .. string.format(fmt, ...))
end

-- The characters each user's sorts moved since their last Undo. Keyed by user ID ("host" for console).
local lastBatch = {}

-- Returns the characters sorted, the ones whose slots moved, the failures, and whether every
-- replicate call went through.
local function sortList(uuids, options)
    local sorted, moved, failed = {}, {}, {}
    local replicated = true
    for _, uuid in ipairs(uuids) do
        local ok, report = pcall(Sorter.Sort, Game, uuid, options)
        if ok and report.ok then
            sorted[#sorted + 1] = uuid
            if report.moved > 0 then
                moved[#moved + 1] = uuid
            end
            if report.replicated == false then
                replicated = false
            end
            log("Sorted %s: %d slots moved in %d bars.", report.name, report.moved, report.bars)
        else
            local reason = ok and report.error or tostring(report)
            local name = ok and report.name or uuid
            failed[#failed + 1] = name .. " (" .. reason .. ")"
            log("Skipped %s: %s", name, reason)
        end
    end
    return sorted, moved, failed, replicated
end

-- Adds the characters a sort moved to the user's undo batch. Each character's backup holds its
-- layout from before its latest sort that moved something, so Undo restores all of them.
local function remember(key, moved)
    local batch = lastBatch[key] or {}
    local seen = {}
    for _, uuid in ipairs(batch) do
        seen[uuid] = true
    end
    for _, uuid in ipairs(moved) do
        if not seen[uuid] then
            batch[#batch + 1] = uuid
        end
    end
    lastBatch[key] = batch
end

local function describe(sorted, moved, failed)
    local text
    if #sorted > 0 and #moved == 0 then
        text = "Already sorted."
    elseif #sorted == 1 then
        local entity = Ext.Entity.Get(sorted[1])
        text = "Sorted " .. Game.CharacterName(entity, sorted[1]) .. "."
    else
        text = string.format("Sorted %d characters.", #sorted)
    end
    if #failed > 0 then
        text = text .. " Skipped: " .. table.concat(failed, ", ") .. "."
    end
    return text
end

--- Runs one action for a user and returns { Ok, Message }.
function Server.Handle(action, userId, options)
    options = options or Settings.Current()
    local key = userId or "host"
    if action == Net.Action.Undo then
        local batch = lastBatch[key]
        if batch == nil or #batch == 0 then
            return { Ok = false, Message = "Nothing to undo in this session." }
        end
        local restored, notes = 0, {}
        for _, uuid in ipairs(batch) do
            local ok, report = pcall(Sorter.Undo, Game, uuid)
            if ok and report.ok then
                restored = restored + 1
                if report.skipped > 0 then
                    notes[#notes + 1] = report.name .. " (hotbar changed since the sort)"
                end
            end
        end
        lastBatch[key] = nil
        local message = string.format("Restored %d character%s.", restored, restored == 1 and "" or "s")
        if #notes > 0 then
            message = message .. " Not restored: " .. table.concat(notes, ", ") .. "."
        end
        return { Ok = restored > 0, Message = message }
    end

    local uuids
    if action == Net.Action.SortCurrent then
        local current = Characters.Current(userId)
        uuids = current and { current } or {}
    elseif action == Net.Action.SortAll then
        uuids = Characters.All(userId, options.includeCamp)
    else
        return { Ok = false, Message = "Unknown action: " .. tostring(action) }
    end
    if #uuids == 0 then
        return { Ok = false, Message = "No character to sort." }
    end

    local sorted, moved, failed, replicated = sortList(uuids, options)
    remember(key, moved)
    local message = describe(sorted, moved, failed)
    if not replicated then
        message = message .. " Save and reload if the hotbar looks unchanged."
    end
    return { Ok = #sorted > 0, Message = message }
end

Net.Request:SetRequestHandler(function(payload, peer)
    local action = type(payload) == "table" and payload.Action or payload
    local ok, response = pcall(Server.Handle, action, Characters.UserId(peer))
    if not ok then
        log("Error: %s", tostring(response))
        return { Ok = false, Message = "Sorting failed. See the Script Extender console." }
    end
    return response
end)

local function preview(uuid)
    uuid = Characters.Guid(uuid) or uuid or Characters.Current(nil)
    local report = Sorter.Sort(Game, uuid, Settings.Current(), true)
    if not report.ok then
        log("%s: %s", report.name, report.error)
        return
    end
    log("Preview for %s (nothing changed):", report.name)
    for _, plan in ipairs(report.plans) do
        log("Bar %d, %d rows x %d columns:", plan.index, plan.rows, plan.columns)
        for _, line in ipairs(Plan.Describe(plan.entries, plan.rows)) do
            Ext.Utils.Print(line)
        end
    end
end

local COMMANDS = {
    preview = preview,
    current = function()
        log(Server.Handle(Net.Action.SortCurrent, nil).Message)
    end,
    all = function()
        log(Server.Handle(Net.Action.SortAll, nil).Message)
    end,
    undo = function()
        log(Server.Handle(Net.Action.Undo, nil).Message)
    end,
}

Ext.RegisterConsoleCommand("hbsort", function(_, sub, arg)
    local command = COMMANDS[sub or ""]
    if command == nil then
        log("Usage: !hbsort preview [uuid] | current | all | undo")
        return
    end
    local ok, err = pcall(command, arg)
    if not ok then
        log("Error: %s", tostring(err))
    end
end)

return Server
