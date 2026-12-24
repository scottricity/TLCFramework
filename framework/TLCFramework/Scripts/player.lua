-- Menu.player: the robot the player is. Documented in framework/API.md.
-- Every call answers nil (or false) when there is no player, e.g. in the main menu. Classes read with tools/reflect/sigs.py on 2026-12-18.
local Game = require("game")
local Player = {}
local valid, is, try, vec, V = Game.valid, Game.is, Game.try, Game.vec, Game.V

-- EVoyageSurvivalAttributeType, read from the executable. "charge" is the battery.
local ATTRIBUTES = { temperature = 1, nutrition = 2, hydration = 3, oxygen = 4, radiation = 5, fever = 6, hypothermia = 7, health = 8,
    stamina = 9, charge = 10, pressure = 12, level = 13 }
Player.ATTRIBUTES = ATTRIBUTES

local function body() return Game.character() end
local function survival()
    local _, pc = Game.pawn()
    if not is(pc, "VoyagePlayerController") then return nil end
    local s = pc:GetSurvivalComponent()                                                -- AVoyagePlayerController::GetSurvivalComponent
    if is(s, "VoyageSurvivalComponent") then return s end
end
local function kind(name)
    local k = ATTRIBUTES[name]
    if not k then error("unknown attribute '" .. tostring(name) .. "'; see Menu.player.ATTRIBUTES", 3) end
    return k
end

-- Where and how --------------------------------------------------------------------------------------------------------------------------
function Player.location()
    local p = body()
    if p then return vec(p:K2_GetActorLocation()) end
end
-- Which way the body faces: { pitch =, yaw =, roll = } in degrees. For where the eyes look, see Menu.game.camera.
function Player.rotation()
    local p = body()
    if not p then return nil end
    local r = p:K2_GetActorRotation()
    return { pitch = r.Pitch, yaw = r.Yaw, roll = r.Roll }
end
-- { alive, swimming, inWater, submerged, depth, onLadder, busy, grabbing, charging, vehicle }: depth is how deep the body is under
-- water in cm, vehicle the kind of vehicle driven ("BP_JetSki_C") or nil.
function Player.state()
    local p = body()
    if not p then return nil end
    return try("reading the player's state", function()
        local v = p:GetPossessedVehicle()                                              -- AVoyageBaseCharacter
        return { alive = p:IsAlive(), swimming = p:IsSwimming(), inWater = p:IsInWater(), submerged = p:IsSubmerged(), depth = p:GetImmersionDepth(),
            onLadder = p:IsUsingLadder(), busy = p:IsBusy(), grabbing = p:IsGrabbingObject(), charging = p:IsWirelessCharging(),
            vehicle = valid(v) and Game.kind(v) or nil }
    end)
end
function Player.alive()
    local p = body()
    return p ~= nil and try("asking whether the player lives", function() return p:IsAlive() end) == true
end
-- The vehicle the player drives, or nil. Do not keep it.
function Player.vehicle()
    local p = body()
    local v = p and try("finding the vehicle", function() return p:GetPossessedVehicle() end)
    if valid(v) then return v end
end
-- What the player carries in the hands with the grabber: the component and its actor, or nil.
function Player.holding()
    local p = body()
    local c = p and try("finding what is held", function() return p:GetGrabbedObject() end)      -- returns UPrimitiveComponent
    if not valid(c) then return nil end
    local owner = c:GetOwner()
    return c, valid(owner) and owner or nil
end
-- Moves the player to a place the game finds safe near `to`. yaw in degrees, the present one if left out. False if the game refuses.
function Player.teleport(to, yaw)
    local p = body()
    if not p then return false end
    return try("moving the player", function()
        local here, r = p:K2_GetActorLocation(), p:K2_GetActorRotation()
        -- AVoyageBaseCharacter::SafeTeleport(Vector Desired, Rotator, Vector ReachableFrom, AActor Ignore)
        return p:SafeTeleport(V(to), { Pitch = 0, Yaw = yaw or r.Yaw, Roll = 0 }, { X = here.X, Y = here.Y, Z = here.Z }, p)
    end) == true
end

-- Health, battery and the other gauges ---------------------------------------------------------------------------------------------------
-- value, max, min of one of Menu.player.ATTRIBUTES ("health", "charge", "oxygen" ...); nil if the player does not have it.
function Player.attribute(name)
    local s, k = survival(), kind(name)
    if not s then return nil end
    return try("reading " .. name, function()
        local v = {}
        if not s:GetAttribute(k, v) then return nil end                                -- (EVoyageSurvivalAttributeType, out FVoyageSurvivalValue)
        return v.Value, v.MaxValue, v.MinValue
    end)
end
-- All of them: { health = { value =, max =, min = }, ... }.
function Player.attributes()
    local out = {}
    for name in pairs(ATTRIBUTES) do
        local value, max, min = Player.attribute(name)
        if value then out[name] = { value = value, max = max, min = min } end
    end
    return out
end
function Player.health() return Player.attribute("health") end
function Player.charge() return Player.attribute("charge") end
-- Sets a gauge to a value, or changes it by an amount. The game keeps it within its own limits. True if the game took it.
function Player.set(name, value)
    local s, k = survival(), kind(name)
    return s ~= nil and try("setting " .. name, function() return s:SetAttributeValue(k, value, true) end) == true   -- (Enum, Float, Bool bNotifyChanged)
end
function Player.add(name, amount)
    local s, k = survival(), kind(name)
    return s ~= nil and try("changing " .. name, function() return s:AddAttributeValue(k, amount, true) end) == true
end

-- Carrying, level, time played ------------------------------------------------------------------------------------------------------------
-- carried, most: the weight of what the player carries and what the game allows, as the game counts them.
function Player.weight()
    local p = body()
    if p then return try("reading the weight", function() return p:GetTotalCarriedWeight(), p:GetMaxCarriedWeight() end) end
end
-- Lets the player carry more: Player.carry("MyMod", 50) adds 50 under that name, Player.carry("MyMod") takes it away again.
-- Whether it outlasts loading a save is not known, so set it again on Menu.game.on("ready"); doing so twice does no harm.
function Player.carry(key, amount)
    local p = body()
    if not p then return false end
    return try("changing what the player can carry", function()
        local name = FName(tostring(key))
        if p:HasCarryExtraCapability(name) then p:RemoveCarryExtraCapability(name) end  -- AVoyageCharacter, (Name InKey)
        if amount and amount ~= 0 then return p:AddCarryExtraCapability(name, amount) end
        return true
    end) == true
end
function Player.level()
    local _, pc = Game.pawn()
    local l = Game.lib("VoyageGameplayBlueprintFunctionLibrary")
    if l and is(pc, "PlayerController") then return try("reading the level", function() return l:GetLevelFromController(pc) end) end
end
-- As the save counts it (the game's GetPlaytime).
function Player.playtime()
    local _, pc = Game.pawn()
    local s = pc and pc.PlayerState
    if is(s, "VoyagePlayerState") then return try("reading the time played", function() return s:GetPlaytime() end) end
end
-- One of the player's own inventories, to hand to Menu.storage: "bag", "worn", "holster" or "vault" (what is unlocked for building).
local BAGS = { bag = "WeightInventory", worn = "EquipmentComponent", holster = "WeaponHolsterComponent", vault = "VaultInventory" }
function Player.inventory(which)
    local p = body()
    local c = p and p[BAGS[which or "bag"] or which]
    if is(c, "VoyageBaseInventoryComponent") then return c end
end

-- Events ----------------------------------------------------------------------------------------------------------------------------------
-- Player.on("died", fn())            the player died
-- Player.on("revived", fn())         and is back
-- Player.on("hurt", fn(lost, now))   health went down since the last look (twice a second), by any cause
-- Player.on("vehicle", fn(kind))     got into a vehicle (its kind, "BP_JetSki_C") or out of one (nil)
local listeners = { died = {}, revived = {}, hurt = {}, vehicle = {} }
local was, watching = {}, false
local function tell(event, ...)
    for _, fn in ipairs(listeners[event]) do try("a listener for '" .. event .. "'", fn, ...) end
end
local function look(pc, fresh)
    if not pc then was = {} return end
    local alive = Player.alive()
    local health = #listeners.hurt > 0 and Player.attribute("health") or nil
    local vehicle
    if #listeners.vehicle > 0 then local v = Player.vehicle() vehicle = v and Game.kind(v) or false end
    if not fresh and was.alive ~= nil then                 -- what is there when a save has just been loaded is not news
        if was.alive and not alive then tell("died") elseif alive and not was.alive then tell("revived") end
        if health and was.health and health < was.health - 0.001 then tell("hurt", was.health - health, health) end
        if vehicle ~= nil and was.vehicle ~= nil and vehicle ~= was.vehicle then tell("vehicle", vehicle or nil) end
    end
    was = { alive = alive, health = health, vehicle = vehicle }
end
function Player.on(event, fn)
    if not listeners[event] then error("unknown player event '" .. tostring(event) .. "'", 2) end
    table.insert(listeners[event], fn)
    if not watching then watching = true Game.watch("the player", look) end
end

function Player.start(menu) menu.player = Player end

return Player
