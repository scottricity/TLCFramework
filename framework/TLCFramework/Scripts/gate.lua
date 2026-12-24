-- One-time 18+ question in the main menu. A mod folder with an adults_only.txt in it is not run at all until the
-- player has answered Yes. Only our own Yes button counts as a yes: No, Escape or any other way of closing the
-- window leaves those mods off. The answer is kept in settings.lua under "_adult" ("yes" or "no").
local Store = require("store")
local Gate = { waiting = {}, loaded = 0 } -- waiting: names of the mods being held back

local MARKER, KEY = "adults_only.txt", "_adult"
local VISIBLE, COLLAPSED = 0, 1 -- ESlateVisibility
local FILL = 0
local HEIGHT = 48
local SETTLE = 3 -- checks in a row (0.5 s each) that the main menu must be up before asking

local function valid(o) return o ~= nil and o.IsValid ~= nil and o:IsValid() end

function Gate.isAdult(dir)
    local f = io.open(dir .. MARKER, "r")
    if f then f:close() end
    return f ~= nil
end

function Gate.allowed() return Store.get(KEY) == "yes" end

-- ui: try, log, player(), create(class), class(name), connect(widget, fn), listen(widget, fn)
-- release(): loads the mods that were held back. reload(): restarts every mod.
function Gate.start(ui, release, reload)
    local try, log = ui.try, ui.log
    local current -- the question on screen: { dialog=, answered= }

    local function answer(q, yes)
        if q.answered then return end
        q.answered = true
        Store.set(KEY, yes and "yes" or "no")
        log("18+ question answered: %s", yes and "yes" or "no")
        if not yes then
            -- A running mod cannot be unloaded on its own, so start over without it.
            if Gate.loaded > 0 then reload() end
            return
        end
        ExecuteInGameThreadAfterFrames(1, function() -- let the game finish with the click first
            try("close 18+ question", function()
                if valid(q.dialog) then q.dialog.NavigationContainerRootPanel:GetChildAt(0):Click() end
            end)
            release()
        end)
    end

    local function build()
        local pc, gi = ui.player(), FindFirstOf("VoyageGameInstance")
        if not (pc and valid(gi)) then error("the game is not ready", 0) end
        local names = {}
        for _, n in ipairs(Gate.waiting) do names[#names + 1] = n end
        local dialog = gi:ShowDialogK2(pc, "TLCFramework18", FText("ADULTS ONLY"), FText(
            "One or more of your mods contain adult content."
            .. (#names > 0 and ("\n\n" .. table.concat(names, ", ")) or "")
            .. "\n\nAre you 18 or older? If not, these mods stay off and the rest of the game works as usual."))
        if not valid(dialog) then error("the game refused to open a dialog", 0) end
        local q = { dialog = dialog }
        current = q

        -- The dialog's own button becomes No. It keeps the game's own click, which closes the window.
        local no = dialog.NavigationContainerRootPanel:GetChildAt(0)
        no:SetText(FText("No"), 0)
        ui.listen(no, function() answer(q, false) end)

        local yes = ui.create(ui.class("BP_FocusableButton"))
        if not valid(yes) then error("could not create the Yes button", 0) end
        yes.bOverrideRootSize, yes.MinDesiredHeight = true, HEIGHT
        yes:SetText(FText("Yes, I am 18 or older"), 0)
        local list = StaticConstructObject(StaticFindObject("/Script/Voyage.VoyageFocusableVerticalBox"), dialog.WidgetTree)
        list.SlotHorizontalAlignment = FILL
        list:AddChildToVerticalBox(yes):SetHorizontalAlignment(FILL)
        local host = dialog.CustomOverlay
        for i = 0, host:GetChildrenCount() - 1 do host:GetChildAt(i):SetVisibility(COLLAPSED) end
        local slot = host:AddChild(list)
        if valid(slot) then slot:SetHorizontalAlignment(FILL) end
        host:SetVisibility(VISIBLE)
        ui.connect(yes, function() answer(q, true) end)
        try("focus refresh", function() dialog:InvalidateFocus() end)
        log("18+ question shown for: %s", #names > 0 and table.concat(names, ", ") or "mods already running")
        return true
    end

    function Gate.ask()
        if current and not current.answered and valid(current.dialog) and current.dialog:IsVisible() then return true end
        return try("18+ question", build) or false
    end

    local function inMainMenu()
        local pc = ui.player()
        if not pc or not pc:IsA(StaticFindObject("/Script/Voyage.VoyagePlayerControllerMenu")) then return false end
        for _, w in ipairs(FindAllOf("VoyageMainMenuWidget") or {}) do
            if valid(w) and w:IsVisible() then return true end
        end
        return false
    end

    if #Gate.waiting == 0 or Store.get(KEY) ~= nil then return end
    local seen, done = 0, false
    LoopInGameThreadWithDelay(500, function()
        if done then return end
        if Store.get(KEY) ~= nil then done = true return end -- answered from the Mods window meanwhile
        seen = try("main menu check", inMainMenu) and seen + 1 or 0
        if seen >= SETTLE then
            done = true -- once per start, whether or not it gets an answer
            Gate.ask()
        end
    end)
end

return Gate
