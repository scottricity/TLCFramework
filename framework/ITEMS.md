# Modded items

Custom items that the game treats like its own: they are saved, crafted, stacked, stored, dropped, dismantled and shown in the build menu by the game itself. Every slot that holds one shows a small orange icon (General > Mark modded items).

Two parts, usable on their own:

- **Make items**: `tools/items/build.py` turns a folder with an `item.json` and your models into a mod.
- **Use items**: `Menu.items` in any mod's `mod.lua`.

## Make an item

A new item starts as a copy of one of the game's own and keeps everything that one does. You say what is different. See `examples/ItemExample`.

```json
{
  "mod": "MyMod",
  "items": [
    {
      "name": "DA_MyMod_Crate",
      "like": "DA_Prop_WorkTable",
      "title": "My Crate",
      "description": "Shown in the tooltip.",
      "model": "crate.glb",
      "recipe": { "DA_Material_Iron": 3 },
      "set": { "Weight": 25 },
      "unlock": true
    }
  ]
}
```

| Field | Meaning |
|---|---|
| `name` | Unique in the whole game, starts with `DA_`; put your mod's name in it. Never change it once the item is in a save. |
| `like` | The game item to copy. `python build.py like crowbar` searches for one. |
| `model` | .glb, .gltf, .fbx, .obj or .blend in real size, or a mesh of the game (`/Game/...`). Textures come from its materials. Left out: the original's. |
| `icon` | A square .png. Left out: a picture of the model, or the original's icon if there is no model. |
| `recipe` | What it is made from. Items by name, of the game or (by full path) of a mod. |
| `set` | Any other single value the item stores: `python build.py show DA_Prop_WorkTable` lists them. |
| `unlock` | `true`: available from the start, instead of after scanning one. |

```powershell
cd tools\items
python build.py C:\path\to\MyMod
```

It writes `paks/TLCItem_MyMod_P.*` (the items), `paks/TLCMod_MyMod_P.*` (models and icons), and `mods/MyMod` with `items.json` and an empty `mod.lua`. Then close the game, run `install.ps1` and start the game. Models need Blender and Unreal Engine 5.8 (`python tools/tlcpaths.py` shows whether they are found); without own models or icons neither is used.

What to copy for what:

| Wanted | `like` | Notes |
|---|---|---|
| Decoration, furniture | `DA_Prop_WorkTable` | |
| Component, material | `DA_Part_BatteryCell`, `DA_Material_Iron` | Usable in recipes. |
| Melee weapon | `DA_Equipment_Melee_Crowbar` | Own model in the hand too. Origin = grip. |
| Tool, gun | `DA_Equipment_RepairTool`, `DA_Weapon_ElectricPistol` | Works like the original. **In the hands it still looks like the original**; the own model is used for the loose item. |
| Food, batteries | `DA_Consumable_Battery` | |

Not possible yet: own models for held guns and tools, new kinds of behaviour without a script, and copies of seeds and of two camera attachments (the tool says so).

## Use items from a script

```lua
return function(Menu, dir)
    local crate = Menu.items.get("DA_MyMod_Crate")                           -- a modded item
    local iron  = Menu.items.get("/Game/Data/Assets/Materials/DA_Material_Iron") -- one of the game's

    crate:on("gained", function(now, before) Menu.log("now %d crates", now) end)
    Menu.tab("My mod"):button{ text = "Give me one", onClick = function() crate:give(1) end }
end
```

| Call | Does |
|---|---|
| `Items.get(name)` | A modded item by name (from any mod), any other by full path. |
| `Items.all(mod)` | Every modded item, or those of one mod. |
| `item:give(n)` | Puts n in the player's bag; returns how many fitted. |
| `item:equip()` | Puts one on the player if its slot is free; returns the slot or nil. |
| `item:take(n)` | Takes up to n from bag, holster and body; returns how many. |
| `item:count(where)` | `"bag"`, `"worn"`, `"holster"`, `"tray"` (crafted, not collected), or nothing for the first three together. |
| `item:unlock()` | Makes it buildable or craftable. |
| `item:actors()` | Its actors in the world. |
| `item:asset()` | The game's data object: read or change any field, e.g. `item:asset().Weight = 5`. Ask again each time, do not keep it. |
| `item:listed()` | The list of the game's catalogue it is in, or nil. |
| `item:on(event, fn)` | `gained(now, before)`, `lost(now, before)`, `worn(isWorn)`, `world(actor)`: built, dropped, or there when a save was loaded. |

- Call these from the game's thread: inside `onClick`, events, hooks and `LoopInGameThread...`, not directly while `mod.lua` loads. `get`, `all` and `on` are fine there.
- Mods load in alphabetical order. An item of a mod that loads later is not there yet while `mod.lua` runs; get it in a callback.
- Separate UE4SS mods have their own Lua and cannot reach `Menu.items`. Put the script in `TLCFramework/mods` instead.

## Items made another way

Any cooked item works if its mod has an `items.json`:

```json
{ "items": [ { "asset": "/Game/TLC/Projector/DA_RoundProjector", "class": "VoyageItem" } ] }
```

`class` is the item's native class. `type` overrides the catalogue list if the item names its own. `unlock` as above.

## How the game gets to know them

The engine fills its item catalogue while the game starts, from the game's `AssetRegistry.bin` and from one in the folder of each enabled plugin. `sync-items.ps1` (run by `install.ps1`) collects every mod's `items.json` into such a file for the plugin Paper2D, which the game ships without one, and packs it as `TLCItems_P.pak`. No file of the game is changed. Run it again, with the game closed, after adding or removing a mod with items.

- `UE4SS.log` says for each item `known to the game as ...` or `NOT in the game's catalogue`; the latter is also shown under Reload Mods.
- The game ignores a .pak without a .utoc beside it, so `TLCItems_P.utoc/.ucas` are an empty container. Keep all three.
- Removing a mod leaves its items in saves unknown; the game drops them when the save is loaded.

After a game update: `python tools/setup.py`, then in `tools/items` `python selftest.py` (takes every item of the game apart and rebuilds it; 1015 identical, 0 different, 11 refused on 2026-12-16), then build again. `tools/items/catalogue-folders.txt` is the game's list of folders per type, read while it ran.

Tests: `tests/items_test.lua <Scripts folder> <empty folder>` and `tests/badge_test.lua <Scripts folder>`.
