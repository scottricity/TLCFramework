-- Puts the game API on Menu (Menu.game, .player, .world, .map, .boats, .modules, .storage, .quests, .damage) and checks it.
-- Documented in framework/API.md.
local Game, Player, World = require("game"), require("player"), require("world")
local Map, Boats, Storage = require("map"), require("boats"), require("storage")
local Quests, Damage = require("quests"), require("damage")
local Api = { last = nil }
local Menu, Modules

-- Values as text for the log: numbers short, tables one level deep, game objects by their kind.
local function show(v, deep)
    local t = type(v)
    if v == nil then return "nothing" end
    if t == "number" then return v == math.floor(v) and ("%d"):format(v) or ("%.3f"):format(v) end
    if t == "string" then return ("%q"):format(v) end
    if t == "boolean" then return tostring(v) end
    if t == "userdata" or (t == "table" and type(v.IsValid) == "function") then      -- something of the game: say what kind, not what is in it
        local ok, k = pcall(Game.kind, v)
        return ok and "<" .. k .. ">" or "<object>"
    end
    if t ~= "table" then return t end
    if deep and deep > 2 then return "{...}" end
    local parts, n = {}, 0
    for i, x in ipairs(v) do
        n = i
        if i <= 6 then parts[#parts + 1] = show(x, (deep or 0) + 1) end
    end
    if n > 6 then parts[#parts + 1] = ("... %d in all"):format(n) end
    local keys = {}
    for k in pairs(v) do if type(k) == "string" and type(v[k]) ~= "function" then keys[#keys + 1] = k end end
    table.sort(keys)
    for _, k in ipairs(keys) do parts[#parts + 1] = k .. " = " .. show(v[k], (deep or 0) + 1) end
    return "{ " .. table.concat(parts, ", ") .. " }"
end
Api.show = show

-- Asks every reading call once and writes the answers to UE4SS.log as "api: ..." lines. Changes nothing in the game.
-- Returns a short summary, also kept in Api.last. Run it from the game's thread (a button's onClick does).
function Api.check()
    local asked, empty, before = 0, {}, {}
    for what in pairs(Game.failed) do before[what] = true end
    local function ask(name, fn, ...)
        asked = asked + 1
        local ok, a, b, c = pcall(fn, ...)
        if not ok then Game.failed["api check: " .. name] = tostring(a) return nil end
        if a == nil then empty[#empty + 1] = name end
        Menu.log("api: %s = %s%s%s", name, show(a), b ~= nil and ", " .. show(b) or "", c ~= nil and ", " .. show(c) or "")
        return a, b
    end
    ask("game.version", Game.version) ask("game.playing", Game.playing) ask("game.seconds", Game.seconds) ask("game.camera", Game.camera)
    ask("game.lookingAt", Game.lookingAt, 1000)
    ask("player.location", Player.location) ask("player.rotation", Player.rotation) ask("player.state", Player.state)
    ask("player.attributes", Player.attributes) ask("player.health", Player.health) ask("player.weight", Player.weight)
    ask("player.level", Player.level) ask("player.playtime", Player.playtime) ask("player.holding", Player.holding)
    local bag = ask("player.inventory", Player.inventory, "bag")
    if bag then ask("storage.contents of the bag", Storage.contents, bag) end
    ask("world.now", World.now) ask("world.weather", World.weather) ask("world.wind", World.wind) ask("world.sun", World.sun)
    ask("world.temperature", World.temperature) ask("world.depth", World.depth) ask("world.waterLevel", World.waterLevel)
    ask("world.inWater", World.inWater) ask("world.indoors", World.indoors) ask("world.light", World.light)
    ask("map.icons", Map.icons) ask("map.waypoint", Map.waypoint)
    local place = ask("map.nearest location", Map.nearest, "location")
    if place then ask("map.describe", Map.describe, place) end
    ask("boats.all", Boats.all)
    local boat = ask("boats.mine", Boats.mine)
    if boat then
        ask("boats.read", Boats.read, boat) ask("boats.resource electricity", Boats.resource, boat, "electricity")
        ask("damage.health of the boat", Damage.health, boat)
        local modules = ask("boats.modules", Boats.modules, boat)
        if modules and modules[1] then ask("modules.read", Modules.read, modules[1]) ask("modules.amount electricity", Modules.amount, modules[1], "electricity") end
    end
    local near = ask("storage.near", Storage.near)
    if near and near[1] then ask("storage.name", Storage.name, near[1]) ask("storage.contents", Storage.contents, near[1]) end
    ask("quests.active", Quests.active) ask("quests.list active", Quests.list, "active") ask("quests.list completed", Quests.list, "completed")
    ask("quests.variable", Quests.variable, "TLCFramework_check", -1)
    local failed = {}
    for what, why in pairs(Game.failed) do if not before[what] then failed[#failed + 1] = what .. " (" .. why .. ")" end end
    table.sort(failed) table.sort(empty)
    Api.last = ("%d questions asked. %s. %s."):format(asked,
        #failed == 0 and "None failed" or #failed .. " failed: " .. table.concat(failed, "; "),
        #empty == 0 and "All had an answer" or "No answer from: " .. table.concat(empty, ", "))
    Menu.log("api: %s", Api.last)
    return Api.last
end

function Api.start(menu, items)
    Menu = menu
    menu.api = Api
    Game.start(menu) Player.start(menu) World.start(menu) Map.start(menu) Boats.start(menu) Storage.start(menu, items) Quests.start(menu) Damage.start(menu)
    Modules = menu.modules
end

return Api
