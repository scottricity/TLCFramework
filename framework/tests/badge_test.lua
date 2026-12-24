-- Runs the modded-item icon against fake slots. Usage: lua badge_test.lua <TLCFramework/Scripts folder>
package.path = arg[1] .. "/?.lua;" .. package.path
local world, n, loops, newObject, logs, imports = {}, 0, {}, nil, {}, 0
local none = { IsValid = function() return false end }
local function obj(class, t, outer) n = n + 1 t = t or {} local p = (outer and outer.p .. "." or "/T/") .. class:match("[^%.]+$") .. "_" .. n
    t.p, t.class = p, class t.IsValid = function() return not t.dead end t.GetFullName = function() return class:match("[^%.]+$") .. " " .. p end t.IsA = function(_, c) return c.cls == class end world[p] = t return t end
local function panel(class, outer) local o = obj(class, { kids = {} }, outer) o.GetParent = function() return o.up or none end o.GetChildrenCount = function() return #o.kids end o.GetChildAt = function(_, i) return o.kids[i + 1] end
    o.put = function(c) o.kids[#o.kids + 1] = c c.up = o return c end
    o.AddChildToOverlay = function(_, c) o.put(c) local s = {} c.slot = s for _, f in ipairs({ "HorizontalAlignment", "VerticalAlignment", "Padding" }) do s["Set" .. f] = function(_, v) s[f] = v end end return s end return o end
local made, all = 0, {}
local function image(outer) local i = obj("/Script/UMG.Image", { ColorAndOpacity = { A = 1 }, vis = 0 }, outer) i.GetParent = function() return i.up or none end
    i.SetColorAndOpacity = function(_, c) i.ColorAndOpacity = c end i.SetVisibility = function(_, v) i.vis = v end i.SetBrushFromTexture = function(_, t, m) assert(not m and t:IsValid()) i.tex = t end i.SetDesiredSizeOverride = function(_, s) i.size = s end return i end
local function slot(item) local w = obj("/Script/Voyage.VoyageInventoryItem", { item = item, seen = true }) w.WidgetTree = obj("Tree", {}, w)
    w.over = panel("/Script/UMG.Overlay", w) local box = w.over.put(panel("/Script/UMG.SizeBox", w)) local inner = box.put(panel("/Script/UMG.Overlay", w)) w.ItemIconImage = inner.put(image(w))
    w.IsVisible = function() return w.seen end w.GetItem = function() return w.item or none end w.badge = function() local c = w.over.kids[2] return c and c.vis == 3 and c or nil end all[#all + 1] = w return w end
function StaticFindObject(p) if p:find("^/Script/UMG") then return { cls = p } end
    if p:find("KismetRenderingLibrary") then return { ImportFileAsTexture2D = function(_, w, f) assert(w:IsValid() and f:find("assets/modded.png", 1, true)) imports = imports + 1 return obj("Texture2D") end } end assert(p:find("Texture2D"), "looked up by name: " .. p) local o = world[p] return o and not o.dead and o or none end -- a miss costs 12 ms in the game
function StaticConstructObject(c, tree) assert(c.cls == "/Script/UMG.Image" and tree.class == "Tree") made = made + 1 return image(tree) end
local pass = 0
local function lend(o) local mine = pass return setmetatable({}, { __index = function(_, k) assert(mine == pass, "kept from an earlier pass: " .. tostring(k)) assert(not o.dead, "used after it was deleted") local v = o[k] if type(v) == "function" then return function(_, ...) return v(o, ...) end end return v end }) end
function FindAllOf(c) assert(c == "VoyageInventoryItem") local l = {} for _, w in ipairs(all) do if not w.dead then l[#l + 1] = lend(w) end end return l end function ExecuteInGameThread(f) f() end function LoopInGameThreadWithDelay(_, f) loops[#loops + 1] = f end
local on, items = true, {}
local Menu = { log = function(f, ...) logs[#logs + 1] = f:format(...) end, value = function() return on end, tab = function() return { toggle = function(_, i) return i end } end }
local function item(p) return { IsValid = function() return true end, GetFullName = function() return "VoyageItem " .. p .. "." .. p:match("[^/]+$") end } end
local ours, iron = item("/Game/M/DA_Crate"), item("/Game/Data/DA_Iron")
local Items = { all = function() return items end }
local Badge = require("badge") Badge.start(Menu, Items) Badge.run() assert(#loops == 0, "nothing runs without modded items")
items = { { path = "/Game/M/DA_Crate", name = "DA_Crate" } }
local a, b, c = slot(ours), slot(iron), slot(nil)
Badge.run() local function go(k) for _ = 1, k or 10 do pass = pass + 1 loops[#loops]() end end go()
assert(a.badge() and not b.badge() and not c.badge() and made == 1 and imports == 1)
local i = a.badge() assert(i.slot.HorizontalAlignment == 3 and i.slot.VerticalAlignment == 3 and i.slot.Padding.Right == 3 and i.size.X == 22)
a.item, b.item = iron, ours go() assert(not a.badge() and b.badge() and made == 2, "the icon follows the item")
a.item = ours go() assert(a.badge() and made == 2, "and is reused")
on = false go() assert(not a.badge() and not b.badge()) on = true go() assert(a.badge() and b.badge())
for _ = 1, 200 do slot(iron) end local late = slot(ours) go(4) assert(late.badge(), "a menu of 200 slots is done in four passes")
for _, w in ipairs(all) do if w ~= a and w ~= b and w ~= c then w.dead = true end end go(12) -- the menu closes
c.item, c.seen = ours, false go(12) assert(not c.badge()) c.seen = true go(12) assert(c.badge())
for _, w in ipairs(all) do if w.badge() then w.badge().tex.dead = true end end local d = slot(ours) go(4) assert(d.badge() and imports == 2, "the picture is read again if the game dropped it")
-- a new slot with the name of a deleted one
d.dead = true local e = slot(ours) e.p = d.p go(4) assert(e.badge(), "gets an icon of its own") d = e
-- a reload finds the icons of the run before
package.loaded.badge = nil Badge = require("badge") Badge.start(Menu, Items) local before = made Badge.run() go(12) assert(c.badge() and d.badge() and made == before)
-- something unexpected: reported once, then it stops
for _ = 1, 12 do local x = slot(ours) x.GetItem = function() error("changed") end end go(12)
local t = table.concat(logs, "\n") assert(select(2, t:gsub("changed", "")) == 1 and t:find("given up", 1, true), t)
print("badge: all good")
