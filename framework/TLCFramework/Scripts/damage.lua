-- Menu.damage: hits on things that have health (ship parts, modules, engines, boats, crates ...), and that health itself.
-- Documented in framework/API.md. The hook and the way of repairing are the ones Ship Guard has used in the game since 2026-12-17; see the
-- top of mods/ShipGuard/mod.lua for what was read from the executable. Enemies and the player do not have this component.
local Game = require("game")
local Damage = {}
local valid, is, try = Game.valid, Game.is, Game.try
local HOOK = "/Script/Voyage.VoyageDestructibleObjectComponent:OnTakeAnyDamageHandler"
local PART = "/Script/Voyage.VoyageDestructibleObjectComponent"

-- Did the player do it? The game names the controller for most hits; for the others, look at whose weapon it was.
local function mine(by, causer)
    if valid(by) then return is(by, "PlayerController") end
    for _ = 1, 4 do
        if not is(causer, "Actor") then return false end
        if is(causer, "Pawn") then return is(causer.Controller, "PlayerController") end
        if is(causer:GetInstigatorController(), "PlayerController") then return true end
        causer = causer:GetOwner()
    end
    return false
end

-- Damage.on(fn(hit)) runs before the game takes a hit off something's health. hit:
--   target   the actor that was hit            part     its health component
--   amount   how much                           causer   the weapon, tool or explosion, may be nil
--   byPlayer whether the player did it          set(x)   changes the amount; 0 blocks the hit
-- Do not keep target, part or causer. Boats and engines take a hit a second time on a path no script sees (Ship Guard deals with that).
local listeners, hooked = {}, false
local function before(part, actor, damage, _, by, causer)
    local amount = damage:get()
    if type(amount) ~= "number" or amount <= 0 then return end
    local target, who, with = actor:get(), by:get(), causer:get()
    local hit = { target = is(target, "Actor") and target or nil, part = part:get(), amount = amount, causer = is(with, "Actor") and with or nil }
    hit.byPlayer = mine(who, with)
    function hit.set(x) hit.amount = x damage:set(x + 0.0) end
    for _, fn in ipairs(listeners) do try("a listener for hits", fn, hit) end
end
function Damage.on(fn)
    listeners[#listeners + 1] = fn
    if hooked then return end
    hooked = true
    RegisterHook(HOOK, function(...) try("looking at a hit", before, ...) end)
end

-- The health component of an actor, or nil if it cannot be damaged this way.
local function part(actor)
    if not is(actor, "Actor") then return nil end
    local class = Game.static(PART)
    if not class then return nil end
    local p = try("finding the health of something", function() return actor:GetComponentByClass(class) end)
    if is(p, PART) then return p end
end
-- An actor's health; nil if it has none.
function Damage.health(actor)
    local p = part(actor)
    local h = p and p.Health
    if type(h) == "number" then return h end
end
-- Takes health off (the game's own TakeDamage, so screens and effects follow) or gives it back. Both return the health afterwards.
function Damage.deal(actor, amount)
    local p = part(actor)
    if not p then return nil end
    return try("damaging something", function() p:TakeDamage(amount + 0.0, true) return p.Health end)     -- (Float Damage, Bool bForceDamage)
end
function Damage.repair(actor, amount) return Damage.deal(actor, -amount) end

function Damage.start(menu) menu.damage = Damage end

return Damage
