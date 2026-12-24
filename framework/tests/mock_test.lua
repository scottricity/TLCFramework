-- Runs the framework against a fake game. Usage: lua mock_test.lua <path to TLCFramework>
local SETTINGS = arg[1] .. "/settings.lua"; os.remove(SETTINGS) -- the store writes here; never leave a test file where install.ps1 could pick it up
local base = arg[1]; local dir = base .. "/Scripts"; package.path = dir .. "/?.lua;" .. package.path
local out, realPrint = {}, print
local function quiet(f, ...) print = function(s) out[#out + 1] = s end; local r = { pcall(f, ...) }; print = realPrint; assert(r[1], r[2]); return r[2] end
local function text() return table.concat(out) end
local function fstr(x) return { ToString = function() return x end } end
local hooks, keys, loops, n, dialogOpen, restarted = {}, {}, {}, 0, false, 0

-- Objects ------------------------------------------------------------------
local obj
local function slot() return obj{ SetPadding = function(s, p) s.pad = p end, SetSize = function(s, z) s.size = z end,
    Padding = { Left = 0, Top = 2, Right = 0, Bottom = 2 }, Size = { Value = 1, SizeRule = 0 }, HorizontalAlignment = 0, VerticalAlignment = 0 } end
function obj(t)
    n = n + 1; t = t or {}; local id, kids = n, {}
    t.kids = kids; t.IsValid = function() return true end; t.GetFullName = function() return "Obj_" .. id end
    local function add(_, w) kids[#kids + 1] = w; w.parent = t; w.Slot = slot(); return w.Slot end
    t.AddChild = t.AddChild or add
    for _, k in ipairs({ "VerticalBox", "HorizontalBox", "WrapBox", "Overlay" }) do t["AddChildTo" .. k] = t["AddChildTo" .. k] or add end
    t.GetChildrenCount = t.GetChildrenCount or function() return #kids end; t.GetChildAt = t.GetChildAt or function(_, i) return kids[i + 1] end
    t.GetParent = t.GetParent or function() return t.parent end; t.SetVisibility = function(_, v) t.vis = v end
    t.SetActiveWidgetIndex = function(_, i) t.index = i end
    return setmetatable(t, { __index = function(_, k) if k:match("^Set") or k == "InvalidateFocus" then return function() end end end })
end
local made = {}
local function widget(class)
    local w = obj{ class = class, Font = {} }
    w.MainTB = { IsValid = function() return true end, Font = {} }
    w.IsA = function() return class.path:match("Button") ~= nil or class.path:match("Tab") ~= nil end
    w.IsChecked = function() return w.c end; w.SetIsChecked = function(_, v) w.c = v end
    w.GetValue = function() return w.v end; w.SetValueAndMinMax = function(_, v) w.v = v end; w.SetValue = function(_, v) w.v = v end
    w.IsDragging = function() return false end; w.IsHovered = function() return w.hover or false end
    w.GetSelectedIndex = function() return w.i end; w.SetSelectedIndexK2 = function(_, i) w.i = i end
    w.ClearOptionsK2 = function() end; w.AddOptionK2 = function() end
    w.SetText = function(_, t) w.text = t.s end; w.SetTextColor = function(_, c) w.color = c end
    w.OnActivation = { Clear = function() w.bound = nil end, Add = function(_, o, f) assert(o == w); w.bound = f end,
        GetBindings = function() return w.bound and { { Object = w, FunctionName = fstr(w.bound) } } or {} end }
    local pc_ = {}; w.OnPointerClickDelegate = { Clear = function() pc_ = {} end, Add = function(_, o, f) pc_[#pc_ + 1] = { Object = o, FunctionName = fstr(f) } end, GetBindings = function() return pc_ end }
    made[#made + 1] = w; return w
end
local function find(t) for i = #made, 1, -1 do if made[i].text == t then return made[i] end end error("no widget '" .. t .. "'") end
local function click(w) assert(w.bound == "SubBtnClicked", "not connected: " .. tostring(w.text)); for _, f in pairs(hooks) do quiet(f, { get = function() return w end }) end end
local function tick() for _, f in ipairs(loops) do quiet(f) end end

-- UE4SS --------------------------------------------------------------------
Key = {}; for i = 1, 10 do Key["F" .. i] = i end
FText = function(s) assert(type(s) == "string", "FText needs a string"); return { s = s } end
function RegisterHook(p, f) hooks[p] = f end
function RegisterKeyBind(k, f) keys[k] = f end
function LoopInGameThreadWithDelay(_, f) loops[#loops + 1] = f end
function LoopInGameThreadAfterFrames(_, f) loops[#loops + 1] = f end
function ExecuteInGameThread(f) f() end
function ExecuteInGameThreadWithDelay(_, f) f() end
function ExecuteInGameThreadAfterFrames(_, f) f() end
function RestartCurrentMod() restarted = restarted + 1 end
function LoadAsset() end
PropertyTypes = { IntProperty = {} }; local exposed
function RegisterCustomProperty(i) exposed = i end
local IDX = "TLCNavigationIndex"
local newObj; function NotifyOnNewObject(_, f) newObj = f end
function IterateGameDirectories() return { Game = { Binaries = { Win64 = { ue4ss = { Mods = { TLCFramework = { mods = { __name = "mods", Example = {}, Broken = {} } } } } } } } } end
local imc = { IsValid = function() return true end, DefaultKeyMappings = { Mappings = { ForEach = function(_, f) f(1, { get = function() return { Key = { KeyName = fstr("F7") } } end }) end } } }
function StaticFindObject(p)
    if p:find("Default__Widget") then return obj{ Create = function(_, _, c) return widget(c) end } end
    if p:find("IMC_") then return imc end
    if p:find("RootTabControl") then return obj{ TabControlWidgetClass = obj{ path = "GameTab" } } end
    return obj{ path = p }
end
local blocks = {}
function FName(x) return fstr(x) end
function StaticConstructObject(c, outer)
    if c.path == "Button" then -- new buttons start without an index, and with action 0 -- a button made inside a menu; functions only work once it is in a panel
        local w = widget(c); w[IDX] = -1; w.UserData = { Index = 0 }; w.GetFName = function() return fstr("BP_FocusableButton_C_" .. n) end; w.GetOuter = function() return outer end
        return w
    end
    local o = obj{ path = c.path }
    if c.path:find("TextBlock") then o.SetText = function(_, t) o.text = t.s end; o.SetColorAndOpacity = function(_, c) o.r = c.SpecifiedColor.R end; blocks[#blocks + 1] = o end
    return o
end
local pc = obj{ Player = obj(), HasActiveDialog = function() return dialogOpen end }
local shown, dialog = 0, nil
local gi = obj{ ShowDialogK2 = function()
    shown = shown + 1; dialogOpen = true
    local closeBtn = obj{ Click = function() dialogOpen = false end }
    local nav = obj(); nav:AddChild(closeBtn); local size = obj(); size:AddChild(nav); obj():AddChild(size)
    dialog = obj{ CustomOverlay = obj(), TitleOverlay = obj(), BodyOverlay = obj(), FooterOverlay = obj(), WidgetTree = obj(), TitleTB = obj{ Font = {} }, NavigationContainerRootPanel = nav }
    dialog.CustomOverlay:AddChild(obj()); return dialog end }
function FindFirstOf() return gi end
local pauseMenu = obj{ vis = 4 } pauseMenu.GetVisibility = function() return pauseMenu.vis end pauseMenu.SetVisibility = function(_, v) pauseMenu.vis = v end
pauseMenu.GetFullName = function() return "WBP_InGameMenu_C /Engine/Transient.GameEngine.PauseMenu" end
function FindAllOf(c) if c == "PlayerController" then return { pc } end if c == "VoyageInGameMenuWidget" then return { pauseMenu } end end

-- Startup: the good mod loads, the broken one is reported and does not stop anything.
quiet(dofile, dir .. "/main.lua")
assert(text():find("mod 'Example' loaded") and text():find("mod 'Broken' failed to load"), text())
quiet(keys[10])
assert(shown == 1 and text():find("menu opened with 2 tabs, 7 rows"), text())
quiet(keys[10]); assert(shown == 1, "second press must not stack windows")
assert(dialog.CustomOverlay.kids[1].vis == 1 and dialog.TitleOverlay.vis == 1, "dialog's own content must be hidden")

-- Tabs.
local gameTabs = {}
for _, w in ipairs(made) do if w.class.path == "GameTab" then gameTabs[#gameTabs + 1] = w end end
assert(#gameTabs == 2, "should use the game's tab widget")
local general, example = gameTabs[1], gameTabs[2]
local function block(t) for i = #blocks, 1, -1 do if blocks[i].text == t then return blocks[i] end end error("no text '" .. t .. "'") end
local titleTB, gl, el = blocks[1], block("General"), block("Example")
local infoTB; for _, b in ipairs(blocks) do if b ~= titleTB and b ~= gl and b ~= el then infoTB = b end end
assert(gl.vis == 3 and el.vis == 3, "labels must let clicks through to the tab")
assert(titleTB.text == "GENERAL" and gl.r == 1 and el.r < 1 and el.r > 0.2, "both tab labels must be visible")
example.hover = true; tick(); assert(el.r == 1 and gl.r == 1, "hover brightens"); example.hover = false; tick(); assert(el.r < 1 and el.r > 0.2, "and stays readable afterwards")
click(example); assert(titleTB.text == "EXAMPLE" and el.r == 1 and gl.r < 1, "tab must switch")
dialog.SetRenderOpacity = function(_, v) dialog.opacity = v end
local found = StaticFindObject
StaticFindObject = function(p) if p == "/Engine/Transient.GameEngine.PauseMenu" then return pauseMenu end return found(p) end
package.loaded.menu.tabs[2].opacity = function() return 0.4 end tick(); assert(dialog.opacity == 0.4, "a tab with an opacity makes the window see-through")
assert(pauseMenu.vis == 2, "and hides the pause menu behind it")
click(general) tick(); assert(dialog.opacity == 1 and pauseMenu.vis == 4, "and the other tabs are solid again, the pause menu back as it was") click(example) tick() package.loaded.menu.tabs[2].opacity = nil tick(); assert(dialog.opacity == 1)
find("Test slider").hover = true; tick()
assert(titleTB.text == "TEST SLIDER" and infoTB.text:find("steps of 5"), "hovering shows the description")
find("Test slider").hover = false; click(general)
find("Reload Mods").hover = true; tick()
assert(infoTB.text:find("Loaded: Example") and infoTB.text:find("Broken"), infoTB.text)

-- Controls.
local tg, sl, li, bt = find("Test toggle"), find("Test slider"), find("Test list"), find("Test button")
tg.c = false; sl.v = 73.6; li.i = 2; tick(); click(bt)
assert(sl.v == 75 and text():find("slider %-> 75") and text():find("list %-> 3 %(High%)") and bt.text == "Clicked 1x", text())
package.loaded.menu.tabs[2].opacity = 0.4 click(example) tick() assert(pauseMenu.vis == 2)
dialogOpen = false; tick(); tick(); tick(); assert(text():find("menu closed"), text())
assert(pauseMenu.vis == 4, "closing the window from a see-through tab brings the pause menu back") package.loaded.menu.tabs[2].opacity = nil
quiet(keys[10]); assert(find("Test slider").v == 75 and find("Test list").i == 2 and find("Test toggle").c == false, "values must persist")
find("Clicked 1x")

-- Reload: closes the window, restarts, and the next start opens it again once.
click(find("Reload Mods"))
assert(restarted == 1 and not dialogOpen, "reload must close the window and restart")
for k in pairs(package.loaded) do if ("config store keys menu window general loader pausemenu"):find(k, 1, true) then package.loaded[k] = nil end end
local s0 = shown; quiet(dofile, dir .. "/main.lua"); assert(shown == s0 + 1, "menu must reopen after a reload")
dialogOpen = false
for k in pairs(package.loaded) do if ("config store keys menu window general loader pausemenu"):find(k, 1, true) then package.loaded[k] = nil end end
quiet(dofile, dir .. "/main.lua"); assert(shown == s0 + 1, "but only once")
print("window checks passed")

-- Pause menu: Mods goes below Options, the rest keeps order, slots and single click bindings.
local function pauseButton(name)
    local w = obj(); w.GetFName = function() return fstr(name) end; w.GetClass = function() return { path = "Button" } end; w.Slot = slot()
    w.b = { { Object = pc, FunctionName = fstr("OnMenuButtonActivation") } }
    w.OnActivation = { GetBindings = function() return w.b end, Clear = function() w.b = {} end,
        Add = function(_, o, f) table.insert(w.b, { Object = o, FunctionName = fstr(f) }) end, Remove = function() table.remove(w.b) end }
    return w
end
local clock = 100; os.clock = function() return clock end
local function closeWindow() dialogOpen = false; clock = clock + 1; tick(); tick(); tick() end
local function via(hook, ...) for p, f in pairs(hooks) do if p:find(hook) then quiet(f, ...) end end end
local function pauseMenu(names, hiddenSpare)
    local m = { kids = {}, removed = {} }
    local kids = m.kids
    for _, k in ipairs(names) do
        local w = pauseButton(k); w.Text = fstr(k); w.vis = 4
        if k == "SaveBtn" or k == "LoadFromFileBtn" and hiddenSpare then w.vis, w.BuildVisibility, w.UserData = 1, 3, { Index = k == "SaveBtn" and (SAVE_INDEX or 1) or 7 } end
        w.SetVisibility = function(_, v) w.vis = v end
        w.GetVisibility = function() return w.vis end; w.SetText = function(_, t) w.text = t.s; w.Text = fstr(t.s) end; w.MainTB = obj()
        kids[#kids + 1] = w
    end
    for i, w in ipairs(kids) do w[IDX] = i - 1 end
    local panel = obj{ GetChildrenCount = function() return #kids end, GetChildAt = function(_, i) return kids[i + 1] end,
        RemoveChild = function(_, w) for i, k in ipairs(kids) do if k == w then table.remove(kids, i) end end end,
        AddChildToVerticalBox = function(_, w) kids[#kids + 1] = w; w.Slot = slot()
            if w.BuildVisibility == 3 then w.vis = 1 end -- constructed again: hides itself
            if w.b then table.insert(w.b, { Object = pc, FunctionName = fstr("OnMenuButtonActivation") }) end -- game binds again
            return w.Slot end }
    m.menu = obj{ WidgetTree = obj(), NavigationContainerRootPanel = panel, GameMenuOptionsMap = { Remove = function(_, k) m.removed[k:ToString()] = true end },
        FocusNavigation = function(_, w) if w[IDX] < 0 then return false end m.selected = w; return true end }
    quiet(newObj, m.menu)
    local t = {}; for _, k in ipairs(kids) do t[#t + 1] = k.text or k:GetFName():ToString() end; m.order = table.concat(t, ",")
    return m
end
local function bound(d) local t = {}; for _, b in ipairs(d:GetBindings()) do t[#t + 1] = b.FunctionName:ToString() end; return table.concat(t, ",") end
closeWindow()
local m = pauseMenu({ "ContinueBtn", "LoadFromFileBtn", "OptionsBtn", "MacrosBtn", "ExitBtn" }, true)
local mods = m.kids[4]
assert(m.order == "ContinueBtn,LoadFromFileBtn,OptionsBtn,Mods,MacrosBtn,ExitBtn", m.order)
assert(m.kids[2].vis == 1 and bound(m.kids[2].OnActivation) == "OnMenuButtonActivation", "the game's developer button must stay hidden and untouched")
assert(mods.bAutoBindToOwningMenuWidget == true and mods:GetOuter() == m.menu.WidgetTree, "button must belong to the menu")
assert(#m.kids[5].b == 1 and #m.kids[6].b == 1 and m.kids[5].Slot.pad.Top == 2, "one click connection each, slots kept")
local ref = { get = function() return mods end }
assert(exposed.OffsetInternal == 0x520 and mods.UserData.Index == 200, "must have a harmless action number")
local function idx() local t = {}; for i, w in ipairs(m.kids) do t[i] = w[IDX] end; return table.concat(t, ",") end
assert(idx() == "0,1,2,3,4,5", "buttons must be numbered in visual order: " .. idx()); tick(); assert(idx() == "0,1,2,3,4,5")
assert(bound(mods.OnPointerClickDelegate) == "SubBtnClicked", "pointer click must be connected")
local before = shown; via("SubBtnClicked", ref); assert(shown == before + 1 and m.selected == mods, "Mods must open and become selected")
assert(text():find("the game accepts 'Mods'"), text())
-- The game resets the button's events: they must come back, once.
closeWindow(); mods.OnPointerClickDelegate:Clear(); mods.OnActivation:Clear(); tick(); tick()
assert(bound(mods.OnPointerClickDelegate) == "SubBtnClicked" and bound(mods.OnActivation) == "SubBtnClicked", "must be put back once")
before = shown; via("OnMenuButtonActivation", {}, ref); via("SubBtnClicked", ref); via("SubBtnClicked", ref); assert(shown == before + 1, "exactly one window per click")
closeWindow(); before = shown; via("OnMenuButtonActivation", {}, { get = function() return m.kids[3] end }); assert(shown == before, "other buttons are left alone")
-- Same menu after a hot reload: replaced, not added twice. A menu without Options is left alone.
quiet(newObj, m.menu); assert(#m.kids == 6, "must not be added twice")
assert(#pauseMenu({ "ContinueBtn" }, false).kids == 1)
-- The menu is not numbered yet when we get there: wait for the game, then join in.
local late = pauseMenu({ "ContinueBtn", "OptionsBtn", "ExitBtn" }, false)
for _, w in ipairs(late.kids) do w[IDX] = -1 end
tick(); assert(late.kids[3][IDX] == -1, "must wait for the game's own numbering")
late.kids[1][IDX], late.kids[2][IDX], late.kids[4][IDX] = 0, 1, 2; tick()
assert(late.kids[3].text == "Mods" and late.kids[3][IDX] == 2 and late.kids[4][IDX] == 3)
-- After a game update the hidden field may be something else: write nothing, and the window still opens.
local odd = pauseMenu({ "ContinueBtn", "OptionsBtn", "ExitBtn" }, false)
for i, w in ipairs(odd.kids) do w[IDX] = 7000 - i end
tick(); for i, w in ipairs(odd.kids) do assert(w[IDX] == 7000 - i, "must not write to an unexpected field") end
odd.kids[3][IDX] = -1; tick(); assert(odd.kids[3][IDX] == -1 and odd.kids[1][IDX] == 6999)
closeWindow(); before = shown; via("SubBtnClicked", { get = function() return odd.kids[3] end })
assert(shown == before + 1 and text():find("the game refused to select 'Mods'") and text():find("pause menu check: differences"), text())
-- The game's hidden save button: shown under our name, still running the game's own save action, also when it is moved and constructed again.
local s = pauseMenu({ "ContinueBtn", "OptionsBtn", "SaveBtn", "LoadFromFileBtn", "ExitBtn" }, true)
local sb = s.kids[4]
assert(s.order == "ContinueBtn,OptionsBtn,Mods,Save Backup,LoadFromFileBtn,ExitBtn", s.order)
assert(sb.vis == 4 and sb.UserData.Index == 1 and sb.BuildVisibility == 0, "shown, with the game's action")
assert(bound(sb.OnActivation) == "OnMenuButtonActivation", "the game handles its click, once: " .. bound(sb.OnActivation))
assert(s.kids[5].vis == 1 and s.kids[5].BuildVisibility == 3, "the other developer button stays hidden")
tick(); for i, w in ipairs(s.kids) do assert(w[IDX] == i - 1) end
before = shown; via("OnMenuButtonActivation", {}, { get = function() return sb end }); assert(shown == before, "it does not open the Mods window")
quiet(newObj, s.menu); assert(#s.kids == 6 and sb.vis == 4 and #sb.b == 1, "the same after a hot reload")
local early = pauseMenu({ "ContinueBtn", "SaveBtn", "OptionsBtn", "ExitBtn" }, true); assert(early.kids[2].vis == 4 and early.kids[2].text == "Save Backup", "also when it is above Options")
SAVE_INDEX = 5; local moved = pauseMenu({ "ContinueBtn", "OptionsBtn", "SaveBtn", "ExitBtn" }, true); SAVE_INDEX = nil
assert(moved.kids[4].vis == 1 and moved.kids[3].text == "Mods" and text():find("left hidden"), "another action after an update: stays hidden, Mods still there")
out[#out + 1] = "" for i, t in ipairs(out) do out[i] = t:gsub("[^\n]*left hidden[^\n]*", "") end
local problems = text():gsub("mod 'Broken' failed[^\n]*\n", ""); assert(not problems:find("failed"), problems)
print("pause menu checks passed")

-- A window of a mod's own: Menu.page + Menu.open. Shows the given defaults, saves nothing, and is not a tab of the Mods window.
closeWindow()
local M, St, got = require("menu"), require("store"), nil
local pg = M.page("Customize", "About it")
pg:list{ text = "Own list", options = { "a", "b" }, default = 2, onChange = function(i, name) got = i .. name end }
for _, tb in ipairs(M.tabs) do assert(tb ~= pg, "a page must not become a tab") end
local keysBefore = 0 for _ in pairs(St.values) do keysBefore = keysBefore + 1 end
assert(quiet(M.open, "POSTER", { pg }) == true and M.isOpen(), "the window must open")
local own = find("Own list") assert(own.i == 1, "must show its default") own.i = 0 tick() assert(got == "1a", tostring(got))
local keysAfter = 0 for _ in pairs(St.values) do keysAfter = keysAfter + 1 end assert(keysBefore == keysAfter, "must not be saved")
assert(not M.isOpen() or quiet(M.open, "POSTER", { pg }) == nil, "one window at a time")
closeWindow() assert(not M.isOpen())
print("own window checks passed")
os.remove(SETTINGS)
