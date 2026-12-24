-- Runs the game API (Menu.game, .player, .world, .map, .boats, .modules, .storage, .quests, .damage) against a fake game that stops on a
-- wrong type, the way the real one crashes. Usage: lua api_test.lua <TLCFramework/Scripts folder>
package.path = arg[1] .. "/?.lua;" .. package.path
local logs, crashes, loops, hooks, finds = {}, {}, {}, {}, {}
local function check(ok, what) if not ok then print(table.concat(logs, "\n")) print(table.concat(crashes, "\n")) error("FAILED: " .. what, 2) end print("ok  " .. what) end

-- Objects of the fake game -------------------------------------------------------------------------------------------------------------
local SUPER = { VoyagePlayerController = "PlayerController", PlayerController = "Controller", Controller = "Actor", Pawn = "Actor", Character = "Pawn",
    VoyageBaseCharacter = "Character", VoyageCharacter = "VoyageBaseCharacter", VoyageVehiclePawn = "Pawn", VoyageBoatPawn = "VoyageVehiclePawn",
    VoyageModuleActor = "Actor", VoyageDynamicMeshActor = "Actor", PlayerState = "Actor", VoyagePlayerState = "PlayerState", PlayerCameraManager = "Actor",
    VoyageModuleComponent = "ActorComponent", VoyageDestructibleObjectComponent = "ActorComponent", VoyageSurvivalComponent = "ActorComponent",
    VoyageBaseInventoryComponent = "ActorComponent", PrimitiveComponent = "ActorComponent", VoyageItemPart = "VoyageItem", VoyageItem = "DataAsset" }
local function isa(class, want) while class do if class == want then return true end class = SUPER[class] end return false end
local none = { IsValid = function() return false end }
local ids = 0
local function object(class, name, t)
    t = t or {}
    ids = ids + 1
    local id = ids
    t.class = class
    t.IsValid = function() return not t.dead end
    t.IsA = function(_, c) return isa(class, c.class) end
    t.GetClass = function() return { GetFName = function() return { ToString = function() return t.kind or class end } end } end
    t.GetFName = function() return { ToString = function() return name end } end
    t.GetFullName = function() return class .. " /Game/World." .. name end
    t.GetAddress = function() return id end
    return t
end
-- What the real game does with a wrong object: it crashes, and pcall does not help. Here it is written down, and the test fails on it.
local function need(o, class, where)
    if type(o) ~= "table" or not o.class or not isa(o.class, class) then
        crashes[#crashes + 1] = ("%s wanted a %s and got %s"):format(where, class, type(o) == "table" and tostring(o.class) or tostring(o))
        error("the game would crash in " .. where, 0)
    end
end
local function point(v, where)
    if type(v) ~= "table" or type(v.X) ~= "number" or type(v.Y) ~= "number" then crashes[#crashes + 1] = where .. " got no place" error("no place in " .. where, 0) end
end
local function name(n, where)
    if type(n) ~= "table" or not n.fname then crashes[#crashes + 1] = where .. " wanted an FName" error("no FName in " .. where, 0) end
    return n.fname
end
local function str(s) return { ToString = function() return s end } end
FName = function(s) assert(type(s) == "string") return { fname = s, ToString = function() return s end } end
FText = function(s) assert(type(s) == "string", "FText needs a string") return { text = s, ToString = function() return s end } end
local function wrapped(o) return { get = function() return o end } end

-- The world: one robot on a barge, a jet ski, two containers, some weather.
local world = object("World", "World")
local live, missing, classes, libs = {}, {}, {}, {}
local function add(o) live[#live + 1] = o return o end
local function actor(class, n, t)
    t = object(class, n, t)
    t.at, t.rot = t.at or { X = 0, Y = 0, Z = 0 }, t.rot or { Pitch = 0, Yaw = 0, Roll = 0 }
    t.GetWorld = function() return world end
    t.K2_GetActorLocation = function() return t.at end
    t.K2_GetActorRotation = function() return t.rot end
    t.GetAttachParentActor = function() return t.parent or none end
    t.GetOwner = function() return t.owner or none end
    t.GetInstigatorController = function() return t.instigator or none end
    t.GetComponentByClass = function(_, c)
        if type(c) ~= "table" or not c.class or c.IsA then crashes[#crashes + 1] = "GetComponentByClass wanted a class" error("crash", 0) end
        return c.class == "VoyageDestructibleObjectComponent" and t.part or none
    end
    if t.Controller == nil then t.Controller = none end
    return t
end
function StaticFindObject(path)
    finds[path] = (finds[path] or 0) + 1
    local lib = path:match("Default__(.+)$")
    if lib then return libs[lib] or none end
    local class = path:match("^/Script/[^%.]+%.(.+)$")
    if not class or missing[class] then return none end
    classes[class] = classes[class] or { class = class, IsValid = function() return true end }
    return classes[class]
end
function FindAllOf(class)
    local t = {}
    for _, o in ipairs(live) do if not o.dead and isa(o.class, class) then t[#t + 1] = o end end
    return #t > 0 and t or nil
end
function LoopInGameThreadWithDelay(ms, f) assert(ms == 500) loops[#loops + 1] = f end
function RegisterHook(path, f) hooks[path] = f end

-- items and inventories
local iron, cell = object("VoyageItem", "DA_Material_Iron"), object("VoyageItemPart", "DA_Part_BatteryCell")
local function inventory(n, owner, limit, title)
    local inv = object("VoyageBaseInventoryComponent", n, { slots = {} })
    local function count(a) local s = 0 for _, x in ipairs(inv.slots) do if x.item == a then s = s + x.n end end return s end
    inv.GetOwner = function() return owner or none end
    inv.GetInventoryName = function() return str(title or "") end
    inv.GetNumItems = function(_, a) need(a, "VoyageItem", "GetNumItems") return count(a) end
    inv.CanAddItem = function(_, a) need(a, "VoyageItem", "CanAddItem") local s = 0 for _, x in ipairs(inv.slots) do s = s + x.n end return s < limit end
    inv.AddItem = function(_, a, d, stack, notify)
        need(a, "VoyageItem", "AddItem") assert(stack == true and notify == true and d.ItemCount == 1)
        for _, x in ipairs(inv.slots) do if x.item == a then x.n = x.n + 1 return end end
        inv.slots[#inv.slots + 1] = { item = a, n = 1 }
    end
    inv.RemoveItem = function(_, a, k, slot, notify)
        need(a, "VoyageItem", "RemoveItem") assert(slot == -1 and notify == true and k <= count(a) and k > 0)
        for _, x in ipairs(inv.slots) do if x.item == a then local t = math.min(x.n, k) x.n, k = x.n - t, k - t end end
    end
    inv.Items = { ForEach = function(_, fn)
        for i, x in ipairs(inv.slots) do
            fn(wrapped(i - 1), wrapped({ AssetName = str(x.item:GetFName():ToString()), Data = { ItemCount = x.n, Flags = 0 } }))
        end
    end }
    return add(inv)
end

-- the boat with a battery module and a health part
local boat = add(actor("VoyageBoatPawn", "Barge_1", { kind = "BP_Boat_Barge_C", at = { X = 1000, Y = 0, Z = 0 }, rot = { Pitch = 0, Yaw = 90, Roll = 0 }, AnchorsDropped = true }))
boat.GetVelocity = function() return { X = 300, Y = 400, Z = 50 } end
boat.GetSteeringActual, boat.GetThrottleActual, boat.GetTotalEnginePower = function() return -0.25 end, function() return 0.5 end, function() return 120 end
boat.GetModuleResourcesAvailable = function(_, k) assert(math.type(k) == "integer") return k == 0 and 40 or 0 end
boat.GetModuleMaxResources = function(_, k) return k == 0 and 100 or 0 end
boat.DropAnchors, boat.LiftAnchors = function() boat.AnchorsDropped = true end, function() boat.AnchorsDropped = false end
local part = object("VoyageDestructibleObjectComponent", "Hull", { Health = 400 })
part.TakeDamage = function(_, d, force) assert(force == true and math.type(d) == "float", "TakeDamage takes a float and true") part.Health = part.Health - d end
boat.part = part
local batteryActor = add(actor("VoyageModuleActor", "Battery_1", { kind = "BP_Module_Battery_C", parent = boat }))
local battery = object("VoyageModuleComponent", "Module", { boat = boat })
battery.GetItemData, battery.GetOwner = function() return cell end, function() return batteryActor end
battery.HasPower, battery.IsBroken, battery.GetDurability, battery.GetMaxDurability = function() return true end, function() return false end, function() return 80 end, function() return 100 end
battery.GetResourceAmount, battery.GetMaxResourceAmount = function(_, k) return k == 0 and 40 or 0 end, function(_, k) return k == 0 and 100 or 0 end
batteryActor.module = battery
boat.GetAllModules = function(_, out) out[1] = wrapped(battery) end
local shore = add(actor("VoyageModuleActor", "Pump_1", { kind = "BP_Module_Pump_C" }))        -- a module that is not on a boat
shore.module = object("VoyageModuleComponent", "Module")
local crate = add(actor("VoyageDynamicMeshActor", "Crate_1", { kind = "BP_Crate_C", parent = boat }))
local box1, box2 = inventory("Box1", crate, 50, "Spare parts"), inventory("Box2", shore, 50)
box1.slots = { { item = iron, n = 7 }, { item = cell, n = 0 }, { item = cell, n = 2 } }
box2.slots = { { item = iron, n = 5 } }

-- the player
local survival = object("VoyageSurvivalComponent", "Survival", { values = { [8] = { Value = 75, MaxValue = 100, MinValue = 0 }, [10] = { Value = 300, MaxValue = 500, MinValue = 0 } } })
survival.GetAttribute = function(_, k, out) assert(math.type(k) == "integer") local v = survival.values[k] if not v then return false end for a, b in pairs(v) do out[a] = b end return true end
survival.SetAttributeValue = function(_, k, v, notify) assert(notify == true) if not survival.values[k] then return false end survival.values[k].Value = math.min(v, survival.values[k].MaxValue) return true end
survival.AddAttributeValue = function(_, k, v, notify) assert(notify == true) if not survival.values[k] then return false end survival.values[k].Value = survival.values[k].Value + v return true end
local function robot()
    local r = actor("VoyageCharacter", "Robot", { kind = "BP_FirstPersonCharacter_New_C", at = { X = 100, Y = 200, Z = 90 }, rot = { Pitch = 0, Yaw = 30, Roll = 0 }, alive = true, extra = {} })
    r.IsAlive, r.IsSwimming, r.IsInWater, r.IsSubmerged = function() return r.alive end, function() return false end, function() return true end, function() return false end
    r.GetImmersionDepth, r.IsUsingLadder, r.IsBusy, r.IsGrabbingObject, r.IsWirelessCharging = function() return 12 end, function() return false end, function() return false end, function() return r.held ~= nil end, function() return false end
    r.GetPossessedVehicle, r.GetGrabbedObject = function() return r.vehicle or none end, function() return r.held or none end
    r.GetTotalCarriedWeight, r.GetMaxCarriedWeight = function() return 35 end, function() local s = 60 for _, v in pairs(r.extra) do s = s + v end return s end
    r.HasCarryExtraCapability = function(_, k) return r.extra[name(k, "HasCarryExtraCapability")] ~= nil end
    r.AddCarryExtraCapability = function(_, k, v) assert(not r.extra[name(k, "AddCarryExtraCapability")], "added twice") r.extra[k.fname] = v return true end
    r.RemoveCarryExtraCapability = function(_, k) r.extra[name(k, "RemoveCarryExtraCapability")] = nil return true end
    r.SafeTeleport = function(_, to, rot, from, ignore)
        point(to, "SafeTeleport") point(from, "SafeTeleport") need(ignore, "Actor", "SafeTeleport") assert(type(rot.Yaw) == "number")
        if to.Z < -1000 then return false end
        r.at, r.rot = to, rot return true
    end
    r.WeightInventory = inventory("Bag", r, 20)
    r.VaultInventory = none
    return r
end
local function player()
    local r = robot()
    local pc = add(actor("VoyagePlayerController", "PC", { Player = object("LocalPlayer", "Local"), Pawn = r, EnterMessageSubClass = StaticFindObject("/Script/Voyage.MessageWidget") }))
    pc.PlayerState = object("VoyagePlayerState", "State", { GetPlaytime = function() return 3600 end })
    pc.GetSurvivalComponent = function() return survival end
    pc.PlayerCameraManager = object("PlayerCameraManager", "Camera", { GetCameraLocation = function() return { X = 100, Y = 200, Z = 160 } end,
        GetCameraRotation = function() return { Pitch = 0, Yaw = 0, Roll = 0 } end, GetFOVAngle = function() return 90 end })
    return pc, r
end

-- subsystems, each with a default object that must never be used
local function subsystem(class, t)
    add(object(class, "Default__" .. class))
    return add(object(class, class .. "_0", t))
end
local weather = { Climate = { Temperature = 12, MinTemp = 4, MaxTemp = 18, Precipitation = 0.5, Thunder = 0, CloudCoverage = 0.8, FogDensity = 0.1 },
    Wind = { Direction = 270, SpeedInKm = 30 }, Time = { TimeOfDay = 22, Sunrise = 6, Sunset = 20, DayDuration = 1200, NightDuration = 600 } }
subsystem("VoyageWeatherSubsystem", { CurrentWorldState = weather,
    GetWeather = function(_, p, c, w, waves) point(p, "GetWeather") assert(type(waves) == "table") for k, v in pairs(weather.Climate) do c[k] = v + (k == "Temperature" and 1 or 0) end for k, v in pairs(weather.Wind) do w[k] = v end return true end,
    GetWind = function(_, p, out) point(p, "GetWind") out.X, out.Y, out.Z = 500, 0, 0 return true end,
    GetSunDirection = function() return { X = 0, Y = 0.6, Z = -0.8 } end })
subsystem("VoyageTemperatureSubsystem", { GetTemperatureAt = function(_, p) point(p, "GetTemperatureAt") return 11 end,
    GetAmbientTemperatureAt = function(_, p) point(p, "GetAmbientTemperatureAt") return 10 end, GetFeltTemperatureAt = function(_, p) point(p, "GetFeltTemperatureAt") return 7 end })
local seabed = subsystem("VoyageSeabedSubsystem", { GetWaterDepthAt = function(_, p) point(p, "GetWaterDepthAt") return 2500 end })
local places = { wp = { kind = 3, at = { X = 9000, Y = 100, Z = 0 }, title = "Waypoint" }, isle = { kind = 5, at = { X = 500, Y = 500, Z = 0 }, title = "Rusty Isle" } }
subsystem("VoyageLocatorSubsystem", {
    FindClosestLocator = function(_, p, out, k) point(p, "FindClosestLocator") assert(type(out) == "table" and math.type(k) == "integer") for id, pl in pairs(places) do if pl.kind == k then return str(id) end end return str("") end,
    GetLocatorWorldLocation = function(_, id) assert(type(id) == "string") return places[id] and places[id].at or { X = 0, Y = 0, Z = 0 } end,
    GetLocatorProperties = function(_, id, out) assert(type(id) == "string") local pl = places[id] if not pl then return false end out.Name, out.DisplayName, out.Group = str(id), str(pl.title), str("Islands") return true end,
    IsLocationInWater = function(_, p) point(p, "IsLocationInWater") return p.Z < 0 end,
    IsLocationInside = function(_, p, ignore) point(p, "IsLocationInside") assert(type(ignore) == "table") return false end })
subsystem("VoyageSpawnerSubsystem", { GetLocationLightAmount = function(_, p) point(p, "GetLocationLightAmount") return 0.25 end })
local icons = { { IconId = FName("Icon_Anchor"), Location = { X = 100, Y = 200 } } }
subsystem("VoyageMapIconSubsystem", {
    GetIcons = function() local t = {} for i, x in ipairs(icons) do t[i] = wrapped(x) end return t end,
    AddIcon = function(_, id, p) name(id, "AddIcon") point(p, "AddIcon") icons[#icons + 1] = { IconId = id, Location = p } return #icons - 1 end,
    RemoveIcon = function(_, i) assert(math.type(i) == "integer") if not icons[i + 1] then return false end table.remove(icons, i + 1) return true end })
local saves = 0
subsystem("VoyageGameStateSubsystem", { IsPlaying = function() return true end, AllowSaveGame = function() return saves < 1 end, RequestAutoSaveGame = function() saves = saves + 1 return true end })
subsystem("VoyageLootSubsystem", {
    GetInventoriesInArea = function(_, p, range, out, clear) point(p, "GetInventoriesInArea") assert(type(range) == "number" and clear == true) out[1], out[2] = wrapped(box1), wrapped(box2) end,
    GetNumItemsInNearbyInventories = function(_, p, range, a, include, n)
        point(p, "GetNumItemsInNearbyInventories") need(a, "VoyageItem", "GetNumItemsInNearbyInventories") assert(type(include) == "table" and type(n) == "table")
        return box1:GetNumItems(a) + box2:GetNumItems(a)
    end,
    RemoveItemsInNearbyInventories = function(_, p, range, a, include, k)
        point(p, "RemoveItemsInNearbyInventories") need(a, "VoyageItem", "RemoveItemsInNearbyInventories") assert(math.type(k) == "integer" and k > 0)
        for _, b in ipairs({ box1, box2 }) do local t = math.min(b:GetNumItems(a), k) if t > 0 then b:RemoveItem(a, t, -1, true) k = k - t end end
        return 0
    end })
local variables = {}
local quest = object("VoyageQuest", "Q_FixTheBoat")
subsystem("VoyageQuestSubsystem", {
    GetQuestVariable = function(_, k, d) assert(math.type(d) == "integer") local v = variables[name(k, "GetQuestVariable")] if v == nil then return d end return v end,
    HasQuestVariable = function(_, k) return variables[name(k, "HasQuestVariable")] ~= nil end,
    SetQuestVariable = function(_, k, v) assert(math.type(v) == "integer", "quest variables are whole numbers") variables[name(k, "SetQuestVariable")] = v end,
    RemoveQuestVariable = function(_, k) variables[name(k, "RemoveQuestVariable")] = nil end,
    GetQuestsByStatus = function(_, pc, k, out) need(pc, "VoyagePlayerController", "GetQuestsByStatus") if k == 4 then out[1] = wrapped(quest) end return true end,
    GetNumActiveQuests = function(_, pc) need(pc, "VoyagePlayerController", "GetNumActiveQuests") return 1 end })

-- libraries
local sent = {}
libs.VoyageGameUtils = { IsValid = function() return true end,
    FindBoat = function(_, w, m) need(w, "World", "FindBoat") need(m, "VoyageModuleComponent", "FindBoat") return m.boat or none end,
    SendMessage = function(_, key, pc, class, h, b, f, primary, throttle)
        need(pc, "VoyagePlayerController", "SendMessage")
        assert(type(key) == "string" and class.class == "MessageWidget" and h.text and b.text and f.text and type(primary) == "boolean" and type(throttle) == "number")
        sent[#sent + 1] = { key = key, title = h.text, body = b.text, footer = f.text, primary = primary }
    end }
libs.VoyageMiscBlueprintFunctionLibrary = { IsValid = function() return true end,
    GetWorldTimeSeconds = function(_, w) need(w, "World", "GetWorldTimeSeconds") return 123.5 end,
    GetWaterHeightAtLocation = function(_, w, p) need(w, "World", "GetWaterHeightAtLocation") point(p, "GetWaterHeightAtLocation") return -30 end,
    GetModuleFromActor = function(_, a) need(a, "Actor", "GetModuleFromActor") return a.module or none end }
libs.VoyageBlueprintLibrary = { IsValid = function() return true end, GameGameVersion = function() return { MajorVersion = 0, MinorVersion = 11, PatchVersion = 2 } end, GetBuildNumber = function() return 4711 end }
libs.VoyageGameplayBlueprintFunctionLibrary = { IsValid = function() return true end, GetLevelFromController = function(_, pc) need(pc, "PlayerController", "GetLevelFromController") return 14 end }
libs.VoyageBlueprintQuestLibrary = { IsValid = function() return true end, GetQuestName = function(_, q) need(q, "VoyageQuest", "GetQuestName") return str("Fix the boat") end }
local wall = object("PrimitiveComponent", "Wall", { GetOwner = function() return shore end })
local traced
local function trace(ctx, a, b, ignore, hit)
    need(ctx, "Actor", "a trace") point(a, "a trace") point(b, "a trace")
    for _, i in ipairs(ignore) do need(i, "Actor", "a trace's ignore list") end
    traced = { from = a, to = b, ignore = #ignore }
    if not (a.X < 500 and b.X >= 500) then return false end                -- one wall, at x = 5 m
    hit.ImpactPoint, hit.ImpactNormal, hit.Distance = { X = 500, Y = a.Y, Z = a.Z }, { X = -1, Y = 0, Z = 0 }, 500 - a.X
    hit.Component = { Get = function() return wall end }
    return true
end
libs.KismetSystemLibrary = { IsValid = function() return true end,
    LineTraceSingle = function(_, ctx, a, b, channel, complex, ignore, debug, hit, self, c1, c2, time)
        assert(channel == 0 and complex == false and debug == 0 and self == true and c1.A == 0 and c2.A == 0 and time == 0.0) return trace(ctx, a, b, ignore, hit) end,
    SphereTraceSingle = function(_, ctx, a, b, radius, channel, complex, ignore, debug, hit, self, c1, c2, time)
        assert(radius == 25 and channel == 0 and complex == false and debug == 0 and self == true and time == 0.0) traced = nil local r = trace(ctx, a, b, ignore, hit) traced.ball = radius return r end }

-- The API ------------------------------------------------------------------------------------------------------------------------------
local Items = { load = function(path) return path == "/Game/Data/DA_Material_Iron" and iron or nil end }
local Menu = { log = function(f, ...) logs[#logs + 1] = f:format(...) end, tab = function() error("the API adds no tab") end }
local Api = require("api")
Api.start(Menu, Items)
local G, P, W, M, B, Mod, S, Q, D = Menu.game, Menu.player, Menu.world, Menu.map, Menu.boats, Menu.modules, Menu.storage, Menu.quests, Menu.damage
check(G and P and W and M and B and Mod and S and Q and D and Menu.api == Api, "every part is on Menu")
check(#loops == 0 and next(hooks) == nil, "nothing runs and nothing is hooked while no mod listens")
local function eq(a, b) if type(a) ~= "table" or type(b) ~= "table" then return a == b end for k, v in pairs(a) do if not eq(v, b[k]) then return false end end for k in pairs(b) do if a[k] == nil then return false end end return true end
local function clean(what) check(#crashes == 0 and next(G.failed) == nil, what .. ": no wrong object reached the game, nothing failed") end

-- without a player (main menu)
check(G.controller() == nil and G.pawn() == nil and G.character() == nil and G.world() == nil and G.seconds() == nil and G.camera() == nil and G.lookingAt() == nil
    and G.trace({ 0, 0, 0 }, { 900, 0, 0 }) == nil and G.message("a", "b") == false, "no player: the game part answers nothing")
check(P.location() == nil and P.rotation() == nil and P.state() == nil and P.alive() == false and P.vehicle() == nil and P.holding() == nil and P.teleport({ 0, 0, 0 }) == false
    and P.attribute("health") == nil and next(P.attributes()) == nil and P.set("health", 5) == false and P.add("health", 5) == false and P.weight() == nil
    and P.carry("x", 5) == false and P.level() == nil and P.playtime() == nil and P.inventory() == nil, "no player: the player part answers nothing")
check(W.weather() == nil and W.wind() == nil and W.temperature() == nil and W.depth() == nil and W.waterLevel() == nil and W.inWater() == nil and W.indoors() == nil
    and W.light() == nil and M.waypoint() == nil and M.nearest("boat") == nil and B.mine() == nil and #S.near() == 0 and S.count(iron) == 0 and S.take(iron, 3) == 0
    and Q.active() == 0 and #Q.list("active") == 0, "no player: nothing that needs a place or an owner is asked")
check(W.now().temperature == 12 and W.temperature({ 0, 0, 0 }).felt == 7 and #M.icons() == 1 and #B.all() == 1 and G.playing() == true, "what needs no player still answers")
Api.check()
clean("no player")
check(Api.last:find("None failed", 1, true), "the self-check runs in the main menu: " .. Api.last)

-- with a player
local pc, me = player()
check(G.controller() == pc and G.pawn() == me and G.character() == me and G.world() == world and G.seconds() == 123.5, "player, body, world and time are found")
check(G.is(me, "VoyageCharacter") and G.is(me, "Actor") and G.is(me, "/Script/Engine.Pawn") and not G.is(me, "VoyageBoatPawn") and not G.is(nil, "Actor") and not G.is(5, "Actor")
    and not G.is("x", "Actor") and not G.is({}, "Actor") and not G.is(none, "Actor"), "is: the class, its parents, and never an error")
check(G.kind(boat) == "BP_Boat_Barge_C" and G.path(boat) == "/Game/World.Barge_1" and #G.all("VoyageWeatherSubsystem") == 1 and G.one("VoyageWeatherSubsystem").class == "VoyageWeatherSubsystem"
    and not G.one("VoyageWeatherSubsystem"):GetFullName():find("Default__"), "kind, path, and default objects are never handed out")
check(eq(G.version(), { major = 0, minor = 11, patch = 2, build = 4711 }), "the game's version")
check(G.message("Autopilot", "Arrived", { id = "x", footer = "f" }) and eq(sent[1], { key = "x", title = "Autopilot", body = "Arrived", footer = "f", primary = false })
    and G.message("T", 5) and sent[2].key == "TLC_T" and sent[2].body == "5", "messages go to the game's message list")
check(G.autosave() == true and G.autosave() == false and saves == 1, "autosave only when the game allows saving")
local cam = G.camera()
check(eq(cam.at, { 100, 200, 160 }) and math.abs(cam.forward[1] - 1) < 1e-9 and math.abs(cam.forward[3]) < 1e-9 and cam.fov == 90, "the camera")
local hit = G.lookingAt()
check(hit and eq(hit.at, { 500, 200, 160 }) and hit.distance == 400 and hit.actor == shore and hit.component == wall and eq(hit.normal, { -1, 0, 0 }) and traced.ignore == 1, "looking at the wall, past the player's own body")
check(G.lookingAt(300) == nil and G.trace({ 0, 0, 0 }, { 400, 0, 0 }) == nil, "nothing within reach is nil")
hit = G.trace({ 0, 0, 0 }, { 900, 0, 0 }, { radius = 25, ignore = { boat, part, 7, none }, hitPlayer = true })
check(hit and traced.ball == 25 and traced.ignore == 1, "a ball instead of a line; only actors go on the ignore list")

check(eq(P.location(), { 100, 200, 90 }) and eq(P.rotation(), { pitch = 0, yaw = 30, roll = 0 }), "where the player is")
check(eq(P.state(), { alive = true, swimming = false, inWater = true, submerged = false, depth = 12, onLadder = false, busy = false, grabbing = false, charging = false }), "the player's state")
local v, most, least = P.attribute("health")
check(v == 75 and most == 100 and least == 0 and P.health() == 75 and P.charge() == 300 and P.attribute("oxygen") == nil, "health, battery, and a gauge the player lacks")
check(eq(P.attributes(), { health = { value = 75, max = 100, min = 0 }, charge = { value = 300, max = 500, min = 0 } }), "all gauges at once")
check(P.set("health", 500) and P.health() == 100 and P.add("health", -40) and P.health() == 60 and P.set("oxygen", 5) == false, "setting and changing a gauge")
check(not pcall(P.attribute, "mana") and not pcall(P.set, "mana", 1), "an unknown gauge is the mod's mistake and says so")
local carried, can = P.weight()
check(carried == 35 and can == 60 and P.carry("MyMod", 50) and select(2, P.weight()) == 110 and P.carry("MyMod", 20) and select(2, P.weight()) == 80 and P.carry("MyMod") and select(2, P.weight()) == 60, "carrying more, changed and taken back")
check(P.level() == 14 and P.playtime() == 3600 and P.inventory() == me.WeightInventory and P.inventory("vault") == nil, "level, time played, inventories")
check(P.teleport({ 700, 800, 90 }, 180) and eq(P.location(), { 700, 800, 90 }) and P.rotation().yaw == 180 and P.teleport({ 0, 0, -5000 }) == false and P.teleport({ 100, 200, 90 }) and P.rotation().yaw == 180, "teleport, refused by the game, and keeping the heading")
me.rot.Yaw = 30
me.held = object("PrimitiveComponent", "Ball", { GetOwner = function() return crate end })
local comp, owner = P.holding()
check(comp == me.held and owner == crate and P.state().grabbing == true, "what the player holds")
me.held = nil
clean("player")

local now = W.now()
check(now.temperature == 12 and now.coldest == 4 and now.warmest == 18 and now.rain == 0.5 and now.clouds == 0.8 and now.fog == 0.1 and now.windDirection == 270 and now.windSpeed == 30
    and now.time == 22 and now.sunrise == 6 and now.sunset == 20 and now.night == true and now.dayLength == 1200, "weather and time of day")
weather.Time.TimeOfDay = 12 check(W.now().night == false, "day") weather.Time.TimeOfDay = 3 check(W.now().night == true, "before sunrise is night")
check(W.weather().temperature == 13 and W.weather({ 5, 5, 5 }).windSpeed == 30 and W.weather().time == nil and eq(W.wind(), { 500, 0, 0 }) and eq(W.sun(), { 0, 0.6, -0.8 }), "weather, wind and sun at a place")
check(eq(W.temperature(), { air = 11, ambient = 10, felt = 7 }) and W.depth() == 2500 and W.waterLevel() == -30 and W.inWater() == false and W.inWater({ 0, 0, -50 }) == true
    and W.indoors() == false and W.light() == 0.25, "temperature, depth, water level, roof, light")
seabed.dead = true check(W.depth() == nil, "a world without the seabed service has no depth") seabed.dead = false

check(eq(M.icons(), { { index = 0, id = "Icon_Anchor", x = 100, y = 200 } }) and M.addIcon("Icon_Anchor", 5, 6) == 1 and #M.icons() == 2 and M.icons()[2].x == 5
    and M.removeIcon(0) and M.icons()[1].index == 0 and M.icons()[1].x == 5 and M.removeIcon(9) == false, "map icons: read, place, remove")
local id, where = M.nearest("waypoint")
check(id == "wp" and eq(where, { 9000, 100, 0 }) and eq(M.waypoint(), { 9000, 100, 0 }) and M.nearest("portal") == nil and eq(M.where("isle"), { 500, 500, 0 })
    and eq(M.describe("isle"), { name = "isle", title = "Rusty Isle", group = "Islands" }) and M.describe("nowhere") == nil and not pcall(M.nearest, "treasure"), "waypoint and named places")
places.wp = nil check(M.waypoint() == nil, "no waypoint set")
clean("world and map")

local mine, far = B.mine()
check(mine == boat and far == nil and select(2, B.nearest()) == math.sqrt(900 ^ 2 + 200 ^ 2) and B.nearest({ 90000, 0, 0 }) == nil and B.nearest({ 90000, 0, 0 }, 1e6) == boat, "the player's boat is the nearest within 60 m")
local info = B.read(boat)
check(info.kind == "BP_Boat_Barge_C" and info.path == "/Game/World.Barge_1" and eq(info.at, { 1000, 0, 0 }) and info.yaw == 90 and info.speed == 5 and info.steering == -0.25
    and info.throttle == 0.5 and info.enginePower == 120 and info.anchored == true, "reading a boat")
local have, full = B.resource(boat, "electricity")
check(have == 40 and full == 100 and B.resource(boat, "diesel") == 0 and not pcall(B.resource, boat, "coal"), "what is in the tanks")
check(B.anchors(boat, false) == false and boat.AnchorsDropped == false and B.anchors(boat, true) == true and B.anchors(boat, true) == true, "anchors up and down")
check(B.of(boat) == boat and B.of(crate) == boat and B.of(batteryActor) == boat and B.of(shore) == nil and B.of(me) == nil, "which boat something belongs to")
batteryActor.parent = nil check(B.of(batteryActor) == boat, "a module not fixed to the boat is still found through the game")
local mods = B.modules(boat)
check(#mods == 1 and mods[1] == battery and Mod.of(batteryActor) == battery and Mod.of(crate) == nil, "modules of a boat and of an actor")
check(eq(Mod.read(battery), { item = "DA_Part_BatteryCell", owner = "BP_Module_Battery_C", power = true, broken = false, durability = 80, maxDurability = 100 })
    and select(2, Mod.amount(battery, "electricity")) == 100 and Mod.amount(battery, "electricity") == 40, "reading a module")
clean("boats and modules")

check(eq(S.contents(box1), { { slot = 0, item = "DA_Material_Iron", count = 7 }, { slot = 2, item = "DA_Part_BatteryCell", count = 2 } }), "contents, without slots that hold nothing")
check(S.name(box1) == "Spare parts" and S.name(box2) == "" and S.owner(box1) == crate and S.of(crate)[1] == box1 and #S.of(crate) == 1 and #S.of(boat) == 0, "name and owner of a container")
check(#S.near() == 2 and S.near()[1] == box1 and #S.all() == 3, "containers in reach, and all inventories")
check(S.amount(box1, iron) == 7 and S.amount(box1, "/Game/Data/DA_Material_Iron") == 7 and S.amount(box1, { asset = function() return cell end }) == 2 and S.amount(box1, "/Game/Nope") == 0, "items by object, path or Menu.items handle")
check(S.put(box2, cell, 3) == 3 and S.put(box2, cell, 100) == 42 and S.remove(box2, cell, 100) == 45 and S.remove(box2, cell, 1) == 0, "putting in only what fits, taking out only what is there")
check(S.count(iron) == 12 and S.take(iron, 9) == 9 and S.count(iron) == 3 and S.take(iron, 9) == 3 and S.take(iron, 1) == 0 and S.amount(box2, iron) == 0, "counting and taking from everything in reach")
clean("storage")

check(Q.variable("MyMod_Stage") == nil and Q.variable("MyMod_Stage", 3) == 3 and Q.hasVariable("MyMod_Stage") == false and Q.setVariable("MyMod_Stage", 2.9) and Q.variable("MyMod_Stage", 3) == 2
    and Q.hasVariable("MyMod_Stage") and Q.setVariable("MyMod_Stage") and not Q.hasVariable("MyMod_Stage"), "quest variables: whole numbers, kept by the game")
check(Q.active() == 1 and eq(Q.list("active"), { { name = "Q_FixTheBoat", title = "Fix the boat", status = "active" } }) and #Q.list("completed") == 0 and #Q.all() == 1 and not pcall(Q.list, "lost"), "the player's quests")
clean("quests")

check(D.health(boat) == 400 and D.health(crate) == nil and D.deal(boat, 30) == 370 and D.repair(boat, 5) == 375 and D.deal(crate, 5) == nil, "health, damage and repair through the game")
local heard = {}
check(next(hooks) == nil, "still no hook")
D.on(function(h) heard[#heard + 1] = h if h.byPlayer and h.target == boat then h.set(0) end end)
D.on(function() error("boom") end)
local hook = hooks["/Script/Voyage.VoyageDestructibleObjectComponent:OnTakeAnyDamageHandler"]
local function strike(target, amount, by, causer)
    local d = { v = amount, get = function(s) return s.v end, set = function(s, x) assert(math.type(x) == "float") s.v = x end }
    hook(wrapped(target.part or none), wrapped(target), d, wrapped(none), wrapped(by or none), wrapped(causer or none))
    return d.v
end
local gun = actor("Actor", "Gun", { owner = me }) me.Controller = pc
check(hook and strike(boat, 35, pc) == 0.0 and heard[1].amount == 0 and heard[1].byPlayer and heard[1].part == part and heard[1].causer == nil, "a listener blocks the player's hit on the boat")
check(strike(boat, 35, nil, gun) == 0.0 and heard[2].causer == gun and strike(boat, 35, object("Controller", "AI")) == 35 and heard[3].byPlayer == false
    and strike(crate, 20, pc) == 20 and heard[4].target == crate and strike(boat, 0, pc) == 0 and #heard == 4, "whose hit it was, other targets, and no call for empty hits")
check(G.failed["a listener for hits"] and select(2, table.concat(logs, "\n"):gsub("boom", "")) == 1, "a listener's error is logged once and harms nothing")
G.failed["a listener for hits"] = nil
clean("damage")

-- wrong objects: the API must answer nil before the game is asked
check(B.read(me) == nil and B.read(nil) == nil and B.resource(battery, "diesel") == nil and B.anchors(crate, true) == nil and #B.modules(me) == 0 and B.of(battery) == nil and B.of(nil) == nil
    and Mod.read(boat) == nil and Mod.amount(boat, "electricity") == nil and Mod.of(battery) == nil and Mod.of("x") == nil, "wrong objects for boats and modules")
check(#S.contents(crate) == 0 and S.amount(crate, iron) == 0 and S.amount(box1, boat) == 0 and S.put(box1, boat, 1) == 0 and S.remove(me, iron, 1) == 0 and S.name(boat) == nil and S.owner(7) == nil
    and #S.of(box1) == 0 and S.count(boat) == 0 and S.take(box1, 1) == 0 and D.health(box1) == nil and D.deal(part, 5) == nil and D.health(nil) == nil, "wrong objects for storage and damage")
clean("wrong objects")

-- events
local events = {}
local function note(e) return function(a, b) events[#events + 1] = e .. ":" .. tostring(a) .. "," .. tostring(b) end end
G.on("ready", note("ready")) G.on("gone", note("gone"))
P.on("died", note("died")) P.on("revived", note("revived")) P.on("hurt", note("hurt")) P.on("vehicle", note("vehicle"))
check(#loops == 1 and not pcall(G.on, "exploded", print) and not pcall(P.on, "exploded", print), "one loop for all listeners; unknown events say so")
local function pass() loops[1]() local t = table.concat(events, " ") events = {} return t end
check(pass():match("^ready:") and pass() == "", "ready once; what is there at that moment is not news")
survival.values[8].Value = 45 check(pass() == "hurt:15,45", "hurt: how much, and what is left")
survival.values[8].Value = 90 check(pass() == "", "getting better is not an event")
me.alive = false check(pass() == "died:nil,nil", "died") me.alive = true check(pass() == "revived:nil,nil", "died and revived")
local ski = actor("VoyageVehiclePawn", "Ski", { kind = "BP_JetSki_C", GetDriver = function() return me end })
me.vehicle, pc.Pawn = ski, ski
check(G.character() == me and G.pawn() == ski and eq(P.location(), { 100, 200, 90 }) and P.state().vehicle == "BP_JetSki_C" and P.vehicle() == ski, "driving: the robot is still the player")
check(pass() == "vehicle:BP_JetSki_C,nil", "into a vehicle") me.vehicle, pc.Pawn = nil, me check(pass() == "vehicle:nil,nil", "into and out of a vehicle")
pc.dead = true check(pass() == "gone:nil,nil" and pass() == "", "back in the main menu")
survival.values[8].Value = 10
pc, me = player() me.Controller = pc
check(pass():match("^ready:") and pass() == "", "a loaded save: ready again, and its lower health is not a hit")
clean("events")

-- the self-check, with everything there
Api.check()
local all = table.concat(logs, "\n")
check(Api.last:find("None failed", 1, true) and all:find('api: boats.read = { anchored = true', 1, true) and all:find("api: player.health = 10, 100, 0", 1, true) and all:find('api: map.describe = { group = "Islands"', 1, true), "the self-check asks and logs: " .. Api.last)
check(#S.contents(box1) == 1 and survival.values[8].Value == 10 and #icons == 1 and saves == 1 and next(variables) == nil and boat.AnchorsDropped == true, "the self-check changed nothing")
clean("self-check")

-- a class the game no longer has: answer nil, look for it once
missing.VoyageSeabedSubsystem, missing.VoyageDestructibleObjectComponent = true, true
package.loaded.game, package.loaded.damage = nil, nil
local G2 = require("game") G2.start(Menu)
local D2 = require("damage")
check(D2.health(boat) == nil and D2.health(boat) == nil and D2.deal(boat, 5) == nil and part.Health == 375, "a class missing after a game update: nothing is called")
local n = finds["/Script/Voyage.VoyageDestructibleObjectComponent"]
D2.health(boat) D2.health(boat)
check(finds["/Script/Voyage.VoyageDestructibleObjectComponent"] == n and G2.failed["finding /Script/Voyage.VoyageDestructibleObjectComponent"], "and it is looked for only once: every miss costs the game 12 ms or more")
check(#crashes == 0, "no wrong object ever reached the game")
print("api: all good")
