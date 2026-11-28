-- Sort settings: MCM setting IDs, defaults, and the mapping from MCM values to sort options.

local Settings = {}

-- Hotbar bar indexes on the keyboard and mouse hotbar (Controller 0).
Settings.Bar = {
    Common = 0,
    Class = 1,
    Items = 2,
    Passives = 3,
    Custom = 4,
}

-- MCM setting IDs. MCM_blueprint.json uses the same IDs.
Settings.Id = {
    Rows = "rows",
    Spacing = "group_spacing",
    Multiclass = "multiclass_spells",
    IncludeCamp = "include_camp",
    SortCommon = "sort_common_bar",
    SortClass = "sort_class_bar",
    SortItems = "sort_items_bar",
    SortPassives = "sort_passives_bar",
    SortCustom = "sort_custom_bar",
}

-- MCM enum labels, mapped to option values.
Settings.RowsChoices = { ["Auto"] = 0, ["2 rows"] = 2, ["3 rows"] = 3, ["4 rows"] = 4 }
Settings.SpacingChoices = { ["Start each group on a new column"] = "columns", ["Pack groups together"] = "packed" }
Settings.MulticlassChoices = { ["By spell level"] = "level", ["By class, then spell level"] = "class" }

local BAR_SETTINGS = {
    { Settings.Id.SortCommon, Settings.Bar.Common, true },
    { Settings.Id.SortClass, Settings.Bar.Class, true },
    { Settings.Id.SortItems, Settings.Bar.Items, true },
    { Settings.Id.SortPassives, Settings.Bar.Passives, true },
    { Settings.Id.SortCustom, Settings.Bar.Custom, false },
}

--- Returns the default sort options.
---@return table
function Settings.Defaults()
    local bars = {}
    for _, row in ipairs(BAR_SETTINGS) do
        bars[row[2]] = row[3]
    end
    return {
        rows = 0, -- 0 = use each bar's own row count
        spacing = "columns",
        multiclass = "level",
        includeCamp = true,
        bars = bars,
    }
end

local function choice(map, value, fallback)
    local mapped = map[value]
    if mapped == nil then
        return fallback
    end
    return mapped
end

--- Builds sort options from a setting getter. Unknown or missing values fall back to the defaults.
---@param get fun(id: string): any Returns the stored value of an MCM setting, or nil.
---@return table
function Settings.FromGetter(get)
    local options = Settings.Defaults()
    local function read(id)
        local ok, value = pcall(get, id)
        if ok then
            return value
        end
        return nil
    end

    options.rows = choice(Settings.RowsChoices, read(Settings.Id.Rows), options.rows)
    options.spacing = choice(Settings.SpacingChoices, read(Settings.Id.Spacing), options.spacing)
    options.multiclass = choice(Settings.MulticlassChoices, read(Settings.Id.Multiclass), options.multiclass)

    local camp = read(Settings.Id.IncludeCamp)
    if type(camp) == "boolean" then
        options.includeCamp = camp
    end
    for _, row in ipairs(BAR_SETTINGS) do
        local value = read(row[1])
        if type(value) == "boolean" then
            options.bars[row[2]] = value
        end
    end
    return options
end

--- Reads the sort options from MCM, or returns the defaults when MCM is not loaded.
---@return table
function Settings.Current()
    if type(MCM) ~= "table" or type(MCM.Get) ~= "function" then
        return Settings.Defaults()
    end
    return Settings.FromGetter(function(id)
        return MCM.Get(id)
    end)
end

return Settings
