-- Keeps the game's thread out of our scripts while they start and stop.
--
-- UE4SS runs main.lua on its own thread, but per-frame loops, hooks and notifications run on the game's thread, in the same Lua state.
-- A loop that a mod registers while loading used to start at once, next to the mods still being loaded (UE4SS.log of 2026-12-15 21:27:28
-- shows it). Two threads in one Lua state corrupt it, which is the likely cause of the crashes after Reload Mods at 19:57 and 21:41.
-- So: whatever is registered while loading waits in a queue, and one delayed call hands it all to the game once main.lua has returned.
-- Mods need not know about this; they call the usual UE4SS functions. RegisterKeyBind is left alone: UE4SS reads its keys on its own thread.
local Thread = {}
local SETTLE = 300 -- ms between the end of main.lua and the first call on the game's thread
local LOOPS = { LoopInGameThreadAfterFrames = true, LoopInGameThreadWithDelay = true }
local NAMES = { "LoopInGameThreadAfterFrames", "LoopInGameThreadWithDelay", "ExecuteInGameThread", "ExecuteInGameThreadAfterFrames",
    "ExecuteInGameThreadWithDelay", "NotifyOnNewObject", "RegisterHook" }
local real, queue, loops = {}, nil, {}
local run

-- Stutter recorder: every function handed to the game is timed under the name of its mod (or framework file). When a frame takes longer
-- than HITCH, UE4SS.log says how much of it was ours and whose, so a stutter can be blamed on the right thing. os.clock counts whole ms.
local HITCH, MOST, SUMMARY = 100, 60, 120 -- ms; lines per start; seconds until one line with the averages
local spent, total, worst = {}, {}, {}    -- name -> ms since the last frame / since the start / longest single call
local depth = 0
local function owner(fn)
    local src = debug.getinfo(fn, "S").source
    return src:match("mods[/\\]([^/\\]+)[/\\]") or src:match("([^/\\]+)%.lua$") or "?"
end
local function timed(fn)
    local who = owner(fn)
    return function(...)
        local t = os.clock()
        depth = depth + 1
        local r = table.pack(pcall(fn, ...))
        depth = depth - 1
        if depth == 0 then -- a call made from within another one is already counted
            local ms = (os.clock() - t) * 1000
            if ms > 0 then spent[who] = (spent[who] or 0) + ms worst[who] = math.max(worst[who] or 0, ms) end
        end
        if not r[1] then error(r[2], 0) end
        return table.unpack(r, 2, r.n)
    end
end
local function listed(t, form)
    local names = {}
    for k in pairs(t) do names[#names + 1] = k end
    table.sort(names, function(a, b) return t[a] > t[b] end)
    for i, k in ipairs(names) do names[i] = form(k, t[k]) end
    return #names > 0 and table.concat(names, ", ") or "nothing"
end
local function watch(log)
    if not real.LoopInGameThreadAfterFrames then return end
    local last, start, frames, lines, quiet = os.clock(), os.clock(), 0, 0, 0
    run("LoopInGameThreadAfterFrames", 1, function()
        local now = os.clock()
        local ms, ours = (now - last) * 1000, 0
        last, frames = now, frames + 1
        for k, v in pairs(spent) do ours = ours + v total[k] = (total[k] or 0) + v end
        if ms >= HITCH and now - start > 5 and now >= quiet and lines < MOST then
            lines, quiet = lines + 1, now + 1
            log("stutter: a frame took %.0f ms, %.0f ms of it in mods (%s)", ms, ours, listed(spent, function(k, v) return ("%s %.0f"):format(k, v) end))
        end
        spent = {}
        if SUMMARY and now - start >= SUMMARY then
            log("mods took per frame, over %d frames: %s", frames, listed(total, function(k, v) return ("%s %.2f ms (longest call %.0f)"):format(k, v / frames, worst[k] or 0) end))
            SUMMARY = nil
        end
    end)
end

function run(name, ...)
    local args = table.pack(...)
    for i = 1, args.n do if type(args[i]) == "function" then args[i] = timed(args[i]) end end
    local a, b = real[name](table.unpack(args, 1, args.n))
    if LOOPS[name] and type(a) == "number" then loops[#loops + 1] = a end
    return a, b
end

-- First thing in main.lua, before any mod is loaded.
function Thread.hold()
    queue = {}
    for _, name in ipairs(NAMES) do
        if not real[name] and _G[name] then
            real[name] = _G[name]
            _G[name] = function(...)
                if not queue then return run(name, ...) end
                queue[#queue + 1] = { name, table.pack(...) }
            end
        end
    end
end

-- Must be the very last thing main.lua does.
function Thread.release(log)
    real.ExecuteInGameThreadWithDelay(SETTLE, function()
        local list = queue or {}
        queue = nil
        for _, c in ipairs(list) do
            local ok, err = pcall(run, c[1], table.unpack(c[2], 1, c[2].n))
            if not ok then log("%s failed: %s", c[1], tostring(err)) end
        end
        watch(log)
        log("started, %d calls handed to the game", #list)
    end)
end

-- Before a restart: stops every loop, so the game's thread is not inside these scripts while UE4SS takes them down.
function Thread.stop()
    for _, handle in ipairs(loops) do if CancelDelayedAction then pcall(CancelDelayedAction, handle) end end
    local n = #loops
    loops = {}
    return n
end

return Thread
