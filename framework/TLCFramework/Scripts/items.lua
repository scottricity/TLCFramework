-- Menu.items: what mods need to work with items, their own and the game's. Documented in framework/ITEMS.md.
--
-- A mod declares its items in items.json next to its mod.lua. sync-items.ps1 puts those in the game's catalogue (needs a game start), from
-- then on the game itself saves, crafts, stores and loots them. This file only adds what a script cannot get from the game directly.
local Json = require("json")
local Items = { declared = {}, problems = {} }   -- declared: list of handles, in the order the mods were loaded
local byName, handles = {}, {}                   -- lower case name -> declared entry / handle
local Menu, log
local LOOK, WORLD = 0.5, 2                       -- seconds between looks at the player's inventories, and at the world
local BAGS = { bag = "WeightInventory", worn = "EquipmentComponent", holster = "WeaponHolsterComponent", tray = "OutputInventory" }

local function valid(o) return o ~= nil and o ~= false and o.IsValid ~= nil and o:IsValid() end
local warned = {}
local function try(what, fn, ...)
    local ok, a, b = pcall(fn, ...)
    if ok then return a, b end
    if not warned[what] then warned[what] = true log("items: %s failed: %s", what, tostring(a)) end
end
Items.valid = valid

-- Loading --------------------------------------------------------------------------------------------------------------------------------
-- GetAsset loads anything in the paks, listed or not. Paks are read while the game starts and a failed load is slow, so one is not repeated.
local failed = {}
function Items.load(path)
    path = path:match("^[^%.]+")
    local name = path:match("([^/]+)$")
    if failed[path] then return nil end          -- before anything else: looking for an object that is not there takes the game 20 ms or more
    local a = StaticFindObject(path .. "." .. name)
    if valid(a) then return a end
    try("loading " .. path, function() a = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers"):GetAsset({ PackageName = FName(path), AssetName = FName(name) }) end)
    if not valid(a) then a = StaticFindObject(path .. "." .. name) end
    if valid(a) then return a end
    failed[path] = true
    log("items: %s could not be loaded. Is its .pak installed, and was the game started since?", path)
end

function Items.player()
    for _, pc in ipairs(FindAllOf("PlayerController") or {}) do
        if valid(pc) and valid(pc.Player) and valid(pc.Pawn) then return pc end
    end
end

-- One item -------------------------------------------------------------------------------------------------------------------------------
local Item = {}
Item.__index = Item

-- The game's own data for the item, to read or change any of its fields. Do not keep it: ask again each time.
function Item:asset() return Items.load(self.path) end

-- Is it in the game's catalogue? If not, saves and crafting machines lose it. Returns the list it is in ("Item", "Equipment" ...) or nil.
function Item:listed()
    local a = self:asset()
    if not a then return nil end
    local id = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary"):GetPrimaryAssetIdFromObject(a)
    local t = id.PrimaryAssetType.Name:ToString()
    return t ~= "None" and t or nil
end

local function inventory(where, pc)
    pc = pc or Items.player()
    local c = pc and pc.Pawn[BAGS[where] or where]
    return valid(c) and c or nil
end

-- How many the player has: in the bag, worn, holstered, or (no argument) all of these.
function Item:count(where)
    local a, pc = self:asset(), Items.player()
    if not a or not pc then return 0 end
    if where then local c = inventory(where, pc) return c and c:GetNumItems(a) or 0 end
    local n = 0
    for _, k in ipairs({ "bag", "worn", "holster" }) do local c = inventory(k, pc) if c then n = n + c:GetNumItems(a) end end
    return n
end

-- Puts items in the player's bag. Returns how many fitted.
function Item:give(n)
    local a, bag = self:asset(), inventory("bag")
    if not a or not bag then return 0 end
    local before = bag:GetNumItems(a)
    for _ = 1, n or 1 do
        if not bag:CanAddItem(a) then break end
        bag:AddItem(a, { ItemCount = 1 }, true, true)
    end
    return bag:GetNumItems(a) - before
end

-- Puts one on the player if its slot is free. Returns the slot, or nil.
function Item:equip()
    local a, worn = self:asset(), inventory("worn")
    if not a or not worn then return nil end
    local slot = worn:GetNextAvailableSlot(a)
    if not slot or slot < 0 or not worn:CanAddToBarSlot(slot, a) then return nil end
    local before = worn:GetNumItems(a)
    worn:AddToSlot(a, slot, { ItemCount = 1 }, true)
    return worn:GetNumItems(a) > before and slot or nil
end

-- Takes items out of the bag, then off the player. Returns how many were taken.
function Item:take(n)
    local a, left = self:asset(), n or 1
    if not a then return 0 end
    for _, k in ipairs({ "bag", "holster", "worn" }) do
        local c = inventory(k)
        local have = c and math.min(c:GetNumItems(a), left) or 0
        if have > 0 then
            local before = c:GetNumItems(a)
            c:RemoveItem(a, have, -1, true)
            left = left - (before - c:GetNumItems(a))
        end
        if left <= 0 then break end
    end
    return (n or 1) - left
end

-- Makes it available: decorations in the build menu, everything with a recipe in crafting machines. The same as scanning it in the game.
function Item:unlock()
    local a, pc = self:asset(), Items.player()
    if not a or not pc then return false end
    local vault = pc.Pawn.VaultInventory
    if not valid(vault) then return false end
    if vault:HasItem(a) then return true end
    if valid(pc.PlayerState) then try("marking " .. self.name .. " as scanned", function() pc.PlayerState:MarkScanned(a, true) end) end
    if not vault:HasItem(a) then vault:AddItem(a, { ItemCount = 1 }, true, true) end
    return vault:HasItem(a)
end

-- The actors of this item standing or lying in the world. Matched by the address of the item's data object: reading each actor's item
-- name as a string cost 30 ms and more in a save with many loose things.
local function scan(want)                          -- want: data object address -> list; fills each list with that item's actors
    for _, a in ipairs(FindAllOf("VoyageDynamicMeshActor") or {}) do
        local i = a.CurrentVisualizeItem
        local out = i and i.GetAddress and want[i:GetAddress()]
        if out then out[#out + 1] = a end
    end
end
function Item:actors()
    local d = self:asset()
    if not d then return {} end
    local out = {}
    scan({ [d:GetAddress()] = out })
    return out
end

-- item:on("gained", fn(now, before))   the player has more of it than before (bag, worn and holster together)
-- item:on("lost", fn(now, before))     fewer
-- item:on("worn", fn(isWorn))          put on or taken off
-- item:on("world", fn(actor))          one appeared in the world: built, dropped, or there when a save was loaded
local EVENTS = { gained = true, lost = true, worn = true, world = true }
function Item:on(event, fn)
    if not EVENTS[event] then error("unknown item event '" .. tostring(event) .. "'", 2) end
    self.listeners[event] = self.listeners[event] or {}
    table.insert(self.listeners[event], fn)
    if event ~= "world" then self.watched = true end -- only these need the player's inventories counted
    return self
end
local function tell(item, event, ...)
    for _, fn in ipairs(item.listeners[event] or {}) do try(("'%s' of %s"):format(event, item.name), fn, ...) end
end

-- Finding --------------------------------------------------------------------------------------------------------------------------------
local function handle(path, entry)
    local name = path:match("([^/%.]+)$")
    local key = name:lower()
    if not handles[key] then handles[key] = setmetatable({ name = name, path = path:match("^[^%.]+"), listeners = {}, mod = entry and entry.mod }, Item) end
    return handles[key]
end

-- A modded item by name, or any item by its full path, such as "/Game/Data/Assets/Materials/DA_Material_Iron".
function Items.get(name)
    local e = byName[name:lower()]
    if e then return e end
    if name:sub(1, 1) == "/" then return handle(name) end
    error("no mod declares an item called '" .. name .. "'. For one of the game's own items, give its full path.", 2)
end

-- Every declared item, or those of one mod.
function Items.all(mod)
    local out = {}
    for _, i in ipairs(Items.declared) do if not mod or i.mod == mod then out[#out + 1] = i end end
    return out
end

-- Called by the loader for every mod, before its mod.lua runs.
function Items.declare(mod, dir)
    local f = io.open(dir .. "items.json", "r")
    if not f then return end
    local text = f:read("a") f:close()
    local doc, err = Json(text)
    if type(doc) ~= "table" or type(doc.items) ~= "table" then error("items.json: " .. (err or "no list called items"), 0) end
    for _, e in ipairs(doc.items) do
        if type(e.asset) ~= "string" or not e.asset:match("^/Game/.+/[^/%.]+$") then error("items.json: an item needs an asset like /Game/MyMod/DA_MyItem", 0) end
        local key = e.asset:match("([^/]+)$"):lower()
        if byName[key] then error(("items.json: %s is already declared by %s"):format(key, byName[key].mod), 0) end
        local i = handle(e.asset, { mod = mod })
        i.mod, i.autoUnlock = mod, e.unlock == true
        byName[key] = i
        Items.declared[#Items.declared + 1] = i
    end
end

-- Running --------------------------------------------------------------------------------------------------------------------------------
local lastPlayer, checked
local function look()
    local pc = Items.player()
    if not pc then return end
    local id = pc:GetAddress()
    local fresh = id ~= lastPlayer       -- a save was loaded: what is there now is the starting point, not news
    lastPlayer = id
    if not checked then
        checked = true
        local missing = {}
        for _, i in ipairs(Items.declared) do
            local list = try("checking " .. i.name, i.listed, i)
            log("items: %s (%s): %s", i.name, i.mod, list and "known to the game as " .. list or "NOT in the game's catalogue")
            if not list then missing[#missing + 1] = i.name end
        end
        Items.problems = missing
        if #missing > 0 then log("items: run sync-items.ps1 with the game closed, then start the game. Until then saves forget: %s", table.concat(missing, ", ")) end
    end
    for _, i in pairs(handles) do
        if i.autoUnlock and (fresh or not i.unlocked) then i.unlocked = try("unlocking " .. i.name, i.unlock, i) end
        if i.watched then
            local n = try("counting " .. i.name, i.count, i)
            local worn = (i.listeners.worn and try("looking for " .. i.name, i.count, i, "worn") or 0) > 0
            if n and not fresh and i.n then
                if n > i.n then tell(i, "gained", n, i.n) elseif n < i.n then tell(i, "lost", n, i.n) end
                if worn ~= i.isWorn then tell(i, "worn", worn) end
            elseif worn and i.listeners.worn then tell(i, "worn", true) end
            i.n, i.isWorn = n or i.n, worn
        end
    end
end
local function world()                             -- one pass over the world for every item that has "world" listeners
    local want, lists = {}, {}
    for _, i in pairs(handles) do
        if i.listeners.world then
            local d = try("loading " .. i.name, i.asset, i)
            if d then local l = {} want[d:GetAddress()] = l lists[i] = l end
        end
    end
    if not next(want) then return end
    scan(want)
    for i, l in pairs(lists) do
        local seen = {}
        for _, a in ipairs(l) do
            local k = a:GetAddress()
            seen[k] = true
            if not (i.seen and i.seen[k]) then tell(i, "world", a) end
        end
        i.seen = seen
    end
end

function Items.start(menu)
    Menu, log = menu, menu.log
    menu.items = Items
end
-- After the mods have loaded. Nothing runs if no mod uses items.
function Items.run()
    if not next(handles) then return end
    local nextWorld = 0
    LoopInGameThreadWithDelay(math.floor(LOOK * 1000), function()
        local now = os.clock()
        try("looking at the player", look)
        if now >= nextWorld then nextWorld = now + WORLD try("looking at the world", world) end
    end)
end

return Items
