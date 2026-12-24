-- Builds the settings window out of the game's own dialog and setting-row widgets.
local Config = require("config")
local Store  = require("store")
local Keys   = require("keys")
local Window = require("window")

local Menu = { tabs = {}, mods = {} }
local open = nil                     -- { dialog=, pc=, win=, seen=bool, misses=n, hover=row }

local WIDGETS = {
    toggle = "BP_FocusableCheckBox",
    slider = "BP_FocusableSlider",
    list   = "BP_FocusableListBox",
    button = "BP_FocusableButton",
    label  = "BP_FocusableLabel",
}

local function log(fmt, ...) print("[TLCFramework] " .. fmt:format(...) .. "\n") end
Menu.log = log

local function valid(o) return o ~= nil and o.IsValid ~= nil and o:IsValid() end

-- Run a step that may fail if a game update renames something; report it instead of dying silently.
local function try(what, fn, ...)
    local ok, res = pcall(fn, ...)
    if not ok then log("%s failed: %s", what, tostring(res)) return nil end
    return res
end

local function widgetClass(name)
    local pkg = "/Game/UI/Focusable/" .. name
    local path = pkg .. "." .. name .. "_C"
    local cls = StaticFindObject(path)
    if not valid(cls) then
        LoadAsset(pkg)
        cls = StaticFindObject(path)
    end
    if not valid(cls) then error("widget class not found: " .. path) end
    return cls
end

-- Public API ---------------------------------------------------------------
-- local tab = Menu.tab("My mod", "Optional text for the right-hand panel")
-- tab:toggle{ id=, text=, desc=, default=, onChange=function(v) end }
-- tab:slider{ id=, text=, desc=, min=, max=, step=, default=, onChange= }
-- tab:list  { id=, text=, desc=, options={...}, default=1, onChange=function(index, text) end }
-- tab:button{ text=, desc=, critical=true|nil, onClick=function(row) end }
-- tab:label { text= }
-- picture= (any row) the full path of a png or jpg shown below the description, or a function returning one.
-- desc may be a string or a function returning one. Asking for an existing title returns that tab.
-- tab.opacity = 0.6 (or a function returning one) makes the whole window that see-through while this tab is shown, to watch the game behind it;
-- the game's pause menu and any background blur are hidden meanwhile, and come back when another tab is shown or the window closes.
local function newTab(title, desc)
    local t = { title = title, desc = desc, items = {} }
    for kind in pairs(WIDGETS) do
        t[kind] = function(self, item)
            item.kind = kind
            if item.id then item.key = title .. "." .. item.id end
            self.items[#self.items + 1] = item
            return item
        end
    end
    return t
end
function Menu.tab(title, desc)
    for _, t in ipairs(Menu.tabs) do if t.title == title then return t end end
    local t = newTab(title, desc)
    Menu.tabs[#Menu.tabs + 1] = t
    return t
end
-- A page that is not in the Mods window: show it in a window of its own with Menu.open("TITLE", { page }). Rows without an id show their
-- default, so set item.default (and item.options, item.text) before opening to show the values of whatever the window is about.
Menu.page = newTab

function Menu.value(item) return Store.get(item.key or "", item.default) end

-- Row creation -------------------------------------------------------------
local function createRow(pc, item)
    local lib = StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary")
    local w = lib:Create(pc, widgetClass(WIDGETS[item.kind]), pc)
    if not valid(w) then error("could not create " .. WIDGETS[item.kind]) end
    w:SetText(FText(item.text), 0)
    -- Layout switches are read when the row is constructed, so set them before it joins the window.
    try("row style", function()
        -- Same values as the rows on the game's Options > Graphics page.
        w.bOverrideRootSize = true
        w.MinDesiredHeight = Config.RowHeight
        if item.kind == "button" then
            w.bShowBackground = not item.critical -- the window puts a red one behind it
        elseif item.kind ~= "label" then
            w.bOverrideValueSizeRule, w.bOverrideValueSizeRuleFill = true, true -- control takes half the row
        end
    end)
    return w
end

-- Values are applied after the row is in the window, once its inner widgets exist.
local function applyValue(row)
    local w, item = row.widget, row.item
    local v = Menu.value(item)
    if item.kind == "toggle" then
        w:SetIsChecked(v and true or false, false)
    elseif item.kind == "slider" then
        w:SetStepValue(item.step or 1)
        w:SetValueAndMinMax(v or item.min, item.min, item.max)
    elseif item.kind == "list" then
        w:ClearOptionsK2()
        for i, text in ipairs(item.options) do w:AddOptionK2(FText(text), i) end
        w:SetSelectedIndexK2((v or 1) - 1)
    end
    row.last = row.read and row.read()
end

local function makeRow(pc, item)
    local w = createRow(pc, item)
    local row = { widget = w, item = item, name = w:GetFullName() }
    if item.kind == "toggle" then row.read = function() return w:IsChecked() end
    elseif item.kind == "slider" then
        -- The game applies the step to keyboard/gamepad input only, so snap mouse drags here.
        row.read = function()
            local raw, step = w:GetValue(), item.step or 1
            local v = item.min + math.floor((raw - item.min) / step + 0.5) * step
            v = math.max(item.min, math.min(item.max, v))
            if math.abs(v - raw) > 1e-4 and not w:IsDragging() then w:SetValue(v, false) end
            return v
        end
    elseif item.kind == "list" then row.read = function() return w:GetSelectedIndex() + 1 end end
    function row:setText(text)
        item.text = text -- keep it when the menu is reopened
        if valid(w) then w:SetText(FText(text), 0) end
    end
    return row
end

-- Window -------------------------------------------------------------------
local function playerController()
    for _, pc in ipairs(FindAllOf("PlayerController") or {}) do
        if valid(pc) and valid(pc.Player) then return pc end
    end
end

local function hasDialog(pc)
    local ok, r = pcall(function() return pc:HasActiveDialog() end)
    if ok then return r end
    return nil -- main-menu controller does not have this function
end

-- What stands between a see-through window and the game: the pause menu (when the window was opened from it) and blurred backgrounds.
local BEHIND = { "VoyageInGameMenuWidget", "BackgroundBlur" }
local VISIBLE_KINDS = { [0] = true, [3] = true, [4] = true }       -- ESlateVisibility drawn: Visible, HitTestInvisible, SelfHitTestInvisible
local hidden                                                       -- { { path =, vis = } } while hidden
local function hideBehind()
    if hidden then return end
    hidden = {}
    for _, cls in ipairs(BEHIND) do
        for _, w in ipairs(FindAllOf(cls) or {}) do
            if valid(w) then
                local ok, v = pcall(function() return w:GetVisibility() end)
                if ok and VISIBLE_KINDS[v] then
                    hidden[#hidden + 1] = { path = w:GetFullName():gsub("^%S+ ", ""), vis = v }
                    w:SetVisibility(2)                              -- Hidden: not drawn, keeps its place
                end
            end
        end
    end
    log("see-through window: %d of the game's widgets hidden behind it", #hidden)
end
local function showBehind()
    local list = hidden
    hidden = nil
    for _, h in ipairs(list or {}) do
        local w = StaticFindObject(h.path)
        if valid(w) then try("showing " .. h.path, function() w:SetVisibility(h.vis) end) end
    end
end
Menu.showBehind = showBehind

local function describe(row)
    local desc, picture = row.item.desc, row.item.picture
    if type(desc) == "function" then desc = try("description", desc) end
    if type(picture) == "function" then picture = try("picture", picture) end
    open.win.describe(row.item.text, desc, picture)
end

local function poll()
    if not open then return end
    if not valid(open.dialog) then open = nil showBehind() return end
    local active = hasDialog(open.pc)
    if active then open.seen, open.misses = true, 0
    elseif active == false and open.seen then
        open.misses = open.misses + 1
        if open.misses >= 2 then open = nil showBehind() log("menu closed") return end
    end
    open.win.tick()
    local shown = open.tabs[open.win.active]
    local want = shown and shown.opacity
    if type(want) == "function" then want = try("opacity of '" .. shown.title .. "'", want) end
    want = math.max(0.1, math.min(1, tonumber(want) or 1))
    if want ~= open.opacity then
        open.opacity = want
        try("window opacity", function() open.dialog:SetRenderOpacity(want) end)
        if want < 1 then try("hiding what is behind the window", hideBehind) else showBehind() end
    end
    if open.hoverTab ~= open.win.active then open.hover, open.hoverTab = nil, open.win.active end
    for _, row in ipairs(open.win.rows) do
        if open.win.active > 0 and row.tab == open.tabs[open.win.active] and row ~= open.hover
            and valid(row.widget) and row.widget:IsHovered() then
            open.hover = row
            describe(row)
        end
        if row.read and valid(row.widget) then
            local v = row.read()
            if v ~= row.last then
                row.last = v
                if row.item.key then Store.set(row.item.key, v) end
                if row.item.onChange then
                    try("onChange of '" .. row.item.text .. "'", row.item.onChange, v, row.item.options and row.item.options[v])
                end
                if open and row == open.hover and row.item.picture then describe(row) end
            end
        end
    end
end

-- Clicks: every button calls its own SubBtnClicked, which nothing else on these widgets uses.
-- It must not go to the dialog's own handler: that treats any button press as an answer and closes.
local CLICK = "/Script/Voyage.VoyageFocusableButtonWidget:SubBtnClicked"
local windowClicks, otherClicks = {}, {} -- widget full name -> function
local function connect(w, fn, clicks)
    w.OnActivation:Clear()
    w.OnActivation:Add(w, "SubBtnClicked")
    clicks[w:GetFullName()] = fn
end
local function clickable(w)
    return valid(w) and w:IsA(StaticFindObject("/Script/Voyage.VoyageFocusableButtonWidget"))
end
local function onClicked(self)
    local w = self:get()
    if not valid(w) then return end
    local name = w:GetFullName()
    local fn = windowClicks[name] or otherClicks[name]
    if fn then try("button", fn) end
end

local function create(class)
    local pc = playerController()
    return StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary"):Create(pc, class, pc)
end

-- For other windows the framework opens itself (gate.lua). connect replaces what a click does, listen adds to it.
Menu.ui = { try = try, log = log, player = playerController, create = create, class = widgetClass,
    connect = function(w, fn) connect(w, fn, otherClicks) end,
    listen = function(w, fn)
        w.OnActivation:Add(w, "SubBtnClicked")
        otherClicks[w:GetFullName()] = fn
    end }

-- Without arguments the Mods window; with a title and a list of pages, a window of its own. Returns true if it opened.
function Menu.open(title, tabs)
    if type(title) ~= "string" or type(tabs) ~= "table" then title, tabs = "MODS", Menu.tabs end
    local pc = playerController()
    if not pc then log("no player yet") return end
    if open and valid(open.dialog) and hasDialog(pc) ~= false then return end
    if hasDialog(pc) then log("another game dialog is open; close it first") return end

    local gi = FindFirstOf("VoyageGameInstance")
    if not valid(gi) then log("VoyageGameInstance not found") return end
    local dialog = gi:ShowDialogK2(pc, "TLCFramework", FText(title), FText(""))
    if not valid(dialog) then log("the game refused to open a dialog") return end

    windowClicks = {}
    local win = Window.build({
        pc = pc, dialog = dialog, tabs = tabs, try = try, log = log, create = create, class = widgetClass, clickable = clickable,
        makeRow = function(item) return makeRow(pc, item) end,
        connect = function(w, fn) connect(w, fn, windowClicks) end,
    })
    open = { dialog = dialog, pc = pc, win = win, tabs = tabs, seen = false, misses = 0, opacity = 1 }
    for _, row in ipairs(win.rows) do
        try("value of '" .. row.item.text .. "'", applyValue, row)
        if row.item.onClick then
            try("connect '" .. row.item.text .. "'", connect, row.widget, function() row.item.onClick(row) end, windowClicks)
        end
    end
    win.select(1)
    try("focus refresh", function() dialog:InvalidateFocus() end)
    log("%s opened with %d tabs, %d rows", tabs == Menu.tabs and "menu" or "window " .. title, #tabs, #win.rows)
    if Config.Inspect then
        ExecuteInGameThreadWithDelay(500, function() -- after the first layout pass, so sizes are real
            if valid(dialog) then try("inspect", require("inspect").write, dialog, win.rows, Menu.keyReport or "") end
        end)
    end
    return true
end
function Menu.isOpen() return open ~= nil end

-- Closes the window the way a player would, so the game restores input and cursor itself.
function Menu.close()
    local o = open
    open = nil
    showBehind()
    if o and valid(o.dialog) then
        try("close", function() o.dialog.NavigationContainerRootPanel:GetChildAt(0):Click() end)
    end
end

-- Restarts the framework and every mod, then opens the menu again.
function Menu.reload()
    log("reloading mods")
    ExecuteInGameThreadAfterFrames(1, function() -- let the click that got us here finish first
        Menu.close()
        ExecuteInGameThreadWithDelay(500, function()
            Store.set("_reopen", true)
            log("stopped %d loops", require("gamethread").stop())
            RestartCurrentMod()
        end)
    end)
end

function Menu.start()
    if Store.get("_reopen") then -- set by Menu.reload
        Store.set("_reopen", nil)
        ExecuteInGameThreadWithDelay(500, function() try("reopen menu", Menu.open) end)
    end
    try("click hook", RegisterHook, CLICK, onClicked)
    LoopInGameThreadWithDelay(Config.PollMs, function()
        if open then try("poll", poll) end
    end)
    if Config.PauseMenuLabel then
        try("pause menu", require("pausemenu").start, Config.PauseMenuLabel, Menu.open, {
            try = try, log = log, saveLabel = Config.SaveButtonLabel,
            connect = function(w, fn) connect(w, fn, otherClicks) end,
        })
    end
    local auto = Config.MenuKey == "auto"
    local used
    for _, name in ipairs(auto and Config.AutoKeys or { Config.MenuKey }) do
        RegisterKeyBind(Key[name], function()
            ExecuteInGameThread(function()
                if not used then
                    local read, total
                    used, read, total = Keys.used()
                    local free, taken = {}, {}
                    for _, k in ipairs(Config.AutoKeys) do
                        if used[k] then taken[#taken + 1] = k .. " (" .. table.concat(used[k], ", ") .. ")" else free[#free + 1] = k end
                    end
                    Menu.keyReport = ("read %d of %d input maps; free: %s; used by the game: %s"):format(read, total, table.concat(free, " "), table.concat(taken, "; "))
                    log("%s", Menu.keyReport)
                end
                if auto and used[name] then return end
                try("open menu", Menu.open)
            end)
        end)
    end
end

return Menu
