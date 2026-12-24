-- Player Model: another character in the player's place. Models are made with tools/playermodel; the guide is framework/PLAYERMODELS.md.
--
-- The player's body is one skeletal mesh (pawn.Mesh, tagged "Body"). A player model is another mesh for that same component, on the game's own
-- skeleton with every bone in the same place in the list, so the running animations, attached tools, clothes that follow the body, sockets and
-- collision shapes all go on working. SetSkeletalMeshAsset keeps the running animation when the skeleton is the same (SkeletalMeshComponent.cpp,
-- InitAnim), and throws it away when it is not: so a mesh on another skeleton is refused here.
-- Its first eight material slots are the game's, by name and number, so paints and other mods find what they look for.
-- The save knows nothing of it: the choice is in settings.lua, shared by all saves, and made again whenever a player appears.
return function(Menu, dir)
    local Store, Game = require("store"), Menu.game
    local valid, is, path = Game.valid, Game.is, Game.path
    local DEFAULT = "/Game/Characters/Mechanical_Light_01_A/SKM_PlayerCharacter"
    local SKELETON = "/Game/Characters/Mannequins/Meshes/SK_Mannequin.SK_Mannequin"
    local KEY = "PlayerModels.chosen"
    local log = function(fmt, ...) Menu.log("playermodel: " .. fmt, ...) end
    local function full(p) p = p:match("^[^%.]+") return p .. "." .. p:match("([^/]+)$") end

    -- The models ------------------------------------------------------------------------------------------------------------
    local models, byMesh = {}, {}
    local problem = {}                                           -- id -> why it could not be put on; it is then left alone until chosen again
    local rebuild
    local function add(m, folder)
        if type(m) ~= "table" then error("a player model is a table", 0) end
        for _, k in ipairs({ "id", "name", "mesh" }) do if type(m[k]) ~= "string" or m[k] == "" then error("a player model needs a text called " .. k, 0) end end
        if not m.mesh:match("^/Game/.+/[^/]+$") then error(m.id .. ": mesh must look like /Game/TLC/PlayerModels/Name/SK_Name", 0) end
        for _, x in ipairs(models) do if x.id == m.id then error("there are two player models with the id " .. m.id, 0) end end
        if m.picture and folder then m.picture = folder .. m.picture end
        models[#models + 1] = m
        byMesh[full(m.mesh)] = m
        if rebuild then rebuild() end
    end
    local function chosen()
        local id = Store.get(KEY, "")
        for i, m in ipairs(models) do if m.id == id then return m, i end end
    end
    local function files()
        local names = {}
        pcall(function()
            local d = IterateGameDirectories()
            for _, k in ipairs({ "Game", "Binaries", "Win64", "ue4ss", "Mods", "TLCFramework", "mods", "PlayerModels", "models" }) do d = d[k] end
            for _, f in pairs(d.__files) do if f.__name:match("%.lua$") then names[#names + 1] = f.__name end end
        end)
        table.sort(names)
        for _, n in ipairs(names) do
            local ok, err = pcall(function() add(assert(loadfile(dir .. "models/" .. n))(), dir .. "models/") end)
            if not ok then log("%s left out: %s", n, tostring(err)) end
        end
    end

    -- Putting on ------------------------------------------------------------------------------------------------------------
    local function wear(body, m)                                 -- m: a model, or nil for the game's own
        local mesh = Menu.items.load(m and m.mesh or DEFAULT)
        if not mesh then return "The model is not loaded. If it was installed or updated while the game was running, restart the game: models are only read while it starts." end
        if not is(mesh, "SkeletalMesh") then return "This is not a model with bones." end
        local skeleton = mesh.Skeleton
        if not valid(skeleton) or path(skeleton) ~= SKELETON then return "This model is not on the game's skeleton, so it cannot move. Build it with tools/playermodel." end
        local before = body:GetNumBones()
        body:SetSkeletalMeshAsset(mesh)                          -- USkeletalMeshComponent::SetSkeletalMeshAsset(USkeletalMesh)
        if path(body:GetSkeletalMeshAsset()) ~= path(mesh) then return "The game did not take the model." end
        log("%s put on: %d bones (%d before), view socket %s", m and m.id or "the game's own model", body:GetNumBones(), before, tostring(body:DoesSocketExist(FName("headSocket"))))
        local ok, pp = pcall(function() return body:GetPostProcessInstance() end)       -- the jiggle blueprint, for models built with "jiggle"
        if ok and valid(pp) then log("%s: post-process blueprint running (jiggle): %s", m and m.id or "the game's own model", pp:GetClass():GetFName():ToString()) end
    end
    local function dress()
        local pawn = Game.character()
        local body = pawn and pawn.Mesh
        if not is(body, "SkeletalMeshComponent") then return end
        local now = body:GetSkeletalMeshAsset()
        if not valid(now) then return end
        local at, m = path(now), chosen()
        if at == full(m and m.mesh or DEFAULT) then return end
        -- only the game's own model and ours are replaced: something else was put there by another mod, or by the game
        if at ~= full(DEFAULT) and not byMesh[at] and not at:find("/Game/TLC/PlayerModels/", 1, true) then return end
        local id = m and m.id or ""
        if problem[id] then return end
        local why = "It failed; see UE4SS.log."                  -- stays if the next line raises an error, so nothing is tried every second
        problem[id] = why
        local ok, err = pcall(function() why = wear(body, m) end)
        if not ok then log("%s failed: %s", id, tostring(err)) return end
        problem[id] = why
        if why then log("%s not put on: %s", id, why) end
    end
    local function now() ExecuteInGameThreadAfterFrames(1, dress) end

    -- The panel -------------------------------------------------------------------------------------------------------------
    local tab = Menu.tab("Player Model", "Be somebody else. The animations, tools, holsters and the view stay the game's.\n\nUse \"Look at yourself\" to see it.")
    function rebuild()
        for i = #tab.items, 1, -1 do tab.items[i] = nil end
        tab:button{ text = "Look at yourself", desc = "Closes the menu and shows you from the front, with a camera that follows you. Click it again to look through your own eyes.",
            onClick = function() Menu.lookAtYourself{ distance = 260, aim = 0, rise = 20 } end }
        local options = { "Caretaker (the game's own)" }
        for _, m in ipairs(models) do options[#options + 1] = m.name end
        local _, at = chosen()
        local row
        row = tab:list{ text = "Model", options = options, default = (at or 0) + 1,
            desc = function()
                local m = chosen()
                local said = m and (m.name .. (m.author and m.author ~= "" and " by " .. m.author or "") .. "\n\n" .. (m.text or "")) or "The way the game made you."
                if problem[m and m.id or ""] then said = said .. "\n\n" .. problem[m and m.id or ""] end
                if #models == 0 then said = said .. "\n\nNo player models are installed yet. framework/PLAYERMODELS.md explains how to make one." end
                return said
            end,
            picture = function() local m = chosen() return m and m.picture end }
        row.onChange = function(i)
            local m = models[i - 1]
            row.default = i
            problem[m and m.id or ""] = nil
            Store.set(KEY, m and m.id or "")
            now()
        end
    end
    Menu.playerModels = { add = add, current = chosen }          -- for other mods: Menu.playerModels.add{ id =, name =, mesh =, author =, text =, picture = full path }
    files()
    rebuild()
    log("%d player model(s)", #models)
    LoopInGameThreadWithDelay(1000, dress)
end
