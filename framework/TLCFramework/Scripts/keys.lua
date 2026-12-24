-- Finds out which F-keys the game itself uses, from its input mapping assets.
local Keys = {}
local MAPS = {
    "/Game/Game/Input/Actions/IMC_Character_Action_Gamepad",
    "/Game/Game/Input/Actions/IMC_Character_Action_Keyboard",
    "/Game/Game/Input/Cameraman/IMC_Cameraman_Gamepad",
    "/Game/Game/Input/Cameraman/IMC_Cameraman_Keyboard",
    "/Game/Game/Input/Character/IMC_Character_Gamepad",
    "/Game/Game/Input/Character/IMC_Character_Keyboard",
    "/Game/Game/Input/Equipment/IMC_BotController",
    "/Game/Game/Input/Menu/IMC_Menu_Gamepad",
    "/Game/Game/Input/Menu/IMC_Menu_Gamepad_Switch",
    "/Game/Game/Input/Menu/IMC_Menu_Keyboard",
    "/Game/Game/Input/Menu/IMC_Menu_TextEntry",
    "/Game/Game/Input/Spectator/IMC_Spectator_Gamepad",
    "/Game/Game/Input/Spectator/IMC_Spectator_Keyboard",
    "/Game/Game/Input/Vehicle/CameraDrone/IMC_Drone_Gamepad",
    "/Game/Game/Input/Vehicle/CameraDrone/IMC_Drone_Keyboard",
    "/Game/Game/Input/Vehicle/IMC_Crane_Gamepad",
    "/Game/Game/Input/Vehicle/IMC_Crane_Keyboard",
    "/Game/Game/Input/Vehicle/IMC_Forklift_Gamepad",
    "/Game/Game/Input/Vehicle/IMC_Forklift_Keyboard",
    "/Game/Game/Input/Vehicle/IMC_GyroCopter_Gamepad",
    "/Game/Game/Input/Vehicle/IMC_GyroCopter_Keyboard",
    "/Game/Game/Input/Vehicle/IMC_Vehicle_Gamepad",
    "/Game/Game/Input/Vehicle/IMC_Vehicle_Keyboard",
}
-- The text-entry map swallows every key while typing, so it says nothing about real bindings.
local IGNORE = { IMC_Menu_TextEntry = true }

-- Returns { F7 = {"IMC_Character_Keyboard"}, ... } and the number of maps read.
function Keys.used()
    local used, read = {}, 0
    for _, pkg in ipairs(MAPS) do
        local name = pkg:match("[^/]+$")
        if not IGNORE[name] then
            local path = pkg .. "." .. name
            local imc = StaticFindObject(path)
            if not (imc and imc:IsValid()) then
                LoadAsset(pkg)
                imc = StaticFindObject(path)
            end
            if imc and imc:IsValid() then
                read = read + 1
                local seen = {}
                for _, get in ipairs({ function() return imc.DefaultKeyMappings.Mappings end, function() return imc.Mappings end }) do
                    pcall(function()
                        get():ForEach(function(_, e)
                            local k = e:get().Key.KeyName:ToString()
                            if k:match("^F%d+$") and not seen[k] then
                                seen[k] = true
                                used[k] = used[k] or {}
                                table.insert(used[k], name)
                            end
                        end)
                    end)
                end
            end
        end
    end
    return used, read, #MAPS
end

return Keys
