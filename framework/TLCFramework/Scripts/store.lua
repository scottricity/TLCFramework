-- Saves simple values (bool/number/string) to Mods/TLCFramework/settings.lua
local Store = { values = {} }
local path = (debug.getinfo(1, "S").source:sub(2):match("^(.*[/\\])") or "") .. "../settings.lua"

function Store.load()
    local f = loadfile(path, "t", {})
    if not f then return end
    local ok, t = pcall(f)
    if ok and type(t) == "table" then Store.values = t end
end

function Store.save()
    local keys = {}
    for k in pairs(Store.values) do keys[#keys + 1] = k end
    table.sort(keys)
    local f, err = io.open(path, "w")
    if not f then print("[TLCFramework] could not save settings: " .. tostring(err) .. "\n") return end
    f:write("return {\n")
    for _, k in ipairs(keys) do
        local v = Store.values[k]
        f:write(("  [%q] = %s,\n"):format(k, type(v) == "string" and ("%q"):format(v) or tostring(v)))
    end
    f:write("}\n")
    f:close()
end

function Store.get(key, default)
    local v = Store.values[key]
    if v == nil then return default end
    return v
end

function Store.set(key, value)
    Store.values[key] = value
    Store.save()
end

return Store
