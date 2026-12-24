-- Menu.world: weather, time of day, temperature, water and seabed. Reads only; documented in framework/API.md.
-- Places are { x, y, z } in cm; left out, the player's own place is used. Classes read with tools/reflect/sigs.py on 2026-12-18.
local Game = require("game")
local World = {}
local valid, is, try, vec, V = Game.valid, Game.is, Game.try, Game.vec, Game.V

local function here(at)
    if at then return at end
    local p = Game.pawn()
    if p then return vec(p:K2_GetActorLocation()) end
end
-- The game's own numbers, under plain names. FVoyageWorldClimate, FVoyageWorldWind and FVoyageWorldTime, read from the executable.
local function climate(c, w, out)
    out = out or {}
    if c then
        out.temperature, out.coldest, out.warmest = c.Temperature, c.MinTemp, c.MaxTemp
        out.rain, out.thunder, out.clouds, out.fog = c.Precipitation, c.Thunder, c.CloudCoverage, c.FogDensity
    end
    if w then out.windDirection, out.windSpeed = w.Direction, w.SpeedInKm end
    return out
end

-- Weather and time where the game last worked them out (around the player):
-- { temperature, coldest, warmest, rain, thunder, clouds, fog, windDirection, windSpeed, time, sunrise, sunset, dayLength, nightLength, night }.
-- These are the game's own numbers (Temperature, MinTemp, MaxTemp, Precipitation, Thunder, CloudCoverage, FogDensity, Direction, SpeedInKm,
-- TimeOfDay, Sunrise, Sunset, DayDuration, NightDuration); their units were not measured, only windSpeed says km in its name.
-- time, sunrise and sunset share one scale, so night is "before sunrise or after sunset" whatever that scale is.
function World.now()
    local s = Game.one("VoyageWeatherSubsystem")
    if not s then return nil end
    return try("reading the weather", function()
        local state = s.CurrentWorldState                                              -- FVoyageWorldState: Time, Climate, Wind
        local out = climate(state.Climate, state.Wind)
        local t = state.Time
        out.time, out.sunrise, out.sunset, out.dayLength, out.nightLength = t.TimeOfDay, t.Sunrise, t.Sunset, t.DayDuration, t.NightDuration
        out.night = t.TimeOfDay < t.Sunrise or t.TimeOfDay > t.Sunset
        return out
    end)
end
-- The weather at a place: the same names as World.now, without the time.
function World.weather(at)
    local s = Game.one("VoyageWeatherSubsystem")
    at = here(at)
    if not s or not at then return nil end
    return try("reading the weather at a place", function()
        local c, w = {}, {}
        if not s:GetWeather(V(at), c, w, {}) then return nil end                       -- (Vector, out Climate, out Wind, out Array WaveProps)
        return climate(c, w)
    end)
end
-- The wind at a place as a velocity { x, y, z } (the game's GetWind).
function World.wind(at)
    local s = Game.one("VoyageWeatherSubsystem")
    at = here(at)
    if not s or not at then return nil end
    return try("reading the wind", function()
        local v = {}
        if s:GetWind(V(at), v) and v.X then return vec(v) end                          -- (Vector, out Vector OutVelocity)
    end)
end
-- The game's sun direction: { x, y, z }.
function World.sun()
    local s = Game.one("VoyageWeatherSubsystem")
    if s then return try("reading the sun", function() return vec(s:GetSunDirection()) end) end
end

-- { air =, ambient =, felt = } at a place: the game's GetTemperatureAt, GetAmbientTemperatureAt and GetFeltTemperatureAt.
function World.temperature(at)
    local s = Game.one("VoyageTemperatureSubsystem")
    at = here(at)
    if not s or not at then return nil end
    return try("reading the temperature", function()
        local p = V(at)                                                                -- all three: (Vector Location) -> Float
        return { air = s:GetTemperatureAt(p), ambient = s:GetAmbientTemperatureAt(p), felt = s:GetFeltTemperatureAt(p) }
    end)
end

-- Water -----------------------------------------------------------------------------------------------------------------------------------
-- How deep the water is at a place, in cm, from the game's seabed service. nil in a world without that service (seen 2026-12-16).
function World.depth(at)
    local s = Game.one("VoyageSeabedSubsystem")
    at = here(at)
    if not s or not at then return nil end
    return try("reading the depth", function() return s:GetWaterDepthAt({ X = at[1], Y = at[2], Z = 0 }) end)   -- as Autopilot does
end
-- The height (z, in cm) of the water's surface at a place.
function World.waterLevel(at)
    local w, l = Game.world(), Game.lib("VoyageMiscBlueprintFunctionLibrary")
    at = here(at)
    if not w or not l or not at then return nil end
    return try("reading the water level", function() return l:GetWaterHeightAtLocation(w, V(at)) end)            -- (UWorld, Vector)
end
local function locator(what, fn, at)
    local s = Game.one("VoyageLocatorSubsystem")
    at = here(at)
    if not s or not at then return nil end
    return try(what, fn, s, V(at))
end
-- Is that place under water? Is it inside (a room, a hull) rather than under the open sky?
function World.inWater(at) return locator("asking about water", function(s, p) return s:IsLocationInWater(p) end, at) end      -- (Vector)
function World.indoors(at) return locator("asking about a roof", function(s, p) return s:IsLocationInside(p, {}) end, at) end   -- (Vector, Array AActor)
-- How much light the game counts at a place (its spawner's GetLocationLightAmount).
function World.light(at)
    local s = Game.one("VoyageSpawnerSubsystem")
    at = here(at)
    if not s or not at then return nil end
    return try("reading the light", function() return s:GetLocationLightAmount(V(at)) end)                       -- (Vector) -> Float
end

function World.start(menu) menu.world = World end

return World
