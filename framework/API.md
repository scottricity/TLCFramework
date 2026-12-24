# The game API

What a mod can ask of the game and tell it, without writing the lookups itself. Everything hangs on `Menu`, next to `Menu.tab` and `Menu.items`:

| Part | About |
|---|---|
| `Menu.game` | the player's controller and body, messages, looking along a line, the camera, safe type checks, "a save was loaded" |
| `Menu.player` | where the robot is, health and the other gauges, carrying, teleport, died / hurt / vehicle events |
| `Menu.world` | weather, time of day, temperature, water depth and level |
| `Menu.map` | the icons placed on the map, the waypoint, named places |
| `Menu.boats`, `Menu.modules` | boats, their tanks and anchors, and the machines on them |
| `Menu.storage` | containers, what is in them, and everything in crafting reach |
| `Menu.quests` | the player's quests, and numbers the game saves for you |
| `Menu.damage` | hits on things with health, before the game applies them |

```lua
return function(Menu, dir)
    local Game, Player, World = Menu.game, Menu.player, Menu.world

    Player.on("hurt", function(lost, now)
        if now < 20 then Game.message("My mod", ("Only %d health left"):format(now), { id = "MyMod_low" }) end
    end)
    Game.on("ready", function() Menu.log("a save is running, %s", World.now().night and "it is night" or "it is day") end)

    Menu.tab("My mod"):button{ text = "What am I looking at?", onClick = function()
        local hit = Game.lookingAt(1000)
        Menu.log("%s", hit and hit.actor and Game.kind(hit.actor) or "nothing")
    end }
end
```

## Rules

- Places and directions are `{ x, y, z }` in cm. Where a place can be left out, the player's own is used.
- Call these from the game's thread: inside `onClick`, events, hooks and `LoopInGameThread...`, not directly while `mod.lua` loads. `on(...)` is fine while loading.
- Every call answers `nil` (`false`, `0` or an empty list where that reads better) when there is nothing to answer: in the main menu, without a boat, after a game update removed something. None throws for that. A misspelt name (`Player.attribute("mana")`) does throw: that is the mod's mistake.
- Never keep an object of the game between frames. The game deletes things, and a kept one crashes it. Keep `Game.path(o)` and compare, or ask again.
- Events are looked for twice a second, and only while some mod listens.
- A wrong kind of object given to these functions answers `nil`; it never reaches the game. Calling the game yourself, check first with `Game.is`: UE4SS does not, the game crashes, and `pcall` does not catch it.

## How sure is each part

Nothing in this file has run in the real game yet (written 2026-12-18 while the game was in use). Two things stand in for that:

- `tests/api_test.lua <Scripts folder>` runs every call against a fake game that stops on a wrong type, the way the real one crashes.
- **Mods > General > Check the game API** asks the real game every reading question once and writes the answers to `UE4SS.log` as `api:` lines, with a count of what failed. It changes nothing. Press it once with a save loaded and on a boat; the log then shows which calls are right.

Calls marked *as the mods do* are done exactly the way a mod here already does it in the game. The rest call functions no mod has called yet; their parameters were read from the executable, but what the numbers mean (units, ranges) is only what the names say.

## Menu.game

| Call | Gives |
|---|---|
| `Game.controller()`, `Game.pawn()`, `Game.character()`, `Game.world()` | the player's controller; what they steer (robot or vehicle); the robot itself, also while driving; the world. *As the mods do.* |
| `Game.is(o, "VoyageBoatPawn")` | whether `o` is of that class: a game class, an engine class (`"Actor"`), or a full path. `false` for nil and deleted objects. |
| `Game.all(class)`, `Game.one(class)` | every loaded object of a class, or the first. Cheap; ask each time. |
| `Game.kind(o)`, `Game.path(o)` | `"BP_Boat_Barge_C"`; the full path, to remember which one it was. |
| `Game.message(title, body, opts)` | a message in the game's own list. `opts`: `id` (same id replaces), `footer`, `primary`, `throttle`. *As Autopilot does.* |
| `Game.trace(from, to, opts)` | the first thing between two places: `{ at, normal, distance, component, actor }` or nil. `opts`: `ignore = { actors }`, `radius`, `hitPlayer`. *The line as the mods do; the ball is new.* |
| `Game.camera()`, `Game.lookingAt(reach)` | `{ at, forward, pitch, yaw, roll, fov }`; what the player looks at within `reach` cm (500). |
| `Game.playing()`, `Game.version()`, `Game.seconds()` | a save is running; `{ major, minor, patch, build }`; seconds of world time. |
| `Game.autosave()` | asks for an autosave; false if the game does not allow one now. |
| `Game.on("ready", fn(controller))`, `Game.on("gone", fn())` | a player is there (save loaded, new game, or mods reloaded while playing); no player any more. |
| `Game.lib(name)`, `Game.engine(name)`, `Game.static(path)` | the game's and the engine's function libraries, found once. |
| `Game.valid`, `Game.try(what, fn, ...)`, `Game.vec`, `Game.V`, `Game.unwrap` | the helpers every mod had its own copy of. `try` logs a failure once under `what`. |

## Menu.player

| Call | Gives |
|---|---|
| `Player.location()`, `Player.rotation()` | `{ x, y, z }`; `{ pitch, yaw, roll }` of the body. |
| `Player.state()` | `{ alive, swimming, inWater, submerged, depth, onLadder, busy, grabbing, charging, vehicle }`. |
| `Player.attribute(name)` | value, max, min of a gauge: `health`, `charge` (the battery), `oxygen`, `temperature`, `nutrition`, `hydration`, `radiation`, `fever`, `hypothermia`, `stamina`, `pressure`, `level`. |
| `Player.attributes()`, `Player.health()`, `Player.charge()` | all gauges; shorthands. |
| `Player.set(name, value)`, `Player.add(name, amount)` | sets or changes a gauge. |
| `Player.weight()`, `Player.carry(key, amount)` | carried and most; lets the player carry more under a name of your own (`nil` takes it back). |
| `Player.level()`, `Player.playtime()` | |
| `Player.teleport(to, yaw)` | moves the player to a safe spot near `to`; false if the game refuses. |
| `Player.vehicle()`, `Player.holding()` | the vehicle driven; the component and actor held with the grabber. |
| `Player.inventory("bag")` | also `"worn"`, `"holster"`, `"vault"`; for `Menu.storage`. |
| `Player.on(event, fn)` | `died()`, `revived()`, `hurt(lost, now)`, `vehicle(kind or nil)`. |

## Menu.world

| Call | Gives |
|---|---|
| `World.now()` | `{ temperature, coldest, warmest, rain, thunder, clouds, fog, windDirection, windSpeed, time, sunrise, sunset, dayLength, nightLength, night }` as the game holds them around the player. |
| `World.weather(at)` | the same without the time, for a place. |
| `World.wind(at)`, `World.sun()` | a velocity; the sun's direction. |
| `World.temperature(at)` | `{ air, ambient, felt }`. |
| `World.depth(at)` | water depth in cm from the seabed service; nil in a world without it. *As Autopilot does.* |
| `World.waterLevel(at)`, `World.inWater(at)`, `World.indoors(at)`, `World.light(at)` | height of the surface; under water; under a roof; the game's light amount there. |

## Menu.map

| Call | Gives |
|---|---|
| `Map.icons()` | `{ { index, id, x, y } }`, in the order placed. *As Autopilot does.* |
| `Map.addIcon(id, x, y)`, `Map.removeIcon(index)` | `id` is the name of one of the game's icon kinds: take it from an icon the player placed. |
| `Map.waypoint()` | where the player's waypoint is, or nil. *As Autopilot does.* |
| `Map.nearest(kind, at)` | id and place of the nearest `"boat"`, `"location"`, `"portal"`, `"event"`, `"unit"`, `"custom"`, `"waypoint"`, `"player"`. |
| `Map.where(id)`, `Map.describe(id)` | the place; `{ name, title, group }`. |

## Menu.boats and Menu.modules

| Call | Gives |
|---|---|
| `Boats.all()`, `Boats.mine()`, `Boats.nearest(at, within)` | all loaded boats; the one within 60 m of the player. *As Autopilot does.* |
| `Boats.of(actor)` | the boat an actor is, is fixed to, or belongs to as a module. *As Ship Guard does.* |
| `Boats.read(boat)` | `{ kind, path, at, yaw, speed, steering, throttle, enginePower, anchored }`; speed in m/s. |
| `Boats.resource(boat, name)` | have and most of `electricity`, `diesel`, `petrol`, `methane`, `oil`, `freshWater`, `saltWater`, `oxygen`, `steam`, `heat` ... on board. *As Autopilot does.* |
| `Boats.anchors(boat, down)` | drops or lifts them. *As Autopilot does.* |
| `Boats.modules(boat)` | the machines on board. |
| `Modules.of(actor)`, `Modules.read(module)`, `Modules.amount(module, name)` | an actor's module; `{ item, owner, power, broken, durability, maxDurability }`; have and most of a resource in it. |

Steering a boat is not here: Autopilot does it through the boat's own wheel and throttle switches, see the top of `mods/Autopilot/mod.lua`.

## Menu.storage

An item can be given as a `Menu.items` handle, a full path, or the game's own item object.

| Call | Gives |
|---|---|
| `Storage.contents(inv)` | `{ { slot, item, count } }`. *As Container Utils does.* |
| `Storage.amount(inv, item)`, `Storage.put(inv, item, n)`, `Storage.remove(inv, item, n)` | count; how many fitted; how many were taken (they are gone). *As `Menu.items` does.* |
| `Storage.name(inv)`, `Storage.owner(inv)`, `Storage.of(actor)`, `Storage.all()` | the player's name for it; its actor; an actor's inventories; every loaded one (not every frame). |
| `Storage.near(at, range)` | the containers crafting would use from there. `range` 0 or nothing is the game's own reach. |
| `Storage.count(item, at, range)`, `Storage.take(item, n, at, range)` | how many are in reach; takes them as crafting does and says how many it got. |

## Menu.quests

| Call | Gives |
|---|---|
| `Quests.variable(key, default)`, `Quests.setVariable(key, value)`, `Quests.hasVariable(key)` | a whole number under a name, which the game keeps for its quest scripts. Use your mod's name in the key; `nil` removes it. Whether the save keeps them has not been checked in the game. |
| `Quests.list(status)` | `{ { name, title, status } }` for `"active"`, `"ready"`, `"completed"`, `"available"`, `"failed"`, `"aborted"`, `"starting"`. |
| `Quests.all()`, `Quests.active()` | all of the above; how many are running. |

Nothing here starts, completes or changes a quest.

## Menu.damage

| Call | Gives |
|---|---|
| `Damage.on(fn(hit))` | before the game applies a hit to something with health: `hit.target`, `hit.part`, `hit.amount`, `hit.causer`, `hit.byPlayer`, `hit.set(x)` (0 blocks it). *As Ship Guard does.* |
| `Damage.health(actor)` | its health, or nil. |
| `Damage.deal(actor, amount)`, `Damage.repair(actor, amount)` | through the game's own `TakeDamage`; both answer the health afterwards. *Repairing as Ship Guard does.* |

Ship parts, modules, engines, boats and crates have this health; enemies and the player do not (use `Player.on("hurt")` for the player). Boats and engines take a hit a second time on a path no script sees; `mods/ShipGuard/mod.lua` explains it and how it deals with it.

## Adding to it

1. Find the function in `tools/reflect/classes.txt`.
2. `python tools/reflect/sigs.py <game exe> <class regex> [function regex]` prints it with the real class behind every object parameter, for example `FindBoat(Object:UWorld World, Object:UVoyageModuleComponent Module, ...)`. `tools/reflect/structs.py` does the same for structs and enums.
3. Check every object with `Game.is` before the call, wrap the call in `Game.try`, and note the parameters in a comment beside it.
4. Add it to `tests/api_test.lua` with a fake that calls `need(...)` on each object, and to `Api.check` in `Scripts/api.lua` if it only reads.

After a game update, run `sigs.py` again for the classes named in the comments of `Scripts/game.lua`, `player.lua`, `world.lua`, `map.lua`, `boats.lua`, `storage.lua`, `quests.lua` and `damage.lua`, then press **Check the game API**.
