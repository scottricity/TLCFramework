-- Loads every mods/<Name>/mod.lua. Each file returns function(Menu, dir).
-- Folders with an adults_only.txt wait for the 18+ question, see gate.lua.
local Gate = require("gate")
local Items = require("items")
local Loader = {}
local root = (debug.getinfo(1, "S").source:sub(2):match("^(.*[/\\])") or "") .. "../mods/"

local function folders()
    local d = IterateGameDirectories()
    for _, k in ipairs({ "Game", "Binaries", "Win64", "ue4ss", "Mods", "TLCFramework", "mods" }) do
        d = d and d[k]
    end
    local names = {}
    for name in pairs(d or {}) do
        if type(name) == "string" and not name:match("^__") then names[#names + 1] = name end
    end
    table.sort(names, function(a, b) return a:lower() < b:lower() end)
    return names, d ~= nil
end

local function load(Menu, entry)
    local name, dir = entry.name, root .. entry.name .. "/"
    local good, err = pcall(function()
        local chunk, problem = loadfile(dir .. "mod.lua")
        if not chunk then error(problem, 0) end
        local init = chunk()
        if type(init) ~= "function" then error("mod.lua must return a function", 0) end
        Items.declare(name, dir)
        init(Menu, dir)
    end)
    if not good then entry.error = tostring(err) end
    if entry.adult then Gate.loaded = Gate.loaded + 1 end
    Menu.log("mod '%s' %s", name, good and "loaded" or ("failed to load: " .. entry.error))
end

function Loader.run(Menu)
    local ok, names, found = pcall(folders)
    if not ok or not found then Menu.log("mods folder not readable: %s", tostring(names)) return end
    for _, name in ipairs(names) do
        local entry = { name = name, adult = Gate.isAdult(root .. name .. "/") }
        Menu.mods[#Menu.mods + 1] = entry
        if entry.adult and not Gate.allowed() then
            entry.held = true
            Gate.waiting[#Gate.waiting + 1] = name
            Menu.log("mod '%s' is 18+ and waits for the player's answer", name)
        else
            load(Menu, entry)
        end
    end
end

-- Asks the 18+ question if it is still open, and adds a button to answer it again. Only when there are 18+ mods.
function Loader.startGate(Menu)
    local any = false
    for _, entry in ipairs(Menu.mods) do any = any or entry.adult end
    if not any then return end
    Gate.start(Menu.ui, function()
        for _, entry in ipairs(Menu.mods) do
            if entry.held then entry.held = nil load(Menu, entry) end
        end
        Gate.waiting = {}
    end, Menu.reload)
    Menu.tab("General"):button{ text = "18+ Mods", onClick = function()
            ExecuteInGameThreadAfterFrames(1, function()
                Menu.close()
                ExecuteInGameThreadWithDelay(500, Gate.ask)
            end)
        end,
        desc = function()
            return "Mods with adult content are " .. (Gate.allowed() and "on" or "off") .. ". Click to answer the age question again."
        end }
end

return Loader
