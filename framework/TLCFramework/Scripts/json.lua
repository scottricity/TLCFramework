-- Reads JSON. json(text) -> value, or nil and what is wrong. null becomes nil.
local esc = { b = "\b", f = "\f", n = "\n", r = "\r", t = "\t", ['"'] = '"', ["\\"] = "\\", ["/"] = "/" }
return function(s)
    local value
    local function fail(p, what) error(("%s at line %d"):format(what, select(2, s:sub(1, p):gsub("\n", "")) + 1), 0) end
    local function skip(p) return s:find("[^ \t\r\n]", p) or #s + 1 end
    local function str(p)
        local out, q = {}, p + 1
        while true do
            local e = s:find('["\\]', q)
            if not e then fail(p, "text without an end") end
            out[#out + 1] = s:sub(q, e - 1)
            if s:sub(e, e) == '"' then return table.concat(out), e + 1 end
            local c = s:sub(e + 1, e + 1)
            if c == "u" then
                local h = tonumber(s:sub(e + 2, e + 5), 16) or fail(e, "bad \\u")
                out[#out + 1] = utf8.char(h) q = e + 6
            else out[#out + 1] = esc[c] or fail(e, "bad \\ in a text") q = e + 2 end
        end
    end
    function value(p)
        p = skip(p)
        local c = s:sub(p, p)
        if c == '"' then return str(p) end
        if c == "{" or c == "[" then
            local t, close, n = {}, c == "{" and "}" or "]", 0
            p = skip(p + 1)
            if s:sub(p, p) == close then return t, p + 1 end
            while true do
                local k
                if close == "}" then
                    p = skip(p)
                    if s:sub(p, p) ~= '"' then fail(p, "expected a name in quotes") end
                    k, p = str(p) p = skip(p)
                    if s:sub(p, p) ~= ":" then fail(p, "expected :") end
                    p = p + 1
                else n = n + 1 k = n end
                t[k], p = value(p)
                p = skip(p)
                local d = s:sub(p, p)
                if d == close then return t, p + 1 end
                if d ~= "," then fail(p, "expected , or " .. close) end
                p = p + 1
            end
        end
        for word, v in pairs({ ["true"] = true, ["false"] = false, null = "null" }) do
            if s:sub(p, p + #word - 1) == word then if v == "null" then v = nil end return v, p + #word end
        end
        local n = s:match("^-?%d+%.?%d*[eE]?[+-]?%d*", p)
        if not n or not tonumber(n) then fail(p, "not a value") end
        return tonumber(n), p + #n
    end
    local ok, v, p = pcall(value, (s:sub(1, 3) == "\239\187\191") and 4 or 1)
    if not ok then return nil, v end
    if skip(p) <= #s then return nil, "something after the end" end
    return v
end
