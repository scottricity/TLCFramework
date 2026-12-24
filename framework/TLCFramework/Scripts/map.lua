-- Menu.map: the icons the player placed on the map, the waypoint, and the game's named places ("locators").
-- Documented in framework/API.md. Classes read with tools/reflect/sigs.py on 2026-12-18; waypoint and icons as Autopilot has used them
-- in the game since 2026-12-16.
local Game = require("game")
local Map = {}
local try, vec, V, unwrap = Game.try, Game.vec, Game.V, Game.unwrap

-- EVoyageLocatorType
local KINDS = { player = 1, boat = 2, waypoint = 3, event = 4, location = 5, unit = 6, portal = 7, custom = 8 }
Map.KINDS = KINDS
local function text(s) return type(s) == "string" and s or s and s:ToString() or "" end
local function here(at)
    if at then return at end
    local p = Game.pawn()
    if p then return vec(p:K2_GetActorLocation()) end
end

-- Icons the player placed, in the order they were placed: { { index =, id =, x =, y = } }. index is what removeIcon takes.
function Map.icons()
    local m, list = Game.one("VoyageMapIconSubsystem"), {}
    if not m then return list end
    try("reading the map icons", function()
        local n = 0
        for _, i in ipairs(m:GetIcons() or {}) do                                      -- Array of FVoyagePlacedMapIcon { Name IconId, Vector2D Location }
            i = unwrap(i)
            list[#list + 1] = { index = n, id = text(i.IconId), x = i.Location.X, y = i.Location.Y }
            n = n + 1
        end
    end)
    return list
end
-- Places an icon. id is the name of one of the game's icon kinds: use the id of an icon the player placed (Map.icons).
-- Returns the new icon's index, or nil.
function Map.addIcon(id, x, y)
    local m = Game.one("VoyageMapIconSubsystem")
    if not m then return nil end
    local index = try("placing a map icon", function() return m:AddIcon(FName(tostring(id)), { X = x, Y = y }) end)   -- (Name, Vector2D) -> Int
    if type(index) == "number" and index >= 0 then return index end
end
function Map.removeIcon(index)
    local m = Game.one("VoyageMapIconSubsystem")
    return m ~= nil and try("removing a map icon", function() return m:RemoveIcon(index) end) == true                -- (Int) -> Bool
end

-- The id of the nearest place of a kind (Map.KINDS: "waypoint", "boat", "location" ...) and where it is; nil if there is none.
function Map.nearest(kind, at)
    local k = KINDS[kind]
    if not k then error("unknown kind of place '" .. tostring(kind) .. "'; see Menu.map.KINDS", 2) end
    local s = Game.one("VoyageLocatorSubsystem")
    at = here(at)
    if not s or not at then return nil end
    return try("finding a place on the map", function()
        local id = text(s:FindClosestLocator(V(at), {}, k))                            -- (Vector, out Float OutDistance, EVoyageLocatorType) -> Str
        if id == "" then return nil end
        return id, vec(s:GetLocatorWorldLocation(id))                                  -- (Str) -> Vector
    end)
end
-- Where the waypoint is that the player set on the map: { x, y, z }, or nil.
function Map.waypoint()
    local _, at = Map.nearest("waypoint")
    return at
end
-- Where a place is, by the id Map.nearest gave.
function Map.where(id)
    local s = Game.one("VoyageLocatorSubsystem")
    if s then return try("finding a place by its id", function() return vec(s:GetLocatorWorldLocation(tostring(id))) end) end
end
-- What the game calls a place: { name =, title =, group = }; title is what the map shows.
function Map.describe(id)
    local s = Game.one("VoyageLocatorSubsystem")
    if not s then return nil end
    return try("reading a place's name", function()
        local p = {}
        if not s:GetLocatorProperties(tostring(id), p) then return nil end             -- (Str, out FVoyageLocatorProperties) -> Bool
        return { name = text(p.Name), title = text(p.DisplayName), group = text(p.Group) }
    end)
end

function Map.start(menu) menu.map = Map end

return Map
