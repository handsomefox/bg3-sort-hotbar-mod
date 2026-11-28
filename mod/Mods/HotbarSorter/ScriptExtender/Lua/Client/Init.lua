-- Client entry: wires the MCM buttons to sort requests. The server does the sorting.

local Net = Ext.Require("Shared/Net.lua")

local BUTTONS = {
    { id = "sort_current", action = Net.Action.SortCurrent, busy = "Sorting..." },
    { id = "sort_all", action = Net.Action.SortAll, busy = "Sorting the party and camp..." },
    { id = "undo_sort", action = Net.Action.Undo, busy = "Restoring..." },
}

local function feedback(buttonId, message, kind)
    pcall(MCM.EventButton.ShowFeedback, buttonId, message, kind)
end

local function request(button)
    feedback(button.id, button.busy, "info")
    local ok, err = pcall(function()
        Net.Request:RequestToServer({ Action = button.action }, function(response)
            if type(response) ~= "table" then
                feedback(button.id, "No answer from the game. Load a save first.", "error")
                return
            end
            feedback(button.id, tostring(response.Message or ""), response.Ok and "success" or "warning")
        end)
    end)
    if not ok then
        Ext.Utils.Print("[HotbarSorter] Request failed: " .. tostring(err))
        feedback(button.id, "Load a save first.", "error")
    end
end

if type(MCM) == "table" and MCM.EventButton and MCM.EventButton.RegisterCallback then
    for _, button in ipairs(BUTTONS) do
        MCM.EventButton.RegisterCallback(button.id, function()
            request(button)
        end)
    end
else
    Ext.Utils.Print("[HotbarSorter] Mod Configuration Menu is not loaded. Use the console: !hbsort")
end
