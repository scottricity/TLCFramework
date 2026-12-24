-- Adds a button to the game's pause menu, directly below "Options".
-- How the game's menus work (read from the executable, game version 0.11.0):
--  * Every button has a hidden navigation index. The menu numbers its buttons when it is built; a button with
--    index -1 cannot be selected and its clicks are ignored. The game's own lists renumber after adding buttons
--    at runtime; Lua cannot call that, so number() below does the same thing.
--  * On a click the pause menu looks up UserData.Name in its action table and, if it is not there, runs action
--    number UserData.Index. 0 is "Continue"; numbers above 11 do nothing, hence NO_ACTION.
-- Never reuse one of the game's own buttons: their actions run inside the game and cannot be detached.
local PauseMenu = {}
local CLASS = "/Script/Voyage.VoyageInGameMenuWidget"
local AFTER = "OptionsBtn"
local COLLAPSED = 1 -- ESlateVisibility
local NO_ACTION = 200
-- The game's own save button. Its action opens the window for choosing a backup slot, the one the save stations use, from anywhere;
-- it is only hidden in the released game ("Backup (Dev only)", BuildVisibility 3). Read from the executable of 2026-12-17.
local SAVE, SAVE_ACTION, ALWAYS = "SaveBtn", 1, 0 -- EInGameMenuOption::Save; BuildVisibility 0 leaves the button as it is
local NAV, NAV_OFFSET = "TLCNavigationIndex", 0x520 -- int32 in VoyageFocusableWidget, not reflected

-- Numbers all buttons in visual order, ours included. Touches nothing unless the game's own buttons hold exactly
-- what the index should look like: 0 first, then rising. Returns true if our button has a valid index.
local function number(menu, btn)
    if btn.UserData.Index ~= NO_ACTION then return false, "the button has no safe action number" end
    local mine = btn[NAV]
    if type(mine) ~= "number" then return false, "index not readable" end
    local panel = menu.NavigationContainerRootPanel
    local all, name, last, ours = {}, btn:GetFullName(), -1, false
    for i = 0, panel:GetChildrenCount() - 1 do
        local w = panel:GetChildAt(i)
        all[#all + 1] = w
        if w:GetFullName() == name then
            ours = true
        else
            local v = w[NAV]
            if type(v) ~= "number" or v <= last or v > 64 or (last == -1 and v ~= 0) then
                return false, ("unexpected index %s at position %d"):format(tostring(v), i)
            end
            last = v
        end
    end
    if not ours then return false, "button is not in the menu" end
    if mine >= 0 and mine < #all and all[mine + 1]:GetFullName() == name then return true end -- already done
    if mine ~= -1 then return false, "unexpected index " .. mine .. " on our button" end
    for i, w in ipairs(all) do w[NAV] = i - 1 end
    return true
end
local MENU_CLICK = "/Script/Voyage.VoyageBaseMenuUserWidget:OnMenuButtonActivation"
local COPY = { "bOverrideRootSize", "WidthOverride", "HeightOverride", "MinDesiredWidth", "MinDesiredHeight", "MaxDesiredWidth",
    "MaxDesiredHeight", "bShowBackground", "bOverrideMainFont", "MainFontOverrideSize", "bOverrideMainFontPadding",
    "bOverrideMainFontTransformPolicy", "MainFontTextTransformPolicy", "VisualStyle",
    "bCanFocus", "bCanHover", "bFocusOnHover", "bRememberFocus", "bCanSelect", "bFocusOnSelect", "bFocusOnActivation",
    "bFocusOnTriggerProgressBegin", "RememberState", "HideOnPlatforms",
    "LeftMouseActivation", "DoubleClickActivation", "RightMouseActivation", "PrimaryActionActivation", "SecondaryActionActivation",
    "FocusableSoundData", "InputContextAsset", "bShowButtonInfoContainer" }

local function valid(o) return o ~= nil and o.IsValid ~= nil and o:IsValid() end
local function shortName(w) return w:GetFName():ToString() end

local function readSlot(w)
    local s = w.Slot
    if not valid(s) then return nil end
    local p, z = s.Padding, s.Size
    return { pad = { Left = p.Left, Top = p.Top, Right = p.Right, Bottom = p.Bottom },
        size = { Value = z.Value, SizeRule = z.SizeRule }, h = s.HorizontalAlignment, v = s.VerticalAlignment }
end

local function writeSlot(s, d)
    if not (valid(s) and d) then return end
    s:SetPadding(d.pad) s:SetSize(d.size) s:SetHorizontalAlignment(d.h) s:SetVerticalAlignment(d.v)
end

local function bindings(w)
    local n = {}
    for _, b in ipairs(w.OnActivation:GetBindings() or {}) do
        local k = b.Object:GetFullName() .. "|" .. b.FunctionName:ToString()
        n[k] = n[k] or { n = 0, obj = b.Object, fn = b.FunctionName:ToString() }
        n[k].n = n[k].n + 1
    end
    return n
end

-- Before the button joins the panel again: a button the game constructs hides itself by BuildVisibility and takes its text from Text.
local function prepareSave(w, label)
    local action = w.UserData.Index
    if action ~= SAVE_ACTION then error("its action is " .. tostring(action) .. ", not saving; left hidden") end
    w.BuildVisibility = ALWAYS
    w.Text = FText(label)
    return true
end
local function showSave(w, label, model)
    if valid(w.MainTB) then w:SetText(FText(label), 0) end
    w:SetVisibility(model:GetVisibility())
    return true
end

-- Re-adding a button makes the game construct it again; make sure a click still fires exactly once.
local function restoreBindings(w, before)
    local after = bindings(w)
    for k, b in pairs(before) do
        local have = after[k] and after[k].n or 0
        for _ = have + 1, b.n do w.OnActivation:Add(b.obj, b.fn) end
        for _ = b.n + 1, have do w.OnActivation:Remove(b.obj, b.fn) end
    end
end

-- Logs how our button differs from the game's, for when the menu refuses to select it.
local function explain(menu, btn, log)
    local panel = menu.NavigationContainerRootPanel
    local own, moved, at
    for i = 0, panel:GetChildrenCount() - 1 do
        local w = panel:GetChildAt(i)
        if shortName(w) == AFTER then own = w elseif shortName(w) == "MacrosBtn" then moved = w end
        if w:GetFullName() == btn:GetFullName() then at = i end
    end
    local function read(w, f) local ok, v = pcall(f, w) return ok and tostring(v) or "error" end
    local checks = {
        container = function(w) return menu:GetParentNavigationContainerIndex(w) end,
        enabled = function(w) return w:GetIsEnabled() end, visible = function(w) return w:IsVisible() end,
        visibility = function(w) return w:GetVisibility() end, unavailable = function(w) return w:IsUnavailable() end,
        state = function(w) return w:GetVisualStateMask() end,
        owner = function(w) return menu:GetMostOuterBaseMenuUserWidget(w):GetFullName() end,
    }
    for _, f in ipairs(COPY) do checks[f] = function(w) return w[f] end end
    local diff = {}
    for name, f in pairs(checks) do
        local a, b = read(btn, f), read(own, f)
        if a ~= b and not a:find("UObject") then diff[#diff + 1] = ("%s: ours=%s game=%s"):format(name, a, b) end
    end
    table.sort(diff)
    log("pause menu check: position %s of %d, largest index %s, panel container %s", tostring(at), panel:GetChildrenCount(),
        read(panel, function(p) return menu:GetLargestNavigationIndex(p) end), read(panel, function(p) return menu:GetNavigationContainerIndex(p) end))
    log("pause menu check: nearest to our position is %s", read(panel, function(p) return shortName(menu:GetNearestFocusableWidget(p, at)) end))
    log("pause menu check: differences: %s", #diff > 0 and table.concat(diff, " | ") or "none")
    if moved then log("pause menu check: a button we moved can be selected: %s", tostring(menu:FocusNavigation(moved))) end
    if own then menu:FocusNavigation(own) end -- leave the selection next to ours
end

-- deps: try, log, connect(widget, fn), saveLabel (text of the game's save button; nil or false leaves it hidden)
function PauseMenu.start(label, onClick, deps)
    local try, log = deps.try, deps.log

    try("navigation index", function()
        RegisterCustomProperty({ Name = NAV, Type = PropertyTypes.IntProperty,
            BelongsToClass = "/Script/Voyage.VoyageFocusableWidget", OffsetInternal = NAV_OFFSET })
    end)
    local function numbered(e)
        local ok, done, why = pcall(number, e.menu, e.btn)
        if not ok then done, why = false, done end
        if not done and why ~= e.why then
            e.why = why
            log("pause menu: '%s' not numbered yet: %s", label, tostring(why))
        end
        return ok and done
    end

    -- Our buttons: full name -> { menu=, btn=, press=, last= }
    local live = {}

    -- The game's own buttons become the selected one when clicked, so they are still highlighted when
    -- you come back. Ours asks for that explicitly.
    local function names(delegate)
        local t = {}
        for _, b in ipairs(delegate:GetBindings() or {}) do t[#t + 1] = b.FunctionName:ToString() end
        return t
    end
    local function has(t, name) for _, v in ipairs(t) do if v == name then return true end end return false end
    -- Two routes: the pointer event (mouse), and the activation event in case the game does send it.
    local function wire(e)
        local a, c = e.btn.OnActivation, e.btn.OnPointerClickDelegate
        if not has(names(a), "SubBtnClicked") then deps.connect(e.btn, e.press) end
        if not has(names(c), "SubBtnClicked") then c:Add(e.btn, "SubBtnClicked") end
    end

    local function connect(menu, btn)
        local e = { menu = menu, btn = btn, last = -1 }
        function e.press()
            local now = os.clock()
            if now - e.last < 0.3 then return end -- one click can arrive by both routes below
            e.last = now
            ExecuteInGameThreadAfterFrames(1, function() -- let the game finish with the click first
                try("select button", function()
                    if not valid(menu) then return end
                    numbered(e)
                    if menu:FocusNavigation(btn) then
                        if not e.told then e.told = true log("pause menu: the game accepts '%s' as a selectable button", label) end
                        return
                    end
                    log("pause menu: the game refused to select '%s'", label)
                    explain(menu, btn, log)
                end)
                onClick()
            end)
        end
        live[btn:GetFullName()] = e
        wire(e)
        numbered(e)
    end

    -- The game may reset a button's events when it constructs it again, so keep them in place.
    local function keepConnected()
        for name, e in pairs(live) do
            if valid(e.btn) and valid(e.menu) then wire(e) numbered(e) else live[name] = nil end
        end
    end
    local function onMenuClick(_, widget)
        local w = widget and widget:get()
        local e = valid(w) and live[w:GetFullName()]
        if e then try("button", e.press) end
    end

    local function inject(menu)
        if not valid(menu) then return true end -- gone; stop trying
        local panel = menu.NavigationContainerRootPanel
        if not valid(panel) or panel:GetChildrenCount() == 0 then return false end

        local all, kids, at, save = {}, {}, nil, nil
        for i = 0, panel:GetChildrenCount() - 1 do all[#all + 1] = panel:GetChildAt(i) end
        for _, w in ipairs(all) do
            local name = shortName(w)
            if name:match("_C_%d+$") then
                panel:RemoveChild(w) -- added by us before a hot reload
            else
                if name == "LoadFromFileBtn" and w.Text:ToString() == label then w:SetVisibility(COLLAPSED) end -- undo an earlier version
                kids[#kids + 1] = w
                if name == AFTER then at = #kids elseif name == SAVE then save = w end
            end
        end
        if not at then return true end -- not a complete pause menu; leave it alone
        local model = kids[at]
        local modelSlot = readSlot(model)
        if deps.saveLabel then
            if not save then log("pause menu: this version of the game has no save button")
            elseif not try("save button", prepareSave, save, deps.saveLabel) then save = nil end
        end
        -- It initializes itself when it joins the panel; until then only set properties, call nothing.
        local btn = StaticConstructObject(model:GetClass(), menu.WidgetTree)
        btn.bAutoBindToOwningMenuWidget = true
        for _, f in ipairs(COPY) do pcall(function() btn[f] = model[f] end) end
        btn.Text = FText(label)
        try("no action", function() btn.UserData.Index = NO_ACTION end)

        local later = {}
        for i = at + 1, #kids do
            later[#later + 1] = { w = kids[i], slot = try("read slot", readSlot, kids[i]), binds = try("read clicks", bindings, kids[i]) }
        end
        for i = #later, 1, -1 do panel:RemoveChild(later[i].w) end
        local ok, slot = pcall(function() return panel:AddChildToVerticalBox(btn) end)
        for _, l in ipairs(later) do -- always put the game's own buttons back
            local s = try("restore button", function() return panel:AddChildToVerticalBox(l.w) end)
            try("restore slot", writeSlot, s, l.slot)
            if l.binds then try("restore clicks", restoreBindings, l.w, l.binds) end
        end
        if deps.saveLabel and save and try("showing the save button", showSave, save, deps.saveLabel, model) then
            log("pause menu: the game's save button is shown as '%s'", deps.saveLabel)
        end
        if not ok then log("pause menu: could not add button: %s", tostring(slot)) return true end
        try("button slot", writeSlot, slot, modelSlot)
        if valid(btn.MainTB) then btn:SetText(FText(label), 0) end
        connect(menu, btn)
        try("focus refresh", function() menu:InvalidateFocus() end)
        log("pause menu: added '%s' (%d moved)", label, #later)
        return true
    end

    local function attempt(menu, left)
        ExecuteInGameThreadAfterFrames(1, function()
            local done = try("pause menu", inject, menu)
            if done == false and left > 0 then attempt(menu, left - 1) end
        end)
    end

    try("menu click hook", RegisterHook, MENU_CLICK, onMenuClick)
    LoopInGameThreadWithDelay(100, function() try("pause menu connection", keepConnected) end)
    NotifyOnNewObject(CLASS, function(menu) attempt(menu, 60) end)
    ExecuteInGameThread(function() -- menus that already exist when the mod is hot reloaded
        for _, menu in ipairs(FindAllOf("VoyageInGameMenuWidget") or {}) do attempt(menu, 60) end
    end)
end

return PauseMenu
