-- Lays out the tabbed window inside one of the game's dialogs, using the game's own widgets.
local Config = require("config")
local Window = {}

local FILL, LEFT, CENTER = 0, 1, 2            -- EHorizontalAlignment / EVerticalAlignment
local VISIBLE, COLLAPSED, HIDDEN, NO_HIT = 0, 1, 2, 3 -- ESlateVisibility; NO_HIT: drawn, ignores the mouse
local TAB_H, LINE_H, CLOSE_H = 45, 3, 48
local function rgb(r, g, b, a) return { R = r, G = g, B = b, A = a or 1 } end -- linear colour
local COLOR = { accent = rgb(0.87, 0.14, 0.045), text = rgb(1, 1, 1), dim = rgb(0.45, 0.45, 0.45),
    line = rgb(0.12, 0.12, 0.12), panel = rgb(0.003, 0.003, 0.003, 0.9), critical = rgb(0.30, 0.012, 0.008) }
local function slate(c) return { SpecifiedColor = c, ColorUseRule = 0 } end
local function pad(l, t, r, b) return { Left = l, Top = t, Right = r, Bottom = b } end
local function valid(o) return o ~= nil and o.IsValid ~= nil and o:IsValid() end

-- env: pc, dialog, tabs, try, log, create(class), class(name), makeRow(item), connect(widget, fn)
-- Returns { rows=, pages=, select=function(i), describe=function(title, text) }
function Window.build(env)
    local dialog, try = env.dialog, env.try
    local tree = dialog.WidgetTree
    local function new(path) return StaticConstructObject(StaticFindObject(path), tree) end
    local function box(w, h)
        local s = new("/Script/UMG.SizeBox")
        if w then s:SetWidthOverride(w) end
        if h then s:SetHeightOverride(h) end
        return s
    end
    local function solid(color) local b = new("/Script/UMG.Border") b:SetBrushColor(color) return b end
    local function line(color, h) local s = box(nil, h) local b = solid(color) s:AddChild(b) return s, b end
    local function fill(slot, share) slot:SetSize({ Value = share, SizeRule = 1 }) slot:SetHorizontalAlignment(FILL) slot:SetVerticalAlignment(FILL) return slot end
    local function textBlock(font, color)
        local t = new("/Script/UMG.TextBlock")
        try("font", function() t:SetFont(font) end)
        t:SetColorAndOpacity(slate(color))
        t:SetAutoWrapText(true)
        return t
    end

    -- Frame: tab bar on top; rows left and description right below it.
    local root = box(Config.WindowWidth, Config.WindowHeight - CLOSE_H)
    local frame = new("/Script/UMG.VerticalBox") root:AddChild(frame)
    local bar = new("/Script/Voyage.VoyageFocusableWrapBox")
    bar.bExplicitWrapSize, bar.WrapSize = true, Config.WindowWidth
    frame:AddChildToVerticalBox(bar)
    frame:AddChildToVerticalBox((line(COLOR.line, 1)))
    local body = new("/Script/UMG.HorizontalBox")
    fill(frame:AddChildToVerticalBox(body), 1):SetPadding(pad(4, 4, 4, 4))
    local pages = new("/Script/UMG.WidgetSwitcher")
    fill(body:AddChildToHorizontalBox(pages), 0.63)
    local panel = solid(COLOR.panel)
    fill(body:AddChildToHorizontalBox(panel), 0.37):SetPadding(pad(8, 0, 0, 0))
    panel:SetPadding(pad(0, 0, 0, 0))
    local info = new("/Script/UMG.VerticalBox") panel:AddChild(info)
    info:AddChildToVerticalBox((line(COLOR.line, 1)))
    local title = textBlock(dialog.TitleTB.Font, COLOR.accent)
    info:AddChildToVerticalBox(title):SetPadding(pad(8, 8, 8, 2))
    local text -- created once a row exists, to borrow its font

    local win = { rows = {}, active = 0 }
    local tabs = {}

    local function makeTab(i, tab)
        local cell, size = new("/Script/UMG.VerticalBox"), box(nil, TAB_H)
        size:SetMinDesiredWidth(128)
        -- Use whatever tab widget the game's Options window uses.
        local w
        try("tab class", function()
            local t = StaticFindObject("/Game/UI/Game/Options/BP_Options_Dialog.BP_Options_Dialog_C:WidgetTree.RootTabControl")
            if valid(t) and valid(t.TabControlWidgetClass) then w = env.create(t.TabControlWidgetClass) end
        end)
        if not env.clickable(w) then w = env.create(env.class("BP_FocusableTab")) end
        if not env.clickable(w) then w = env.create(env.class("BP_FocusableButton")) end
        -- The game's tab style hides the tab's own text unless it is hovered, so leave that empty
        -- and draw the label on top of the tab.
        w:SetText(FText(""), 0)
        local font = valid(w.MainTB) and w.MainTB.Font or dialog.TitleTB.Font
        local label = textBlock(font, COLOR.dim)
        label:SetAutoWrapText(false)
        label:SetText(FText(tab.title))
        label:SetVisibility(NO_HIT)
        local stack = new("/Script/UMG.Overlay")
        local under, over = stack:AddChildToOverlay(w), stack:AddChildToOverlay(label)
        under:SetHorizontalAlignment(FILL) under:SetVerticalAlignment(FILL)
        over:SetHorizontalAlignment(CENTER) over:SetVerticalAlignment(CENTER) over:SetPadding(pad(16, 0, 16, 0))
        size:AddChild(stack)
        cell:AddChildToVerticalBox(size):SetHorizontalAlignment(FILL)
        local mark, strip = line(COLOR.text, LINE_H)
        cell:AddChildToVerticalBox(mark):SetHorizontalAlignment(FILL)
        bar:AddChildToWrapBox(cell)
        tabs[i] = { widget = w, mark = mark, label = label }
    end

    local function makePage(tab)
        local scroll = new("/Script/UMG.ScrollBox")
        local list = new("/Script/Voyage.VoyageFocusableVerticalBox")
        list.SlotHorizontalAlignment = FILL
        pages:AddChild(scroll)
        scroll:AddChild(list)
        for _, item in ipairs(tab.items) do
            local row = try("row '" .. item.text .. "'", env.makeRow, item)
            if row then
                local child = row.widget
                if item.critical then
                    child = new("/Script/UMG.Overlay")
                    for _, w in ipairs({ solid(COLOR.critical), row.widget }) do
                        local s = child:AddChildToOverlay(w)
                        s:SetHorizontalAlignment(FILL) s:SetVerticalAlignment(FILL)
                    end
                end
                local slot = list:AddChildToVerticalBox(child)
                if valid(slot) then slot:SetHorizontalAlignment(FILL) end
                if not text and valid(row.widget.MainTB) then text = textBlock(row.widget.MainTB.Font, COLOR.text) end
                row.tab = tab
                win.rows[#win.rows + 1] = row
            end
        end
    end

    for i, tab in ipairs(env.tabs) do
        if try("tab '" .. tab.title .. "'", function() makeTab(i, tab) return true end) then
            try("page '" .. tab.title .. "'", makePage, tab)
        end
    end
    text = text or textBlock(dialog.TitleTB.Font, COLOR.text)
    info:AddChildToVerticalBox(text):SetPadding(pad(8, 2, 8, 8))

    -- Put it into the dialog in place of the dialog's own content.
    local host = dialog.CustomOverlay
    for i = 0, host:GetChildrenCount() - 1 do host:GetChildAt(i):SetVisibility(COLLAPSED) end
    for _, part in ipairs({ dialog.TitleOverlay, dialog.BodyOverlay, dialog.FooterOverlay }) do
        if valid(part) then part:SetVisibility(COLLAPSED) end
    end
    local slot = host:AddChild(root)
    if valid(slot) then slot:SetHorizontalAlignment(FILL) end
    host:SetVisibility(VISIBLE)
    try("close button", function() -- bottom left, like the prompts in Options, instead of the full width
        local closeBox = dialog.NavigationContainerRootPanel:GetParent()
        closeBox:SetMinDesiredWidth(200)
        closeBox.Slot:SetHorizontalAlignment(LEFT)
    end)

    -- A picture below the text, for rows that have one: a file on the disk, read once per window.
    local frame_, image, textures = nil, nil, {}
    local function show(file)
        local t = file and textures[file]
        if file and t == nil then
            t = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary"):ImportFileAsTexture2D(env.pc, file)
            if not valid(t) then env.log("picture %s could not be read", file) t = false end
            textures = { [file] = t } -- only the one that is shown: the game may throw the others away
        end
        if not t then if image then frame_:SetVisibility(COLLAPSED) end return end
        if not image then
            local side = math.floor(Config.WindowWidth * 0.37 * 0.8)
            frame_, image = box(side, side), new("/Script/UMG.Image")
            frame_:AddChild(image)
            info:AddChildToVerticalBox(frame_):SetHorizontalAlignment(CENTER)
        end
        image:SetBrushFromTexture(t, false)
        frame_:SetVisibility(NO_HIT)
    end
    function win.describe(heading, body_, picture)
        title:SetText(FText((heading or ""):upper()))
        text:SetText(FText(body_ or ""))
        try("picture", show, picture)
    end

    -- Called regularly while the window is open: active and hovered tabs are white, the others grey.
    function win.tick()
        for k, t in pairs(tabs) do
            local bright = k == win.active or (valid(t.widget) and t.widget:IsHovered())
            if bright ~= t.bright and valid(t.label) then
                t.bright = bright
                t.label:SetColorAndOpacity(slate(bright and COLOR.text or COLOR.dim))
            end
        end
    end

    function win.select(i)
        if not tabs[i] then return end
        win.active = i
        pages:SetActiveWidgetIndex(i - 1)
        for k, t in pairs(tabs) do t.mark:SetVisibility(k == i and VISIBLE or HIDDEN) end
        win.tick()
        win.describe(env.tabs[i].title, env.tabs[i].desc)
    end

    for i, t in pairs(tabs) do env.connect(t.widget, function() win.select(i) end) end
    return win
end

return Window
