-- Finds the characters to sort: the requesting player's character, or the whole party and camp.

local Characters = {}

local GUID_PATTERN = "(%x%x%x%x%x%x%x%x%-%x%x%x%x%-%x%x%x%x%-%x%x%x%x%-%x%x%x%x%x%x%x%x%x%x%x%x)$"

--- The bare UUID of an Osiris character name such as "S_Player_Karlach_2c76687d-...".
function Characters.Guid(name)
    return tostring(name or ""):match(GUID_PATTERN)
end

--- The user ID behind a net message. NetChannel handlers receive a peer ID; the user ID sets the low
--- bits to 1. The conversion leaves a user ID unchanged.
function Characters.UserId(peer)
    peer = tonumber(peer)
    if peer == nil then
        return nil
    end
    -- (peer & 0xffff0000) | 1, in arithmetic so that the linter's Lua 5.1 parser accepts it.
    return math.floor(peer / 0x10000) * 0x10000 + 1
end

local function reservedFor(entity)
    local user
    pcall(function()
        user = entity.UserReservedFor.UserID
    end)
    return user
end

--- The character a user controls. Without any client control (the console, or a game still loading),
--- the host character. Returns nil when other players control characters but this user does not.
function Characters.Current(userId)
    local found, anyControl = nil, false
    pcall(function()
        for _, entity in pairs(Ext.Entity.GetAllEntitiesWithComponent("ClientControl")) do
            anyControl = true
            if userId == nil or reservedFor(entity) == userId then
                found = entity.Uuid.EntityUuid
                return
            end
        end
    end)
    if found == nil and not anyControl then
        found = Osi.GetHostCharacter()
    end
    if found == nil then
        return nil
    end
    return Characters.Guid(found) or found
end

local function rows(db)
    local ok, result = pcall(function()
        return db:Get(nil)
    end)
    if ok and type(result) == "table" then
        return result
    end
    return {}
end

--- Party members, and recruited camp companions when includeCamp is set. Summons are skipped, and so
--- are characters assigned to another player.
function Characters.All(userId, includeCamp)
    local seen, list = {}, {}
    local function add(name)
        local guid = Characters.Guid(name)
        if guid == nil or seen[guid] then
            return
        end
        seen[guid] = true
        local isSummon = false
        pcall(function()
            isSummon = Osi.IsSummon(guid) == 1
        end)
        if isSummon then
            return
        end
        if userId ~= nil then
            local entity = Ext.Entity.Get(guid)
            local owner = entity and reservedFor(entity)
            if owner ~= nil and owner ~= userId then
                return
            end
        end
        list[#list + 1] = guid
    end
    for _, row in ipairs(rows(Osi.DB_Players)) do
        add(row[1])
    end
    if includeCamp then
        -- DB_PartOfTheTeam holds everyone recruited to the party or the camp, hirelings included.
        for _, row in ipairs(rows(Osi.DB_PartOfTheTeam)) do
            add(row[1])
        end
    end
    return list
end

return Characters
