-- The orange icon in the bottom right corner of every slot that shows a modded item: inventory, action bar, equipment, holster, build and
-- crafting lists. All of these are VoyageInventoryItem widgets with one overlay around everything; the icon is added to that overlay.
-- Which items are modded: those declared in a mod's items.json (items.lua).
--
-- Menus delete their slots when they close, which rules out two ways of remembering them:
--   by object: using a reference to something the game has deleted crashes it;
--   by name: looking up something that is gone makes UE4SS search every object of the game, 12 ms each. Forty in a row froze the game for
--   0.4 s (UE4SS.log of 2026-12-16 10:33).
-- So nothing is remembered but names that are only compared: each pass asks for the slots there are now, which takes a fraction of a ms.
local Badge = {}
local SIZE, EDGE = 22, 3                  -- size of the icon and its distance from the corner, in the game's UI units
local SHARE, EVERY = 60, 100              -- slots looked at in one pass, and ms between passes
local MARK = 0.998                        -- the icon's opacity, by which it is recognised
local COLLAPSED, NO_HIT = 1, 3            -- ESlateVisibility
local file = ((debug.getinfo(1, "S").source:sub(2):match("^(.*[/\\])") or "") .. "../assets/modded.png")

local function valid(o) return o ~= nil and o ~= false and o.IsValid ~= nil and o:IsValid() end
local function path(o) return o:GetFullName():match("^%S+ (.+)$") end

function Badge.start(Menu, Items)
    local modded, any = {}, false
    local option = Menu.tab("General"):toggle{ id = "badge", text = "Mark modded items", default = true, desc = "Shows an orange icon in the corner of every slot that holds an item from a mod." }
    local marked = {}                     -- names of slots whose icon is showing
    local texture                         -- name of the picture
    local at, failures, broken = 0, 0, false

    -- Only called when an icon is made. The game drops the picture once no icon uses it.
    local function picture(world)
        local t = texture and StaticFindObject(texture)
        if not valid(t) then
            t = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary"):ImportFileAsTexture2D(world, file)
            if not valid(t) then error("the game could not read " .. file) end
            texture = path(t)
        end
        return t
    end
    local function outermost(w, overlay)
        local best, p = nil, w.ItemIconImage
        for _ = 1, 20 do
            p = valid(p) and p:GetParent() or nil
            if not valid(p) then break end
            if p:IsA(overlay) then best = p end
        end
        return best
    end
    local function find(over, image)
        for i = over:GetChildrenCount() - 1, 0, -1 do
            local c = over:GetChildAt(i)
            if valid(c) and c:IsA(image) and math.abs(c.ColorAndOpacity.A - MARK) < 1e-4 then return c end
        end
    end
    local function look(w, on)
        if not valid(w) or not w:IsVisible() then return end
        local item = w:GetItem()
        local want = on and valid(item) and modded[path(item)] or false
        if not want and not next(marked) then return end -- nothing to show, nothing to take away
        local name = w:GetFullName()
        if not want and not marked[name] then return end
        local image = StaticFindObject("/Script/UMG.Image")
        local over = outermost(w, StaticFindObject("/Script/UMG.Overlay"))
        local icon = over and find(over, image)
        if want and over and not icon then
            local p = picture(w)
            icon = StaticConstructObject(image, w.WidgetTree)
            icon:SetColorAndOpacity({ R = 1, G = 1, B = 1, A = MARK })
            local slot = over:AddChildToOverlay(icon)
            slot:SetHorizontalAlignment(3) -- right
            slot:SetVerticalAlignment(3)   -- bottom
            slot:SetPadding({ Left = 0, Top = 0, Right = EDGE, Bottom = EDGE })
            icon:SetBrushFromTexture(p, false)
            icon:SetDesiredSizeOverride({ X = SIZE, Y = SIZE })
            marked[name] = nil
        end
        if icon and want ~= (marked[name] or false) then icon:SetVisibility(want and NO_HIT or COLLAPSED) end
        marked[name] = want or nil
    end

    function Badge.run()
        for _, i in ipairs(Items.all()) do modded[i.path .. "." .. i.name] = true any = true end
        if not any then return end
        LoopInGameThreadWithDelay(EVERY, function()
            if broken then return end
            local on = Menu.value(option)
            if not on and not next(marked) then return end
            local now = FindAllOf("VoyageInventoryItem") or {}
            for _ = 1, math.min(SHARE, #now) do
                at = at % #now + 1
                local ok, err = pcall(look, now[at], on)
                if not ok then
                    failures = failures + 1
                    if failures == 1 then Menu.log("badge: %s", tostring(err)) end
                    if failures >= 10 then broken = true Menu.log("badge: given up after 10 failures") return end
                end
            end
        end)
    end
end

return Badge
