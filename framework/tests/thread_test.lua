-- Checks that nothing reaches the game's thread while the framework loads or restarts. Usage: lua thread_test.lua <path to TLCFramework>
package.path = arg[1] .. "/Scripts/?.lua;" .. package.path
local calls, cancelled, boot, handle, logs = {}, {}, nil, 0, {}
local function stub(name, gives) _G[name] = function(...) calls[#calls + 1] = { name, ... } if gives then handle = handle + 1 return handle end return 7, 8 end end
stub("LoopInGameThreadAfterFrames", true) stub("LoopInGameThreadWithDelay", true) stub("ExecuteInGameThread") stub("ExecuteInGameThreadAfterFrames", true) stub("NotifyOnNewObject")
function RegisterHook(p) if p == "bad" then error("no such function") end calls[#calls + 1] = { "RegisterHook", p } return 7, 8 end
function ExecuteInGameThreadWithDelay(ms, f) if not boot then boot = { ms, f } else calls[#calls + 1] = { "ExecuteInGameThreadWithDelay", ms, f } end handle = handle + 1 return handle end
function CancelDelayedAction(h) cancelled[#cancelled + 1] = h return true end
local function log(f, ...) logs[#logs + 1] = f:format(...) end
local function check(ok, what) if not ok then error("FAILED: " .. what, 2) end print("ok  " .. what) end
local clock = 100 os.clock = function() return clock end
local T = require("gamethread")
T.hold()
local ticks, took = 0, 0
local tick = function(...) ticks = ticks + 1 clock = clock + took return "r", ... end
LoopInGameThreadAfterFrames(1, tick) RegisterHook("bad") RegisterHook("good", tick, nil) NotifyOnNewObject("/Script/X", tick) ExecuteInGameThreadWithDelay(500, tick) LoopInGameThreadWithDelay(100, tick) ExecuteInGameThread(tick)
check(#calls == 0 and not boot, "while loading, nothing is handed to the game")
T.release(log) check(#calls == 0 and boot and boot[1] >= 200, "one delayed call at the end")
boot[2]()
local order = {} for i, c in ipairs(calls) do order[i] = c[1] end
check(table.concat(order, " ") == "LoopInGameThreadAfterFrames RegisterHook NotifyOnNewObject ExecuteInGameThreadWithDelay LoopInGameThreadWithDelay ExecuteInGameThread LoopInGameThreadAfterFrames", "then everything, in order, and one failure does not stop the rest")
check(calls[1][2] == 1 and select("#", calls[1][3](1, nil)) == 3 and ticks == 1 and calls[4][2] == 500, "with the same arguments") check(logs[1]:find("no such function"), "the failure is logged")
local a, b = RegisterHook("later") check(a == 7 and b == 8 and calls[#calls][2] == "later", "afterwards the functions work directly")
local late = LoopInGameThreadAfterFrames(1, tick)
-- the stutter recorder: the last loop started above is its own
local watch = calls[7][3] clock = 110 watch() local said = #logs
for _ = 1, 30 do clock = clock + .05 watch() end check(#logs == said, "a normal frame is not reported")
took = .15 calls[1][3]() clock = clock + .2 watch() check(logs[#logs]:find("a frame took 350 ms, 150 ms of it in mods (thread_test 150)", 1, true), "a stutter is, with our part in it: " .. logs[#logs])
took = 0 local ok, e = pcall(function() calls[#calls + 1] = 0 ExecuteInGameThread(function() error("inner") end) return calls[#calls][2]() end) check(not ok and tostring(e):find("inner"), "errors still come through")
clock = 400 watch() watch() check(logs[#logs]:find("mods took per frame", 1, true), "and the averages once")
check(T.stop() == 4 and #cancelled == 4 and cancelled[4] == late, "a restart cancels every loop, also ones started later")
T.hold() LoopInGameThreadWithDelay(1, tick) local n = #calls boot = nil T.release(log) check(#calls == n, "holding again works") boot[2]() check(#calls == n + 2, "and wraps only once")
-- main.lua must end with the release
local f = assert(io.open(arg[1] .. "/Scripts/main.lua")) local text = f:read("a") f:close()
check(text:match("^local Thread = require%(\"gamethread\"%)%s+Thread%.hold%(%)") and text:match("Thread%.release%(Menu%.log%)[^\n]*%s*$"), "main.lua holds first and releases last")
print("all passed")
