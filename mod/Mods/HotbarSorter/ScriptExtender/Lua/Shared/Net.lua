-- The client asks the server to sort over this channel. Both sides create it at load.

local Net = {}

Net.Action = {
    SortCurrent = "sort_current",
    SortAll = "sort_all",
    Undo = "undo",
}

Net.Request = Ext.Net.CreateChannel(ModuleUUID, "HotbarSorterRequest")

return Net
