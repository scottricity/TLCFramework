-- Menu.game: what nearly every mod wrote for itself, once. Documented in framework/API.md.
--
-- UE4SS does not check the type of an object handed to a game function, the game crashes on a wrong one, and pcall does not catch that
-- (2026-12-16, the first Autopilot). So every call in the API files first checks its objects with Game.is. The classes come from
-- tools/reflect/sigs.py, which reads them out of the game's executable; the line above each call names the function it was read from.
-- Nothing of the game is kept between calls, except native classes and libraries, which live as long as the game does.
-- Places and directions are { x, y, z } in cm, as most mods here use them.
local Game = { failed = {} }                        -- failed: what went wrong so far, by what was being done; Menu.api.check reads it
local log = function() end

local function valid(o)
    local t = type(o)
    return (t == "userdata" or t == "table") and o.IsValid ~= nil and o:IsValid()
end
local function unwrap(x)
    if type(x) == "userdata" or type(x) == "table" then
        local ok, v = pcall(function() return x:get() end)
        if ok and v ~= nil then return v end
    end
    return x
end
local warned = {}
local function try(what, fn, ...)
    local ok, a, b, c, d = pcall(fn, ...)
    if ok then return a, b, c, d end
    Game.failed[what] = tostring(a)
    if not warned[what] then warned[what] = true log("game: %s failed: %s", what, tostring(a)) end
end
local function vec(v) return { v.X, v.Y, v.Z } end
local function V(a) return { X = a[1], Y = a[2], Z = a[3] or 0 } end
Game.valid, Game.unwrap, Game.try, Game.vec, Game.V = valid, unwrap, try, vec, V

-- Classes and libraries -----------------------------------------------------------------------------------------------------------------
-- Looking for something that is not there takes the game 12 ms or more, so a miss is remembered too.
local statics = {}
local function static(path)
    local o = statics[path]
    if o == nil then
        o = StaticFindObject(path)
        if not valid(o) then
            o = false
            Game.failed["finding " .. path] = "not in this version of the game"
            log("game: %s is not in this version of the game; what needs it does nothing", path)
        end
        statics[path] = o
    end
    return o or nil
end
local VOYAGE = { PhysicsGrabComponent = true }
local function classPath(name)
    if name:sub(1, 1) == "/" then return name end
    return ((name:find("^Voyage") or VOYAGE[name]) and "/Script/Voyage." or "/Script/Engine.") .. name
end
-- Is o an object of that class? "VoyageBoatPawn", "Actor", or a full path. False for nil, for deleted objects and for unknown classes.
local function is(o, class)
    if not valid(o) or o.IsA == nil then return false end
    local c = static(classPath(class))
    return c ~= nil and o:IsA(c) == true
end
local function lib(name) return static("/Script/Voyage.Default__" .. name) end
local function engine(name) return static("/Script/Engine.Default__" .. name) end
Game.static, Game.is, Game.lib, Game.engine = static, is, lib, engine

function Game.kind(o) return o:GetClass():GetFName():ToString() end        -- "BP_Boat_Barge_C"
function Game.path(o) return (o:GetFullName():gsub("^%S+%s+", "")) end     -- to compare or to find it again later; never keep the object

-- Finding things ------------------------------------------------------------------------------------------------------------------------
local function real(o) return valid(o) and not o:GetFullName():find("Default__", 1, true) end
-- Every object of a class, by the name FindAllOf takes ("VoyageBoatPawn"). Cheap (about 0.1 ms); ask again each time instead of keeping them.
function Game.all(class)
    local list = {}
    for _, o in ipairs(FindAllOf(class) or {}) do if real(o) then list[#list + 1] = o end end
    return list
end
function Game.one(class)
    for _, o in ipairs(FindAllOf(class) or {}) do if real(o) then return o end end
end

-- The player's controller, once a save is running.
function Game.controller()
    for _, pc in ipairs(FindAllOf("PlayerController") or {}) do
        if valid(pc) and valid(pc.Player) and valid(pc.Pawn) then return pc end
    end
end
-- What the player steers right now: the robot, or a vehicle.
function Game.pawn()
    local pc = Game.controller()
    if pc then return pc.Pawn, pc end
end
-- The robot itself, also while it drives something.
function Game.character()
    local pawn, pc = Game.pawn()
    if is(pawn, "VoyageCharacter") then return pawn, pc end
    if is(pawn, "VoyageVehiclePawn") then
        local driver = try("finding the driver", function() return pawn:GetDriver() end)                 -- AVoyageVehiclePawn::GetDriver
        if is(driver, "VoyageCharacter") then return driver, pc end
    end
end
function Game.world()
    local pawn = Game.pawn()
    local w = pawn and pawn:GetWorld()
    if is(w, "World") then return w end
end

-- The game itself -----------------------------------------------------------------------------------------------------------------------
-- True while a save is being played (not in the main menu or while loading).
function Game.playing()
    local s = Game.one("VoyageGameStateSubsystem")
    return s ~= nil and try("asking whether a game is running", function() return s:IsPlaying() end) == true   -- UVoyageGameStateSubsystem::IsPlaying
end
function Game.version()
    local l = lib("VoyageBlueprintLibrary")
    if not l then return nil end
    return try("reading the game's version", function()
        local v = l:GameGameVersion()                                                                      -- returns FVoyageGameVersion
        return { major = v.MajorVersion, minor = v.MinorVersion, patch = v.PatchVersion, build = l:GetBuildNumber() }
    end)
end
-- Seconds the world has been running; stands still while the game is paused.
function Game.seconds()
    local w, l = Game.world(), lib("VoyageMiscBlueprintFunctionLibrary")
    if w and l then return try("reading the time", function() return l:GetWorldTimeSeconds(w) end) end     -- (UWorld World)
end
-- Asks the game for an autosave. False when the game does not allow saving right now.
function Game.autosave()
    local s = Game.one("VoyageGameStateSubsystem")
    if not s then return false end
    return try("saving", function() return s:AllowSaveGame() and s:RequestAutoSaveGame() end) == true
end

-- A message in the game's own message list (top of the screen). opts: id (a later message with the same id replaces this one),
-- footer, primary (the big one in the middle), throttle (seconds in which the same id is not shown again).
function Game.message(title, body, opts)
    opts = opts or {}
    local pc, utils = Game.controller(), lib("VoyageGameUtils")
    if not utils or not is(pc, "VoyagePlayerController") then return false end                             -- e.g. in the main menu
    local class = pc.EnterMessageSubClass
    if not valid(class) then return false end
    return try("showing a message", function()
        -- UVoyageGameUtils::SendMessage(Str, AVoyagePlayerController, UClass, Text, Text, Text, Bool, Float); used by Autopilot since 2026-12-16
        utils:SendMessage(tostring(opts.id or "TLC_" .. tostring(title)), pc, class, FText(tostring(title or "")), FText(tostring(body or "")),
            FText(tostring(opts.footer or "")), opts.primary == true, opts.throttle or 0.0)
        return true
    end) == true
end

-- Looking ---------------------------------------------------------------------------------------------------------------------------------
local NONE = { R = 0, G = 0, B = 0, A = 0 }
-- What lies between two places: nil, or { at =, normal =, distance =, component =, actor = } of the first thing hit.
-- opts: ignore = { actors }, radius = cm (a ball instead of a line), channel (0 = what blocks sight, the default), hitPlayer = true.
function Game.trace(from, to, opts)
    opts = opts or {}
    local pawn, sys = Game.pawn(), engine("KismetSystemLibrary")
    if not pawn or not sys then return nil end
    local ignore = {}
    if not opts.hitPlayer then
        ignore[1] = pawn
        local body = Game.character()
        if body and body ~= pawn then ignore[2] = body end
    end
    for _, a in ipairs(opts.ignore or {}) do if is(a, "Actor") then ignore[#ignore + 1] = a end end
    local hit = {}
    local yes = try("looking along a line", function()
        if opts.radius and opts.radius > 0 then
            return sys:SphereTraceSingle(pawn, V(from), V(to), opts.radius, opts.channel or 0, false, ignore, 0, hit, true, NONE, NONE, 0.0)
        end
        return sys:LineTraceSingle(pawn, V(from), V(to), opts.channel or 0, false, ignore, 0, hit, true, NONE, NONE, 0.0)
    end)
    if not yes or not hit.ImpactPoint then return nil end
    local r = { at = vec(hit.ImpactPoint), normal = hit.ImpactNormal and vec(hit.ImpactNormal) or nil, distance = hit.Distance }
    try("reading what was hit", function()
        local c = hit.Component
        if c and c.Get then c = c:Get() end
        if valid(c) then
            r.component = c
            local owner = c:GetOwner()
            if valid(owner) then r.actor = owner end
        end
    end)
    return r
end
-- Where the player's eyes are: { at =, forward =, pitch =, yaw =, roll =, fov = }.
function Game.camera()
    local pc = Game.controller()
    local cam = pc and pc.PlayerCameraManager
    if not valid(cam) then return nil end
    return try("reading the camera", function()
        local at, r = cam:GetCameraLocation(), cam:GetCameraRotation()
        local p, y = math.rad(r.Pitch), math.rad(r.Yaw)
        return { at = vec(at), pitch = r.Pitch, yaw = r.Yaw, roll = r.Roll, fov = cam:GetFOVAngle(),
            forward = { math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p) } }
    end)
end
-- What the player looks at, up to reach cm away (500). The same answer as Game.trace, or nil.
function Game.lookingAt(reach, opts)
    local c = Game.camera()
    if not c then return nil end
    reach = reach or 500
    return Game.trace(c.at, { c.at[1] + c.forward[1] * reach, c.at[2] + c.forward[2] * reach, c.at[3] + c.forward[3] * reach }, opts)
end

-- Events ----------------------------------------------------------------------------------------------------------------------------------
-- Game.on("ready", fn(controller))  a player is there: a save was loaded, a new game began, or the mods were reloaded while playing
-- Game.on("gone", fn())             there is no player any more: back in the main menu, or loading
-- Other API files add their own checks to the same pass with Game.watch. One pass every 0.5 s, and none while nobody listens.
local EVERY = 500
local listeners, watchers, looping, lastPlayer = { ready = {}, gone = {} }, {}, false, nil
local function tell(event, ...)
    for _, fn in ipairs(listeners[event]) do try("a listener for '" .. event .. "'", fn, ...) end
end
local function pass()
    local pc = Game.controller()
    local id = pc and pc:GetAddress() or nil
    local fresh = id ~= nil and id ~= lastPlayer
    if id == nil and lastPlayer ~= nil then tell("gone") end
    lastPlayer = id
    if fresh then tell("ready", pc) end
    for _, w in ipairs(watchers) do try("watching " .. w.what, w.fn, pc, fresh) end
end
local function loop()
    if looping then return end
    looping = true
    LoopInGameThreadWithDelay(EVERY, function() try("the pass over the game", pass) end)
end
function Game.on(event, fn)
    if not listeners[event] then error("unknown game event '" .. tostring(event) .. "'", 2) end
    table.insert(listeners[event], fn)
    loop()
end
-- For the other API files: fn(controller or nil, fresh) every pass; fresh is true in the first pass with a new player.
function Game.watch(what, fn)
    watchers[#watchers + 1] = { what = what, fn = fn }
    loop()
end

function Game.start(menu)
    log = menu.log
    menu.game = Game
end

return Game
