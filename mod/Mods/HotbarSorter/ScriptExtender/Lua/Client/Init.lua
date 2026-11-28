-- Client entry: wires the MCM buttons and hotkeys to sort requests. The server does the sorting.

local Net = Ext.Require("Shared/Net.lua")

-- Each action has a button and a hotkey. The hotkeys are unbound until the player sets them in MCM.
local ACTIONS = {
    { button = "sort_current", hotkey = "sort_current_hotkey", action = Net.Action.SortCurrent, busy = "Sorting..." },
    {
        button = "sort_all",
        hotkey = "sort_all_hotkey",
        action = Net.Action.SortAll,
        busy = "Sorting the party and camp...",
    },
    { button = "undo_sort", hotkey = "undo_sort_hotkey", action = Net.Action.Undo, busy = "Restoring..." },
}

local NOTIFICATION_SECONDS = 4

local function buttonFeedback(entry, message, kind)
    pcall(MCM.EventButton.ShowFeedback, entry.button, message, kind)
end

-- A hotkey has no button to show the result on, so it shows a short MCM notification.
local function hotkeyFeedback(entry, message, kind)
    local notify = type(NotificationManager) == "table"
        and (kind == "success" and NotificationManager.ShowSuccess or NotificationManager.ShowWarning)
    if type(notify) == "function" then
        pcall(notify, "hotbar_sorter_" .. entry.action, "Hotbar Sorter", message, {
            duration = NOTIFICATION_SECONDS,
            dontShowAgainButton = false,
        })
    else
        Ext.Utils.Print("[HotbarSorter] " .. message)
    end
end

local function request(entry, feedback)
    local ok, err = pcall(function()
        Net.Request:RequestToServer({ Action = entry.action }, function(response)
            if type(response) ~= "table" then
                feedback(entry, "No answer from the game. Load a save first.", "error")
                return
            end
            feedback(entry, tostring(response.Message or ""), response.Ok and "success" or "warning")
        end)
    end)
    if not ok then
        Ext.Utils.Print("[HotbarSorter] Request failed: " .. tostring(err))
        feedback(entry, "Load a save first.", "error")
    end
end

if type(MCM) == "table" and MCM.EventButton and MCM.EventButton.RegisterCallback then
    for _, entry in ipairs(ACTIONS) do
        MCM.EventButton.RegisterCallback(entry.button, function()
            buttonFeedback(entry, entry.busy, "info")
            request(entry, buttonFeedback)
        end)
        if MCM.Keybinding and MCM.Keybinding.SetCallback then
            MCM.Keybinding.SetCallback(entry.hotkey, function()
                request(entry, hotkeyFeedback)
            end)
        end
    end
else
    Ext.Utils.Print("[HotbarSorter] Mod Configuration Menu is not loaded. Use the console: !hbsort")
end
