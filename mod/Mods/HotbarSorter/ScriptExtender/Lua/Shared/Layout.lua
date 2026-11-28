-- Places sorted groups into hotbar slots.
--
-- The hotbar grid fills column by column: slot = column * rows + row (LSGrid Orientation="Vertical"
-- in the game's HotBar.xaml and in Better Hotbar 2). With "columns" spacing, each group starts at the
-- top of a new column while the bar's free cells last. Groups that do not fit are packed.

local Layout = {}

--- Assigns entry.slot for every entry in the groups, in order.
---@param groups table[] Lists of entries, in display order.
---@param rows integer Rows in the bar (at least 1).
---@param columns integer Visible columns in the bar (at least 1).
---@param spacing string "columns" or "packed".
---@return integer used The number of slots up to and including the last one used.
function Layout.Assign(groups, rows, columns, spacing)
    rows = math.max(1, math.floor(tonumber(rows) or 1))
    columns = math.max(1, math.floor(tonumber(columns) or 1))

    local count = 0
    for _, group in ipairs(groups) do
        count = count + #group
    end
    -- Free cells pay for the padding that moves a group to the next column.
    local free = math.max(rows * columns - count, 0)

    local position = 0
    for index, group in ipairs(groups) do
        if index > 1 and spacing == "columns" then
            local pad = (rows - position % rows) % rows
            if pad > 0 and pad <= free then
                position = position + pad
                free = free - pad
            end
        end
        for _, item in ipairs(group) do
            item.slot = position
            position = position + 1
        end
    end
    return position
end

--- The grid cell of a slot.
---@return integer column, integer row Both start at 0.
function Layout.Cell(slot, rows)
    rows = math.max(1, rows)
    return math.floor(slot / rows), slot % rows
end

return Layout
