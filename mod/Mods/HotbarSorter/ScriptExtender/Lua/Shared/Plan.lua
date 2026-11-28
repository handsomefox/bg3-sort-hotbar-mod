-- Plans the new slot of every element in one hotbar bar. Planning never changes the bar.

local Classify = Ext.Require("Shared/Classify.lua")
local Layout = Ext.Require("Shared/Layout.lua")

local Plan = {}

local function compareKeys(a, b)
    local n = math.max(#a, #b)
    for i = 1, n do
        local x, y = a[i], b[i]
        if x ~= y then
            if x == nil then
                return true
            elseif y == nil then
                return false
            elseif type(x) == type(y) then
                return x < y
            end
            return tostring(x) < tostring(y)
        end
    end
    return false
end

local function before(a, b)
    if a.major ~= b.major then
        return a.major < b.major
    end
    if a.sub ~= b.sub then
        return a.sub < b.sub
    end
    if compareKeys(a.keys, b.keys) then
        return true
    end
    if compareKeys(b.keys, a.keys) then
        return false
    end
    -- Identical keys keep their current order, so sorting twice changes nothing.
    if a.old ~= b.old then
        return a.old < b.old
    end
    return a.index < b.index
end

--- The rows a bar is laid out with.
function Plan.Rows(bar, options)
    if options.rows and options.rows > 0 then
        return options.rows
    end
    return math.max(1, tonumber(bar.Height) or 1)
end

--- Plans one bar.
---@param bar table A hotbar bar: Elements, Width, Height.
---@param facts table A Facts instance for the bar's character.
---@param options table Sort options.
---@return table[] entries Each { element, index, old, slot, major, sub, keys, label }, in new slot order.
---@return integer rows, integer columns The grid the plan was laid out on.
function Plan.Bar(bar, facts, options)
    local entries = {}
    for index, element in ipairs(bar.Elements) do
        local item = Classify.Element(element, facts, options)
        item.element = element
        item.index = index
        item.old = tonumber(element.Slot) or 0
        entries[#entries + 1] = item
    end
    table.sort(entries, before)

    local groups = {}
    local current, lastMajor, lastSub
    for _, item in ipairs(entries) do
        if item.major ~= lastMajor or item.sub ~= lastSub then
            current = {}
            groups[#groups + 1] = current
            lastMajor, lastSub = item.major, item.sub
        end
        current[#current + 1] = item
    end

    local rows = Plan.Rows(bar, options)
    local columns = math.max(1, tonumber(bar.Width) or 1)
    Layout.Assign(groups, rows, columns, options.spacing)
    return entries, rows, columns
end

--- Formats a plan for the console.
function Plan.Describe(entries, rows)
    local lines = {}
    for _, item in ipairs(entries) do
        local column, row = Layout.Cell(item.slot, rows)
        lines[#lines + 1] = string.format(
            "  %3d (col %2d, row %d) <- %3d  %-18s %s",
            item.slot,
            column + 1,
            row + 1,
            item.old,
            Classify.GroupName(item.major, item.sub),
            item.label
        )
    end
    return lines
end

return Plan
