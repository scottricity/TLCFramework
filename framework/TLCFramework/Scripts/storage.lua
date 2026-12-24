-- Menu.storage: containers and other inventories, and the game's "everything in reach" queries that crafting uses.
-- Documented in framework/API.md. Classes read with tools/reflect/sigs.py on 2026-12-18. Reading slots, counting, adding and removing are
-- done the way Container Utils and Menu.items have done them in the game.
local Game = require("game")
local Storage = {}
local valid, is, try, vec, V, unwrap = Game.valid, Game.is, Game.try, Game.vec, Game.V, Game.unwrap
local Items

-- An item as the game wants it: a Menu.items handle, a full path, or the game's own item object.
local function asset(item)
    local a = item
    if type(item) == "string" then a = Items and Items.load(item)
    elseif type(item) == "table" and type(item.asset) == "function" then a = item:asset() end
    if is(a, "VoyageItem") then return a end
end
local function inventory(inv) if is(inv, "VoyageBaseInventoryComponent") then return inv end end
local function here(at)
    if at then return at end
    local p = Game.pawn()
    if p then return vec(p:K2_GetActorLocation()) end
end

-- One inventory ---------------------------------------------------------------------------------------------------------------------------
-- What is in it: { { slot =, item = "DA_Material_Iron", count = } }, in slot order. Slots holding 0 (Container Utils' kept items) are left out.
function Storage.contents(inv)
    local list = {}
    if not inventory(inv) then return list end
    try("reading an inventory", function()
        inv.Items:ForEach(function(k, v)
            local slot = v:get()
            local count = slot.Data.ItemCount
            if count > 0 then list[#list + 1] = { slot = k:get(), item = slot.AssetName:ToString(), count = count } end
        end)
        table.sort(list, function(a, b) return a.slot < b.slot end)
    end)
    return list
end
-- How many of an item it holds.
function Storage.amount(inv, item)
    local a = asset(item)
    if not a or not inventory(inv) then return 0 end
    return try("counting in an inventory", function() return inv:GetNumItems(a) end) or 0
end
-- Puts up to n in; returns how many fitted.
function Storage.put(inv, item, n)
    local a = asset(item)
    if not a or not inventory(inv) then return 0 end
    return try("putting items into an inventory", function()
        local before = inv:GetNumItems(a)
        for _ = 1, n or 1 do
            if not inv:CanAddItem(a) then break end
            inv:AddItem(a, { ItemCount = 1 }, true, true)
        end
        return inv:GetNumItems(a) - before
    end) or 0
end
-- Takes up to n out; returns how many were taken. They are gone, not handed to anyone.
function Storage.remove(inv, item, n)
    local a = asset(item)
    if not a or not inventory(inv) then return 0 end
    return try("taking items out of an inventory", function()
        local before = inv:GetNumItems(a)
        local take = math.min(before, n or 1)
        if take > 0 then inv:RemoveItem(a, take, -1, true) end
        return before - inv:GetNumItems(a)
    end) or 0
end
-- The name the player gave it (empty if none), and the actor it belongs to.
function Storage.name(inv)
    if not inventory(inv) then return nil end
    return try("reading an inventory's name", function() return inv:GetInventoryName():ToString() end)
end
function Storage.owner(inv)
    if not inventory(inv) then return nil end
    local o = inv:GetOwner()
    if valid(o) then return o end
end

-- Many inventories ------------------------------------------------------------------------------------------------------------------------
-- Every inventory that is loaded, the player's own included. Hundreds in a big base: fine for a click, not for every frame.
function Storage.all() return Game.all("VoyageBaseInventoryComponent") end
-- The inventories of one actor (a container has one, a machine may have several).
function Storage.of(actor)
    local list = {}
    if not is(actor, "Actor") then return list end
    local want = Game.path(actor)
    for _, inv in ipairs(Storage.all()) do
        local o = inv:GetOwner()
        if valid(o) and Game.path(o) == want then list[#list + 1] = inv end
    end
    return list
end
-- The containers crafting would use from a place (the player's, if left out). range in cm; 0 or nothing is the game's own reach,
-- which Container Utils' "Extra crafting range" widens.
function Storage.near(at, range)
    local loot, list = Game.one("VoyageLootSubsystem"), {}
    at = here(at)
    if not loot or not at then return list end
    try("finding containers in reach", function()
        local out = {}
        loot:GetInventoriesInArea(V(at), range or 0, out, true)                        -- (Vector, Float, out Array of inventories, Bool Clear)
        for _, inv in pairs(out) do
            inv = unwrap(inv)
            if inventory(inv) then list[#list + 1] = inv end
        end
    end)
    return list
end
-- How many of an item are in the containers in reach of a place: what a crafting machine there could use.
function Storage.count(item, at, range)
    local loot, a = Game.one("VoyageLootSubsystem"), asset(item)
    at = here(at)
    if not loot or not a or not at then return 0 end
    -- (Vector, Float, UVoyageItem, Array of inventories to add, out Int NumInIncluded) -> Int
    return try("counting in the containers in reach", function() return loot:GetNumItemsInNearbyInventories(V(at), range or 0, a, {}, {}) end) or 0
end
-- Takes up to n of an item out of the containers in reach, as crafting does. Returns how many were taken.
function Storage.take(item, n, at, range)
    local loot, a = Game.one("VoyageLootSubsystem"), asset(item)
    at = here(at)
    if not loot or not a or not at then return 0 end
    return try("taking from the containers in reach", function()
        local before = loot:GetNumItemsInNearbyInventories(V(at), range or 0, a, {}, {})
        local want = math.min(before, n or 1)
        if want <= 0 then return 0 end
        loot:RemoveItemsInNearbyInventories(V(at), range or 0, a, {}, want)            -- (Vector, Float, UVoyageItem, Array, Int ToRemove) -> Int
        return before - loot:GetNumItemsInNearbyInventories(V(at), range or 0, a, {}, {})
    end) or 0
end

function Storage.start(menu, items)
    Items = items
    menu.storage = Storage
end

return Storage
