-- Example mod: one tab with one of each control. Copy this folder to start your own mod.
return function(Menu)
    local tab = Menu.tab("Example")
    tab:toggle{ id = "toggle", text = "Test toggle", default = true,
        desc = "A yes/no setting. This one does nothing.",
        onChange = function(v) Menu.log("toggle -> %s", tostring(v)) end }
    tab:slider{ id = "slider", text = "Test slider", min = 0, max = 100, step = 5, default = 50,
        desc = "A number between two limits, in steps of 5.",
        onChange = function(v) Menu.log("slider -> %s", tostring(v)) end }
    tab:list{ id = "list", text = "Test list", options = { "Low", "Medium", "High" }, default = 2,
        desc = "One choice out of several.",
        onChange = function(i, text) Menu.log("list -> %d (%s)", i, tostring(text)) end }
    local clicks = 0
    tab:button{ text = "Test button", desc = "Runs something once per click. This one counts.",
        onClick = function(row)
            clicks = clicks + 1
            row:setText("Clicked " .. clicks .. "x")
            Menu.log("button clicked %d time(s)", clicks)
        end }
end
