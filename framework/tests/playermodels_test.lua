-- Runs the Player Model mod against a fake game that stops on unknown calls, wrong types and freed objects. Usage: lua playermodels_test.lua <TLCFramework folder>
local base = arg[1]; local dir = base .. "/mods/PlayerModels/"; package.path = base .. "/Scripts/?.lua;" .. package.path
local logs, loops, objects, passed = {}, {}, {}, 0
local function check(ok, what) if not ok then print(table.concat(logs, "\n")) error("FAILED: " .. what, 2) end passed = passed + 1 print("ok  " .. what) end
local store = { values = {} } store.get = function(k, d) local v = store.values[k] if v == nil then return d end return v end store.set = function(k, v) store.values[k] = v end
package.loaded.store = store
function FName(s) return s end
function LoopInGameThreadWithDelay(ms, f) assert(ms >= 500, "too often") loops[#loops + 1] = f end
function ExecuteInGameThreadAfterFrames(_, f) f() end
local dead = { IsValid = function() return false end }
local misses = 0
function StaticFindObject(p) if not objects[p] then misses = misses + 1 end return objects[p] or dead end
local function object(p, class, t)
    t = t or {} t.freed = false objects[p] = t
    t.IsValid = function() assert(not t.freed, "a freed object was touched: " .. p) return true end
    t.GetFullName = function() assert(not t.freed, "a freed object was touched: " .. p) return class .. " " .. p end
    t.IsA = function(_, c) local x = class while x do if c.path == x then return true end x = ({ BP_Player = "/Script/Voyage.VoyageCharacter" })[x] end return false end
    t.path, t.class = p, class
    return setmetatable(t, { __index = function(_, k) error("unknown: " .. tostring(k) .. " of " .. p, 2) end })
end
for _, c in ipairs({ "/Script/Engine.SkeletalMesh", "/Script/Engine.SkeletalMeshComponent", "/Script/Voyage.VoyageCharacter", "/Script/Voyage.VoyageVehiclePawn" }) do object(c, "Class") end
local SK, OWN = "/Game/Characters/Mannequins/Meshes/SK_Mannequin.SK_Mannequin", "/Game/Characters/Mechanical_Light_01_A/SKM_PlayerCharacter.SKM_PlayerCharacter"
local skeleton, other = object(SK, "Skeleton"), object("/Game/X/Other.Other", "Skeleton")
local function mesh(p, sk) return object(p, "/Script/Engine.SkeletalMesh", { Skeleton = sk }) end
local default = mesh(OWN, skeleton)
local paks = {}
local loads = 0
local Menu, tabs = { game = require("game") }, {}
Menu.log = function(f, ...) logs[#logs + 1] = string.format(f, ...) end
Menu.items = { load = function(p) loads = loads + 1 local f = p .. "." .. p:match("([^/]+)$") if objects[f] then return objects[f] end if paks[f] then return paks[f]() end end }
Menu.tab = function(title) local t = { title = title, items = {} } for _, k in ipairs({ "button", "list", "toggle" }) do t[k] = function(self, i) i.kind = k self.items[#self.items + 1] = i return i end end tabs[title] = t return t end
local looked Menu.lookAtYourself = function(o) looked = o end
local n, pc = 0, nil
local function player(vehicle)
    n = n + 1
    local b = object("/World.P" .. n .. ".CharacterMesh0", "/Script/Engine.SkeletalMeshComponent", { mesh = default, sets = 0 })
    b.GetSkeletalMeshAsset = function() return b.mesh end b.GetNumBones = function() return 343 end b.DoesSocketExist = function(_, s) return s == "headSocket" end
    b.SetSkeletalMeshAsset = function(_, m) assert(m.class == "/Script/Engine.SkeletalMesh", "wrong type: the real game crashes here") assert(m.Skeleton == skeleton, "the running animation would be lost") b.sets = b.sets + 1 b.mesh = m end
    return object("/World.P" .. n, "BP_Player", { Mesh = b })
end
function FindAllOf(c) if c == "PlayerController" and pc then return { pc } end return {} end
local function join(p) pc = object("/World.PC" .. n, "PlayerController", { Player = object("/Local" .. n, "LocalPlayer"), Pawn = p }) end
local listed = { "Alpha.lua", "Beta.lua", "Broken.lua" }
function IterateGameDirectories() local d = { __files = {} } for _, f in ipairs(listed) do d.__files[#d.__files + 1] = { __name = f } end return setmetatable(d, { __index = function(t, k) return t end }) end
local real = loadfile
local sheets = { ["Alpha.lua"] = 'return { id = "Alpha", name = "Alpha", author = "A. Maker", text = "First.", mesh = "/Game/TLC/PlayerModels/Alpha/SK_Alpha", picture = "Alpha.png" }', ["Beta.lua"] = 'return { id = "Beta", name = "Beta", mesh = "/Game/TLC/PlayerModels/Beta/SK_Beta" }', ["Broken.lua"] = 'return { id = "Broken" }' }
function loadfile(p, ...) local s = p:match("models/(.+)$") if s then return load(assert(sheets[s])) end return real(p, ...) end
local A, Bm = "/Game/TLC/PlayerModels/Alpha/SK_Alpha.SK_Alpha", "/Game/TLC/PlayerModels/Beta/SK_Beta.SK_Beta"
paks[A] = function() return mesh(A, skeleton) end
local function run() loops = {} dofile(dir .. "mod.lua")(Menu, dir) end
local function tick(k) for _ = 1, k or 1 do for _, f in ipairs(loops) do f() end end end
local function row() for _, i in ipairs(tabs["Player Model"].items) do if i.text == "Model" then return i end end end
local function pick(t) for i, o in ipairs(row().options) do if o == t then row().onChange(i, o) return end end error("no option " .. t) end
local function said(s) local c = 0 for _, l in ipairs(logs) do if l:find(s, 1, true) then c = c + 1 end end return c end

run() check(#row().options == 3, "two good files are offered beside the game's own model") check(said("Broken.lua left out") == 1, "a broken one is named and left out")
tick() check(true, "main menu, no player: nothing happens")
join(player()) local body = pc.Pawn.Mesh tick(3) check(body.sets == 0 and loads == 0, "nothing chosen: the body is not touched and nothing is loaded")
pick("Alpha") check(body.mesh.path == A and body.sets == 1, "chosen: put on at once") check(store.values["PlayerModels.chosen"] == "Alpha", "and remembered")
tick(5) check(body.sets == 1, "put on once, not every second") check(row().desc():find("A. Maker") and row().picture():find("models/Alpha.png", 1, true), "maker and picture are shown")
rawset(body, "freed", true) rawset(pc.Pawn, "freed", true) join(player()) body = pc.Pawn.Mesh tick() check(body.mesh.path == A, "a save is loaded: put on again, no freed object touched")
run() tick(2) check(body.sets == 1 and row().default == 2, "after Reload Mods it stays, and the panel shows it")
loads = 0 pick("Beta") tick(10) check(body.mesh.path == A and loads == 1, "a missing pak is tried once, then left alone") check(row().desc():find("restart the game"), "and the panel says what to do")
paks[Bm] = function() return mesh(Bm, other) end pick("Beta") tick(3) check(body.mesh.path == A and row().desc():find("not on the game's skeleton"), "a mesh on another skeleton is refused")
objects[Bm] = nil paks[Bm] = function() return object(Bm, "/Script/Engine.StaticMesh") end pick("Beta") check(body.mesh.path == A and row().desc():find("not a model with bones"), "so is something that is no skeletal mesh")
pick("Caretaker (the game's own)") check(body.mesh == default and store.values["PlayerModels.chosen"] == "", "back to the game's own model")
pick("Alpha") listed = { "Beta.lua" } run() tick() check(body.mesh == default, "its file was removed: the game's own model comes back")
listed = { "Alpha.lua" } store.values["PlayerModels.chosen"] = "Alpha" run() body.mesh = mesh("/Game/Else/SK_Else.SK_Else", skeleton) local s = body.sets tick(3) check(body.sets == s, "a body another mod put there is left alone")
Menu.playerModels.add{ id = "Third", name = "Third", mesh = "/Game/Z/SK_Third" } check(row().options[3] == "Third" and row().default == 2, "other mods can add one, and the choice stays")
check(not pcall(Menu.playerModels.add, { id = "Third", name = "x", mesh = "/Game/Z/SK_X" }) and not pcall(Menu.playerModels.add, { id = "q", name = "q", mesh = "SK_X" }), "the same id twice and a bad path are refused")
check(Menu.playerModels.current().id == "Alpha", "mods can ask who the player is")
pc.Pawn = object("/World.Drone", "Drone", {}) tick() check(true, "steering something without a body: nothing happens")
tabs["Player Model"].items[1].onClick() check(looked.distance, "look at yourself")
misses = 0 tick(20) check(misses == 0, "no slow searches while playing") check(said("failed") == 0, "no errors in the log")
print(passed .. " checks passed")
