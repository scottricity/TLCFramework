-- Writes the structure of live game widgets to Mods/TLCFramework/inspect.txt, for matching the game's layout.
local Inspect = {}
local path = (debug.getinfo(1, "S").source:sub(2):match("^(.*[/\\])") or "") .. "../inspect.txt"
local FIELDS = { "bOverrideRootSize", "WidthOverride", "HeightOverride", "MinDesiredWidth", "MinDesiredHeight", "bOverrideHeaderSizeRule",
    "bOverrideHeaderSizeRuleFill", "bOverrideHeaderSize", "HeaderSizeBoxMinWidth", "HeaderSizeBoxHorizontalAlingment", "bOverrideValueSizeRule",
    "bOverrideValueSizeRuleFill", "bOverrideValueSize", "ValueSizeBoxMinWidth", "ValueSizeBoxHorizontalAlingment", "bOverrideAlignment",
    "MainTextHorizontalAlingment", "RootPanelHorizontalAlingment", "bOverrideMainFont", "MainFontOverrideSize" }
local PARTS = { "RootSB", "HeaderSB", "ValueSB", "RootPanel", "HeaderTB", "MainTB", "SubTB", "BackgroundBorder", "ValueTB", "OptionTB" }

local function val(fn) local ok, v = pcall(fn) if not ok or v == nil then return nil end return v end
local function ok(o) return o ~= nil and val(function() return o:IsValid() end) == true end
local function short(o) return o:GetFullName():gsub("^(%S+) .*[%.:]([^%.:]+)$", "%1 %2") end

local function slotText(w)
    local s = val(function() return w.Slot end)
    if not ok(s) then return "" end
    local t = { " slot=" .. (val(function() return s:GetClass():GetFName():ToString() end) or "?") }
    for _, f in ipairs({ "HorizontalAlignment", "VerticalAlignment" }) do
        local v = val(function() return s[f] end); if v ~= nil then t[#t + 1] = f:sub(1, 1) .. "=" .. tostring(v) end
    end
    local p = val(function() local q = s.Padding return ("pad=%g,%g,%g,%g"):format(q.Left, q.Top, q.Right, q.Bottom) end)
    local z = val(function() return ("size=%g/%s"):format(s.Size.Value, tostring(s.Size.SizeRule)) end)
    t[#t + 1] = p; t[#t + 1] = z
    return table.concat(t, " ")
end

local function tree(out, w, depth)
    if not ok(w) or depth > 14 then return end
    local text = val(function() return w:GetText():ToString() end)
    local size = val(function() local d = w:GetDesiredSize() return (" want=%gx%g"):format(d.X, d.Y) end) or ""
    out[#out + 1] = ("%s%s vis=%s%s%s%s"):format(("  "):rep(depth), short(w), tostring(val(function() return w:GetVisibility() end)), size, slotText(w), text and (" %q"):format(text) or "")
    local n = val(function() return w:GetChildrenCount() end)
    if n then for i = 0, n - 1 do tree(out, val(function() return w:GetChildAt(i) end), depth + 1) end
    else local root = val(function() return w.WidgetTree.RootWidget end) if ok(root) then tree(out, root, depth + 1) end end
end

local function rowInfo(out, w)
    out[#out + 1] = "ROW " .. w:GetFullName()
    local p = val(function() return w:GetParent() end)
    out[#out + 1] = "  parent=" .. (ok(p) and short(p) or "none") .. slotText(w)
    local t = {}
    for _, f in ipairs(FIELDS) do local v = val(function() return w[f] end) if v ~= nil then t[#t + 1] = f .. "=" .. tostring(v) end end
    for _, f in ipairs(PARTS) do local v = val(function() return w[f] end) t[#t + 1] = f .. (ok(v) and "=yes" or "=-") end
    out[#out + 1] = "  " .. table.concat(t, " ")
    tree(out, w, 1)
end

function Inspect.write(dialog, rows, header)
    local out, mine = { header }, {}
    out[#out + 1] = "\n### our dialog"; tree(out, dialog, 0)
    out[#out + 1] = "\n### our rows"
    for _, r in ipairs(rows) do if ok(r.widget) then mine[r.widget:GetFullName()] = true rowInfo(out, r.widget) end end
    out[#out + 1] = "\n### the game's own rows"
    for _, cls in ipairs({ "VoyageFocusableCheckBoxWidget", "VoyageFocusableSliderWidget", "VoyageFocusableListBoxWidget" }) do
        local n = 0
        for _, w in ipairs(FindAllOf(cls) or {}) do
            if n < 3 and ok(w) and not mine[w:GetFullName()] then n = n + 1 rowInfo(out, w) end
        end
    end
    local f = io.open(path, "w"); if f then f:write(table.concat(out, "\n")) f:close() end
end

return Inspect
