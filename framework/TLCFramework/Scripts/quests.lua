-- Menu.quests: the player's quests, and the game's own numbered notes for quest scripts ("quest variables"), which it saves with the game.
-- Documented in framework/API.md. Reads, plus the variables; nothing here starts, ends or changes a quest.
-- Classes read with tools/reflect/sigs.py on 2026-12-18.
local Game = require("game")
local Quests = {}
local valid, is, try, unwrap = Game.valid, Game.is, Game.try, Game.unwrap

-- FVoyageQuestStatus
local STATUS = { available = 1, unavailable = 2, starting = 3, active = 4, ready = 5, completed = 6, failed = 7, aborted = 8 }
local NAMES = {}
for name, k in pairs(STATUS) do NAMES[k] = name end
Quests.STATUS = STATUS

local function system() return Game.one("VoyageQuestSubsystem") end
local function owner()
    local _, pc = Game.pawn()
    if is(pc, "VoyagePlayerController") then return pc end
end

-- Variables: whole numbers under a name, kept in the save. Use your mod's name in the key.
function Quests.variable(key, default)
    local s = system()
    if not s then return default end
    local v = try("reading a quest variable", function()
        local name = FName(tostring(key))
        if s:HasQuestVariable(name) then return s:GetQuestVariable(name, 0) end        -- (Name) -> Bool; (Name, Int Default) -> Int
    end)
    if v == nil then return default end
    return v
end
function Quests.hasVariable(key)
    local s = system()
    return s ~= nil and try("looking for a quest variable", function() return s:HasQuestVariable(FName(tostring(key))) end) == true
end
function Quests.setVariable(key, value)
    local s = system()
    if not s then return false end
    return try("setting a quest variable", function()
        if value == nil then s:RemoveQuestVariable(FName(tostring(key))) else s:SetQuestVariable(FName(tostring(key)), math.floor(value)) end
        return true
    end) == true
end

-- The player's quests in one state ("active", "ready", "completed", "available" ...: Menu.quests.STATUS):
-- { { name = the quest asset's name, title = what the quest log shows, status = "active" } }.
function Quests.list(status)
    local k = STATUS[status]
    if not k then error("unknown quest status '" .. tostring(status) .. "'; see Menu.quests.STATUS", 2) end
    local s, pc, list = system(), owner(), {}
    if not s or not pc then return list end
    local lib = Game.lib("VoyageBlueprintQuestLibrary")
    try("listing quests", function()
        local out = {}
        s:GetQuestsByStatus(pc, k, out)                                                -- (AVoyagePlayerController, FVoyageQuestStatus, out Array of UVoyageQuest)
        for _, q in pairs(out) do
            q = unwrap(q)
            if is(q, "VoyageQuest") then
                local title = lib and try("reading a quest's title", function() return lib:GetQuestName(q):ToString() end)   -- (UVoyageQuest) -> Text
                list[#list + 1] = { name = q:GetFName():ToString(), title = title or "", status = status }
            end
        end
        table.sort(list, function(a, b) return a.name < b.name end)
    end)
    return list
end
-- Every quest the player has or had, whatever its state.
function Quests.all()
    local list = {}
    for k = 1, 8 do
        if NAMES[k] ~= "unavailable" then for _, q in ipairs(Quests.list(NAMES[k])) do list[#list + 1] = q end end
    end
    return list
end
-- How many quests are running.
function Quests.active()
    local s, pc = system(), owner()
    if not s or not pc then return 0 end
    return try("counting quests", function() return s:GetNumActiveQuests(pc) end) or 0                     -- (AVoyagePlayerController) -> Int
end

function Quests.start(menu) menu.quests = Quests end

return Quests
