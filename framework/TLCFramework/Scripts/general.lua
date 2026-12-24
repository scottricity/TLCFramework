-- The framework's own tab. It always comes first.
return function(Menu)
    local tab = Menu.tab("General")
    tab:button{ text = "Reload Mods", critical = true, onClick = Menu.reload,
        desc = function()
            local ok, bad, held = {}, {}, {}
            for _, m in ipairs(Menu.mods) do
                if m.held then held[#held + 1] = m.name elseif m.error then bad[#bad + 1] = m.name .. ": " .. m.error else ok[#ok + 1] = m.name end
            end
            local t = "Restarts every mod in the mods folder and picks up changed files. The menu closes for a moment and opens again."
                .. "\n\nLoaded: " .. (#ok > 0 and table.concat(ok, ", ") or "none")
            if #held > 0 then t = t .. "\n\nOff until you confirm you are 18 or older: " .. table.concat(held, ", ") end
            if #Menu.items.problems > 0 then t = t .. "\n\nThe game does not know these items yet, so saves forget them: " .. table.concat(Menu.items.problems, ", ") .. ". Close the game and run sync-items.ps1." end
            if #bad > 0 then t = t .. "\n\nFailed to load:\n" .. table.concat(bad, "\n") end
            return t
        end }
    tab:button{ text = "Check the game API", onClick = function(row) row:setText("Check the game API: " .. (Menu.api.check():match("^(.-%. .-)%.") or "done")) end,
        desc = function()
            return "For mod makers. Asks the game every question the framework's API can ask (where you are, the weather, your boat, containers in reach ...) and writes the answers to UE4SS.log as lines starting with \"api:\". It changes nothing in the game. Load a save first."
                .. (Menu.api.last and "\n\nLast time: " .. Menu.api.last or "")
        end }
end
