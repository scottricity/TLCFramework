-- "Look at yourself": shows the player from the FRONT. The game's own outside camera (ToggleThirdPerson on BP_FirstPersonCharacter_New)
-- only looks from behind, so this switches it on (it makes the whole body visible, head included) and then looks through a camera of its
-- own: a CameraActor in front of the player that follows them, faces them, and stays out of walls. The player can still walk and turn.
--   Menu.lookAtYourself{ distance = cm (230), aim = cm above the middle of the body (10), rise = cm the camera is above that (20), fov = 65 }
--   toggles it; Menu.lookingAtYourself() says whether it is on. It also ends by itself when the game takes the camera (a machine, a
--   vehicle, loading a save) and then hands the game back its own view.
-- Nothing of the game is kept between frames except by its path.
local Store = require("store")
local Selfie = {}
local Menu, log
local CAMERA = "/Script/Engine.CameraActor"
local state                                                       -- { cam = path, pawn = path, toggled = bool, opts, pos = {x,y,z} }
-- Also in settings.lua as "_selfie" (camera|toggled|pawn), so Reload Mods takes it over instead of leaving the player in our camera.
local last

local function valid(o) return o ~= nil and o ~= false and o.IsValid ~= nil and o:IsValid() end
local function path(o) return (o:GetFullName():gsub("^%S+ ", "")) end
local function V(x, y, z) return { X = x, Y = y, Z = z } end
local warned = {}
local function try(what, fn, ...)
    local ok, a, b = pcall(fn, ...)
    if ok then return a, b end
    if not warned[what] then warned[what] = true log("look at yourself: %s failed: %s", what, tostring(a)) end
end

local function trace(pawn, a, b)                                   -- first wall between a and b, or nil
    local hit, none = {}, { R = 0, G = 0, B = 0, A = 0 }
    local yes = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary"):LineTraceSingle(pawn, V(a[1], a[2], a[3]), V(b[1], b[2], b[3]),
        0, false, { pawn }, 0, hit, true, none, none, 0.0)
    if yes then return { hit.ImpactPoint.X, hit.ImpactPoint.Y, hit.ImpactPoint.Z } end
end

-- where the camera wants to be: in front of the player's body, looking at it
local function spot(pawn, o)
    local p, r = pawn:K2_GetActorLocation(), pawn:K2_GetActorRotation()
    local yaw = math.rad(r.Yaw + (o.side or 0))
    local aim = { p.X, p.Y, p.Z + (o.aim or 10) }
    local d = o.distance or 230
    local want = { aim[1] + math.cos(yaw) * d, aim[2] + math.sin(yaw) * d, aim[3] + (o.rise or 20) }
    local wall = trace(pawn, aim, want)
    if wall then                                                   -- a wall in the way: come in front of it (never closer than 40 cm)
        local dx, dy, dz = wall[1] - aim[1], wall[2] - aim[2], wall[3] - aim[3]
        local n = math.sqrt(dx * dx + dy * dy + dz * dz)
        local k = math.max(40, n - 20) / math.max(n, 1e-3)
        want = { aim[1] + dx * k, aim[2] + dy * k, aim[3] + dz * k }
    end
    return want, aim
end
local function facing(cam, aim)
    local dx, dy, dz = aim[1] - cam[1], aim[2] - cam[2], aim[3] - cam[3]
    return { Pitch = math.deg(math.atan(dz, math.sqrt(dx * dx + dy * dy))), Yaw = math.deg(math.atan(dy, dx)), Roll = 0 }
end

local function third(pawn)                                         -- the game's own flag, if it can be read
    local ok, v = pcall(function() return pawn.ThirdPerson end)
    if ok and type(v) == "boolean" then return v end
end

local function stop(pc, why)
    local s = state
    state = nil
    Store.set("_selfie", "")
    if not s then return end
    local pawn = pc and pc.Pawn
    if valid(pawn) and path(pawn) == s.pawn then
        local cam = StaticFindObject(s.cam)
        local ours = valid(cam) and valid(pc:GetViewTarget()) and path(pc:GetViewTarget()) == s.cam
        if ours or why == "asked" then try("giving the view back", function() pc:SetViewTargetWithBlend(pawn, 0.4, 4, 2.0, false) end) end
        if s.toggled and third(pawn) ~= false then try("going back to first person", function() pawn:ToggleThirdPerson() end) end
    end
    local cam = StaticFindObject(s.cam)
    if valid(cam) then try("removing the camera", function() cam:K2_DestroyActor() end) end
    log("look at yourself: back to your own eyes (%s)", why)
end

local function start(pc, o)
    local pawn = pc.Pawn
    local toggled = false
    if third(pawn) ~= true then try("the game's outside view", function() pawn:ToggleThirdPerson() end) toggled = true end
    local want, aim = spot(pawn, o)
    local cam = pawn:GetWorld():SpawnActor(StaticFindObject(CAMERA), V(want[1], want[2], want[3]), facing(want, aim))
    if not valid(cam) then
        if toggled then try("going back to first person", function() pawn:ToggleThirdPerson() end) end
        error("the game did not make a camera")
    end
    try("the camera's field of view", function() cam.CameraComponent:SetFieldOfView(o.fov or 65) end)
    pc:SetViewTargetWithBlend(cam, 0.6, 4, 2.0, false)                -- VTBlend_EaseInOut
    state = { cam = path(cam), pawn = path(pawn), toggled = toggled, opts = o, pos = want }
    Store.set("_selfie", state.cam .. "|" .. (toggled and "1" or "0") .. "|" .. state.pawn)
    log("look at yourself: from the front")
end

function Selfie.toggle(o)
    o = o or {}
    ExecuteInGameThreadAfterFrames(1, function()
        Menu.close()
        try("switching the camera", function()
            local pc = Menu.items.player()
            if not (pc and valid(pc.Pawn)) then return end
            if state then stop(pc, "asked") else start(pc, o) end
        end)
    end)
end

-- every frame while it is on: follow the player smoothly; end when the game has taken the camera or the player is another body
local function follow()
    if not state then return end
    local now = os.clock()
    local dt = last and math.min(0.1, now - last) or 0
    last = now
    local pc = Menu.items.player()
    local pawn = pc and pc.Pawn
    if not valid(pawn) or path(pawn) ~= state.pawn then stop(pc, "the player changed") return end
    local cam = StaticFindObject(state.cam)
    if not valid(cam) then state.cam = "" stop(pc, "the camera is gone") return end
    local view = pc:GetViewTarget()
    if not (valid(view) and path(view) == state.cam) then stop(pc, "the game took the camera") return end
    local want, aim = spot(pawn, state.opts)
    local k = math.min(1, dt * 6)
    local p = state.pos
    p[1], p[2], p[3] = p[1] + (want[1] - p[1]) * k, p[2] + (want[2] - p[2]) * k, p[3] + (want[3] - p[3]) * k
    cam:K2_SetActorLocationAndRotation(V(p[1], p[2], p[3]), facing(p, aim), false, {}, true)
end

function Selfie.start(menu)
    Menu, log = menu, menu.log
    menu.lookAtYourself = Selfie.toggle
    menu.lookingAtYourself = function() return state ~= nil end
end
function Selfie.run()
    -- left on by an earlier run (Reload Mods): take it over. Looked up among the cameras that exist, never by a saved path alone.
    local saved = Store.get("_selfie", "")
    if saved ~= "" then
        ExecuteInGameThread(function()
            local cam, toggled, pawn = saved:match("^(.-)|(%d)|(.*)$")
            for _, c in ipairs(FindAllOf("CameraActor") or {}) do
                if valid(c) and path(c) == cam then
                    local p = c:K2_GetActorLocation()
                    state = { cam = cam, pawn = pawn, toggled = toggled == "1", opts = {}, pos = { p.X, p.Y, p.Z } }
                    log("look at yourself: taken over from before the reload")
                end
            end
            if not state then Store.set("_selfie", "") end
        end)
    end
    LoopInGameThreadAfterFrames(1, function() if state then try("following you", follow) end end)
end
return Selfie
