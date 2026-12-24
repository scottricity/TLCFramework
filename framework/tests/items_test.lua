-- Runs the item API against a fake game. Usage: lua items_test.lua <TLCFramework/Scripts folder> <empty folder for test files>
local scripts, tmp = arg[1] .. "/", arg[2] .. "/"
package.path = scripts .. "?.lua;" .. package.path
local Json = require("json")
assert(Json('{"a":[1,-2.5,true,null,"x\\n\\u00e9"],"b":{}}').a[5] == "x\n\u{e9}")
for bad, want in pairs({ ['{"a":1,}'] = "quotes", ['[1 2]'] = "expected ,", ['{"a"'] = "expected :", ['{}x'] = "after", ['{"a":tru}'] = "not a value", ['"abc'] = "end" }) do
    local v, e = Json(bad) assert(v == nil and e:find(want, 1, true), bad .. " -> " .. tostring(e))
end

local logs, loops, clock = {}, {}, 0
os.clock = function() return clock end
FName = function(s) return s end
function LoopInGameThreadWithDelay(ms, f) assert(ms == 500) loops[#loops + 1] = f end
local function object(name, t) t = t or {} t.name = name t.IsValid = function() return not t.dead end t.GetFullName = function() return "Thing " .. name end t.GetAddress = function() return t end return t end
local function item(path, list) local n = path:match("[^/]+$") return object(path .. "." .. n, { list = list or "None" }) end
local paks = { ["/Game/T/DA_Crate"] = item("/Game/T/DA_Crate", "Item"), ["/Game/T/DA_Sword"] = item("/Game/T/DA_Sword"), ["/Game/Data/DA_Iron"] = item("/Game/Data/DA_Iron", "Material") }
local memory, loads = {}, 0
local function bag(limit)
    local c = object("bag", { n = {}, total = 0 })
    c.GetNumItems = function(_, i) return c.n[i] or 0 end c.HasItem = function(_, i) return (c.n[i] or 0) > 0 end c.CanAddItem = function() return c.total < limit end
    c.AddItem = function(_, i, d, stack, notify) assert(stack and notify and d.ItemCount == 1) c.n[i] = (c.n[i] or 0) + 1 c.total = c.total + 1 return 1 end
    c.RemoveItem = function(_, i, k, slot, notify) assert(slot == -1 and notify and k <= c.n[i]) c.n[i] = c.n[i] - k c.total = c.total - k return k end
    c.GetNextAvailableSlot = function() return c.total < limit and 9 or -1 end c.CanAddToBarSlot = function(_, s) return s == 9 end
    c.AddToSlot = function(_, i, s, d, notify) assert(s == 9 and notify) return c:AddItem(i, d, true, true) end
    return c
end
local none = { IsValid = function() return false end }
local function player() local p = { WeightInventory = bag(5), EquipmentComponent = bag(1), WeaponHolsterComponent = none, VaultInventory = bag(99) }
    local pc = object("pc", { Player = object("local"), Pawn = object("pawn", p) }) pc.PlayerState = object("state", { MarkScanned = function(_, i, n) assert(n) p.VaultInventory:AddItem(i, { ItemCount = 1 }, true, true) end }) return pc end
local pc, actors
function FindAllOf(c) if c == "PlayerController" then return pc and { pc } elseif c == "VoyageDynamicMeshActor" then return actors end error(c) end
function StaticFindObject(p)
    if p:find("AssetRegistryHelpers") then return { GetAsset = function(_, d) loads = loads + 1 memory[d.PackageName] = paks[d.PackageName] return paks[d.PackageName] or none end } end
    if p:find("KismetSystemLibrary") then return { GetPrimaryAssetIdFromObject = function(_, a) return { PrimaryAssetType = { Name = { ToString = function() return a.list end } } } end } end
    return memory[p:match("^[^%.]+")] or none
end

local Items = require("items")
local menu = { log = function(f, ...) logs[#logs + 1] = f:format(...) end }
Items.start(menu) assert(menu.items == Items)
Items.run() assert(#loops == 0, "nothing may run when no mod has items")
local function write(t) local f = io.open(tmp .. "items.json", "w") f:write(t) f:close() end
os.remove(tmp .. "items.json") Items.declare("Empty", tmp)
write('{"items":[{"asset":"/Game/T/DA_Crate","class":"VoyageItem","unlock":true},{"asset":"/Game/T/DA_Sword","class":"VoyageItemMeleeWeapon"}]}')
Items.declare("M", tmp)
local ok, e = pcall(Items.declare, "Other", tmp) assert(not ok and e:find("already declared by M", 1, true), e)
write('{"items":[{"asset":"DA_X"}]}') ok, e = pcall(Items.declare, "Bad", tmp) assert(not ok and e:find("needs an asset", 1, true))
write('{"items":[}') ok, e = pcall(Items.declare, "Bad", tmp) assert(not ok and e:find("items.json", 1, true))
assert(#Items.all() == 2 and #Items.all("M") == 2 and #Items.all("X") == 0)
ok, e = pcall(Items.get, "DA_Nothing") assert(not ok and e:find("DA_Nothing", 1, true))
local crate, sword, iron = Items.get("da_crate"), Items.get("DA_Sword"), Items.get("/Game/Data/DA_Iron")
assert(iron == Items.get("/Game/Data/DA_Iron.DA_Iron"), "one handle per item")
ok = pcall(crate.on, crate, "eaten", print) assert(not ok)

assert(crate:give() == 0 and crate:count() == 0 and crate:equip() == nil and crate:take() == 0 and not crate:unlock(), "no player yet")
local heard = {}
local function hear(i, ev) i:on(ev, function(...) heard[#heard + 1] = ev .. ":" .. tostring((...)) end) end
hear(crate, "gained") hear(crate, "lost") hear(sword, "worn") hear(crate, "world") iron:on("gained", function() error("boom") end)
Items.run() local tick = loops[1] assert(#loops == 1)
local function run(t) clock = clock + (t or .5) tick() local h = table.concat(heard, " ") heard = {} return h end
assert(run() == "")
pc, actors = player(), {}
assert(run() == "" and pc.Pawn.VaultInventory:HasItem(paks["/Game/T/DA_Crate"]), "unlock: true puts it in the build menu")
assert(not pc.Pawn.VaultInventory:HasItem(paks["/Game/T/DA_Sword"]))
local all = table.concat(logs, "\n")
assert(all:find("DA_Crate (M): known to the game as Item", 1, true) and all:find("DA_Sword (M): NOT in", 1, true), all)
assert(#Items.problems == 1 and Items.problems[1] == "DA_Sword")
assert(crate:give(3) == 3 and crate:count() == 3 and crate:count("bag") == 3 and crate:count("worn") == 0)
assert(run() == "gained:3" and run() == "")
assert(crate:take(2) == 2 and run() == "lost:1")
assert(crate:give(9) == 4, "only what fits") run()
assert(sword:equip() == 9 and sword:equip() == nil and sword:count("worn") == 1 and run() == "worn:true")
assert(sword:take(5) == 1 and run() == "worn:false")
assert(iron:listed() == "Material") iron:give() crate:take() iron:give() run() run()
assert(select(2, table.concat(logs, "\n"):gsub("boom", "")) == 1, "a listener's error is logged once and harms nothing")
actors = { object("a1", { CurrentVisualizeItem = paks["/Game/T/DA_Crate"] }), object("a2", { CurrentVisualizeItem = paks["/Game/T/DA_Sword"] }), object("a3", { CurrentVisualizeItem = none }) }
assert(run(2):match("^world:") and run(2) == "" and #crate:actors() == 1)
-- another save: what is there is not news, and the item is unlocked again
pc = player() pc.Pawn.WeightInventory:AddItem(paks["/Game/T/DA_Crate"], { ItemCount = 1 }, true, true)
assert(run() == "" and pc.Pawn.VaultInventory:HasItem(paks["/Game/T/DA_Crate"]))
-- a missing pak is tried once
local before = loads local gone = Items.get("/Game/T/DA_Gone") assert(gone:give() == 0 and gone:unlock() == false and gone:listed() == nil and loads == before + 1)
-- and then not looked for any more: every miss takes the game 20 ms or more (2026-12-16: 100 ms in every pass after Reload Mods, until the game was restarted)
gone:on("gained", function() end) gone.autoUnlock = true run(2)
do local real, misses = StaticFindObject, 0 StaticFindObject = function(p) if p:find("DA_Gone", 1, true) then misses = misses + 1 end return real(p) end run(20) assert(misses == 0, misses .. " lookups of an item that is not there") StaticFindObject = real end
local quietOne = Items.get("/Game/T/DA_Quiet") quietOne:on("world", function() end) assert(not quietOne.watched, "waiting for it in the world does not need the inventories counted")
print("items: all good")
