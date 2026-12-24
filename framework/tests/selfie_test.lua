-- Runs Scripts/selfie.lua ("Look at yourself" from the front) against a fake game. Usage: lua selfie_test.lua <TLCFramework folder>
local base = arg[1]; package.path = base .. "/Scripts/?.lua;" .. package.path
local logs, loops, objects, now, ids = {}, {}, {}, 0, 0
local function check(ok, what) if not ok then print(table.concat(logs, "\n")) error("FAILED: " .. what, 2) end print("ok  " .. what) end
local store = { values = {} } store.get = function(k, d) local v = store.values[k] if v == nil then return d end return v end store.set = function(k, v) store.values[k] = v end
package.loaded.store = store
os.clock = function() return now end
function LoopInGameThreadAfterFrames(_, f) loops[#loops + 1] = f end
function ExecuteInGameThreadAfterFrames(_, f) f() end
function ExecuteInGameThread(f) f() end
local dead = { IsValid = function() return false end }
local function object(p, t)
    ids = ids + 1 t = t or {} t.path = p t.freed = false objects[p] = t
    t.IsValid = function() assert(not t.freed, "a freed object was touched: " .. p) return true end t.GetFullName = function() assert(not t.freed, "a freed object was touched: " .. p) return "Thing " .. p end
    return setmetatable(t, { __index = function(_, k) error("unknown: " .. tostring(k) .. " of " .. p, 2) end })
end
function StaticFindObject(p) return objects[p] or dead end
function FindAllOf(cls) local r = {} for _, o in pairs(objects) do if rawget(o, "cls") == cls and not o.freed then r[#r + 1] = o end end return r end
object("/Script/Engine.CameraActor")
local wall                                                          -- a wall this far in front of the player, or nil
local kis = object("/Script/Engine.Default__KismetSystemLibrary")
kis.LineTraceSingle = function(_, who, a, b, chan, complex, ignore, draw, hit)
    assert(ignore[1] == who, "the player does not block its own camera")
    if not wall then return false end
    local dx, dy = b.X - a.X, b.Y - a.Y; local n = math.sqrt(dx * dx + dy * dy)
    if n <= wall then return false end
    hit.ImpactPoint = { X = a.X + dx / n * wall, Y = a.Y + dy / n * wall, Z = a.Z + (b.Z - a.Z) * wall / n } return true
end
local pc = object("/World.PC", { view = nil })
local pawns = 0
local function pawn()
    pawns = pawns + 1
    local P = object("/World.Pawn" .. pawns, { ThirdPerson = false, x = 100, y = 200, z = 90, yaw = 0, toggles = 0 })
    P.ToggleThirdPerson = function() P.ThirdPerson = not P.ThirdPerson P.toggles = P.toggles + 1 end
    P.K2_GetActorLocation = function() return { X = P.x, Y = P.y, Z = P.z } end
    P.K2_GetActorRotation = function() return { Pitch = 0, Yaw = P.yaw, Roll = 0 } end
    P.GetWorld = function()
        local W = object("/World" .. ids)
        W.SpawnActor = function(_, cls, at, rot)
            assert(cls.path == "/Script/Engine.CameraActor")
            local c = object("/World.CameraActor_" .. ids, { cls = "CameraActor", at = at, rot = rot })
            c.CameraComponent = object("/World.CameraActor_" .. ids .. ".Cam", { SetFieldOfView = function(_, f) c.fov = f end })
            c.K2_SetActorLocationAndRotation = function(_, l, r) c.at, c.rot = l, r end
            c.K2_GetActorLocation = function() return c.at end
            c.K2_DestroyActor = function() rawset(c, "freed", true) objects[c.path] = nil end
            return c
        end
        return W
    end
    return P
end
pc.Pawn = pawn()
pc.SetViewTargetWithBlend = function(_, t, time) pc.view = t end
pc.GetViewTarget = function() return pc.view or pc.Pawn end
local closed = 0
local Menu = { log = function(f, ...) logs[#logs + 1] = f:format(...) end, close = function() closed = closed + 1 end, items = { player = function() return pc end } }
local function load() package.loaded.selfie = nil local S = dofile(base .. "/Scripts/selfie.lua") S.start(Menu) S.run() return S end
load()
local function frames(n, f) for _ = 1, n or 1 do now = now + 1 / 60 if f then f() end for _, l in ipairs(loops) do l() end end end
local function cam() return pc.view ~= pc.Pawn and pc.view end
local function front(c) -- how far in front of the player the camera is, and whether it looks back at them
    local P = pc.Pawn; local fx, fy = math.cos(math.rad(P.yaw)), math.sin(math.rad(P.yaw))
    local d = (c.at.X - P.x) * fx + (c.at.Y - P.y) * fy
    local looks = math.abs(((c.rot.Yaw - P.yaw + 180) + 540) % 360 - 180) < 3
    return d, looks
end

Menu.lookAtYourself{ distance = 200 }
local c = cam()
check(c and closed == 1 and pc.Pawn.ThirdPerson and Menu.lookingAtYourself(), "the menu closes, the game's outside view comes on and our camera takes over")
local d, looks = front(c) check(d > 190 and d < 210 and looks and c.fov == 65, "the camera is in front of the player, facing them")
pc.Pawn.yaw = 90 frames(120) d, looks = front(c) check(d > 190 and looks, "the player turns: the camera goes round to stay in front")
pc.Pawn.x = pc.Pawn.x + 300 frames(120) d, looks = front(c) check(d > 190 and math.abs(c.at.X - pc.Pawn.x) < 5, "the player walks: it follows")
wall = 80 frames(120) d = front(c) check(d < 80 and d >= 40, "a wall in front: the camera comes in front of it")
wall = nil
Menu.lookAtYourself() check(pc.view == pc.Pawn and not pc.Pawn.ThirdPerson and c.freed and not Menu.lookingAtYourself(), "clicked again: own eyes, first person again, camera gone")
pc.Pawn.ThirdPerson = true local t0 = pc.Pawn.toggles
Menu.lookAtYourself() Menu.lookAtYourself() check(pc.Pawn.toggles == t0 and pc.Pawn.ThirdPerson, "already in the outside view: it is left as it was")
pc.Pawn.ThirdPerson = false
Menu.lookAtYourself() c = cam() pc.view = object("/World.MachineCamera") frames(2)
check(not Menu.lookingAtYourself() and not pc.Pawn.ThirdPerson and c.freed and pc.view.path == "/World.MachineCamera", "the game takes the camera: ours ends and leaves the game's view alone")
pc.view = nil Menu.lookAtYourself() c = cam()
loops = {} load() frames(2) check(Menu.lookingAtYourself() and not c.freed, "after Reload Mods it is taken over, not left behind")
Menu.lookAtYourself() check(pc.view == pc.Pawn and c.freed and not pc.Pawn.ThirdPerson, "and still ends properly")
Menu.lookAtYourself() c = cam() local old = pc.Pawn rawset(old, "freed", true) objects[old.path] = nil pc.Pawn = pawn() pc.view = nil frames(2)
check(not Menu.lookingAtYourself() and c.freed, "a save is loaded: it ends without touching the old body")
c = nil store.values._selfie = "/World.Gone|1|/World.Pawn9" loops = {} load() frames(2) check(not Menu.lookingAtYourself() and store.values._selfie == "", "a stale note from an earlier start is dropped")
local n = 0 for _, l in ipairs(logs) do if l:find("failed") then n = n + 1 print("   " .. l) end end check(n == 0, "no failures logged")
