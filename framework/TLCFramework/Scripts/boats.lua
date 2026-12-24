-- Menu.boats and Menu.modules: the player's ships, and the machines ("modules") on them and elsewhere.
-- Documented in framework/API.md. Classes read with tools/reflect/sigs.py on 2026-12-18. Finding the boat, its controls' values, its tanks
-- and its anchors are done the way Autopilot and Ship Guard have done them in the game.
local Game = require("game")
local Boats, Modules = {}, {}
local valid, is, try, vec, unwrap = Game.valid, Game.is, Game.try, Game.vec, Game.unwrap

-- EModuleResourceType
local RESOURCES = { electricity = 0, petrol = 1, oil = 2, saltWater = 3, freshWater = 4, physicalEnergy = 5, data = 6, methane = 10, oxygen = 11,
    steam = 12, worker = 13, mooring = 15, diesel = 16, carbonDioxide = 17, heat = 18 }
Boats.RESOURCES, Modules.RESOURCES = RESOURCES, RESOURCES
local function resource(name)
    local k = RESOURCES[name]
    if not k then error("unknown resource '" .. tostring(name) .. "'; see Menu.boats.RESOURCES", 3) end
    return k
end

-- Boats -----------------------------------------------------------------------------------------------------------------------------------
-- Every boat that is loaded. Ask again each time; never keep a boat between frames (use Menu.game.path to remember which one).
function Boats.all() return Game.all("VoyageBoatPawn") end
-- The boat nearest to a place (the player's, if left out), at most `within` cm away over the ground (6000), and how far it is.
function Boats.nearest(at, within)
    if not at then
        local p = Game.pawn()
        if not p then return nil end
        at = vec(p:K2_GetActorLocation())
    end
    local best, near = nil, within or 6000
    for _, b in ipairs(Boats.all()) do
        local l = b:K2_GetActorLocation()
        local d = math.sqrt((l.X - at[1]) ^ 2 + (l.Y - at[2]) ^ 2)
        if d < near then best, near = b, d end
    end
    if best then return best, near end
end
-- The boat the player is on or next to.
function Boats.mine() return (Boats.nearest()) end
-- The boat an actor belongs to: the boat itself, something fixed to it, or a module the game counts as part of it. nil otherwise.
function Boats.of(actor)
    if not is(actor, "Actor") then return nil end
    if is(actor, "VoyageBoatPawn") then return actor end
    if is(actor, "Pawn") then return nil end
    return try("finding the boat of something", function()
        local up = actor
        for _ = 1, 12 do
            up = up:GetAttachParentActor()
            if not valid(up) then break end
            if is(up, "VoyageBoatPawn") then return up end
        end
        local m, world, utils = Modules.of(actor), actor:GetWorld(), Game.lib("VoyageGameUtils")
        if m and utils and is(world, "World") then
            local b = utils:FindBoat(world, m)                                         -- (UWorld, UVoyageModuleComponent): a wrong type crashes the game
            if is(b, "VoyageBoatPawn") then return b end
        end
    end)
end
-- { kind, path, at, yaw, speed, steering, throttle, enginePower, anchored }: speed in m/s over the ground, steering and throttle -1..1 as
-- the boat follows them right now, anchored true while the anchors are down.
function Boats.read(boat)
    if not is(boat, "VoyageBoatPawn") then return nil end
    return try("reading a boat", function()
        local v, r = boat:GetVelocity(), boat:K2_GetActorRotation()
        return { kind = Game.kind(boat), path = Game.path(boat), at = vec(boat:K2_GetActorLocation()), yaw = r.Yaw,
            speed = math.sqrt(v.X ^ 2 + v.Y ^ 2) / 100, steering = boat:GetSteeringActual(), throttle = boat:GetThrottleActual(),
            enginePower = boat:GetTotalEnginePower(), anchored = boat.AnchorsDropped == true }
    end)
end
-- have, most of a resource on board ("electricity", "diesel", "petrol", "methane" ...: Menu.boats.RESOURCES), all tanks and batteries together.
function Boats.resource(boat, name)
    local k = resource(name)
    if not is(boat, "VoyageBoatPawn") then return nil end
    return try("reading a boat's tanks", function() return boat:GetModuleResourcesAvailable(k), boat:GetModuleMaxResources(k) end)
end
-- Drops (true) or lifts (false) the anchors. Returns whether they are down afterwards.
function Boats.anchors(boat, down)
    if not is(boat, "VoyageBoatPawn") then return nil end
    return try("working the anchors", function()
        if down and not boat.AnchorsDropped then boat:DropAnchors() elseif not down and boat.AnchorsDropped then boat:LiftAnchors() end
        return boat.AnchorsDropped == true
    end)
end
-- The modules on a boat (components; read them with Menu.modules.read).
function Boats.modules(boat)
    local list = {}
    if not is(boat, "VoyageBoatPawn") then return list end
    try("listing a boat's modules", function()
        local out = {}
        boat:GetAllModules(out)                                                        -- (out Array of UVoyageModuleComponent)
        for _, m in pairs(out) do
            m = unwrap(m)
            if is(m, "VoyageModuleComponent") then list[#list + 1] = m end
        end
    end)
    return list
end

-- Modules ---------------------------------------------------------------------------------------------------------------------------------
-- The module of an actor (a machine, a battery, an engine, a container with power ...), or nil.
function Modules.of(actor)
    local l = Game.lib("VoyageMiscBlueprintFunctionLibrary")
    if not l or not is(actor, "Actor") then return nil end
    local m = try("finding a module", function() return l:GetModuleFromActor(actor) end)                  -- (AActor) -> UVoyageModuleComponent
    if is(m, "VoyageModuleComponent") then return m end
end
-- { item, owner, power, broken, durability, maxDurability }: item is the name of the game's item for it, owner the kind of actor it
-- sits on, power whether it has power now.
function Modules.read(module)
    if not is(module, "VoyageModuleComponent") then return nil end
    return try("reading a module", function()
        local item, owner = module:GetItemData(), module:GetOwner()
        return { item = valid(item) and item:GetFName():ToString() or nil, owner = valid(owner) and Game.kind(owner) or nil,
            power = module:HasPower(), broken = module:IsBroken(), durability = module:GetDurability(), maxDurability = module:GetMaxDurability() }
    end)
end
-- have, most of a resource in one module.
function Modules.amount(module, name)
    local k = resource(name)
    if not is(module, "VoyageModuleComponent") then return nil end
    return try("reading a module's resources", function() return module:GetResourceAmount(k), module:GetMaxResourceAmount(k) end)
end

function Boats.start(menu) menu.boats, menu.modules = Boats, Modules end

return Boats
