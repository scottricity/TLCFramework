# TLCFramework

In-game mod menu for The Last Caretaker (Unreal 5.8.2), laid out like the game's Options window and built from the game's own widgets. Runs on UE4SS v4.0.0.

- `install.ps1` adds UE4SS and the framework to the game folder. It changes no game file, and never copies a `settings.lua` (the player's choices stay as they are). Restart the game after the first install.
- `uninstall.ps1` removes both, including mods in the game's `mods` folder. Close the game first.
- Open the menu with **Mods** in the pause menu or **F10** (the game uses F1 to F8). Both can be changed in `TLCFramework/Scripts/config.lua`.
- **Save Backup** in the pause menu opens the game's own window for choosing a backup slot, from anywhere. It is the game's hidden developer button (`SaveBtn`), shown by `pausemenu.lua`; the game does the saving. `SaveButtonLabel` in `config.lua` renames it or, with `false`, hides it again.
- **Mods > General > Reload Mods** restarts the framework and every mod without restarting the game. **Ctrl+End** does the same for all UE4SS mods, but without first stopping our loops, so prefer Reload Mods.

## Making a mod

A mod is a folder with a `mod.lua` in it:

    TLCFramework/mods/MyMod/mod.lua

Every folder there is loaded automatically, in alphabetical order. Copy `mods/Example` to start. Edit in `framework/TLCFramework/mods`, run `install.ps1`, then use Reload Mods. You can also edit directly in the game's `ue4ss/Mods/TLCFramework/mods`, but `install.ps1` overwrites files of the same name there.

```lua
return function(Menu, dir)
    local tab = Menu.tab("My mod", "Shown on the right until you point at a setting.")
    tab:toggle{ id = "god", text = "God mode", desc = "What it does.", default = false, onChange = function(on) end }
    tab:slider{ id = "speed", text = "Speed", min = 1, max = 5, step = 0.5, default = 1, onChange = function(v) end }
    tab:list{ id = "mode", text = "Mode", options = { "A", "B" }, default = 1, onChange = function(i, text) end }
    tab:label{ text = "Danger zone" }
    tab:button{ text = "Delete it", critical = true, onClick = function(row) row:setText("Done") end }
end
```

- `Menu.tab(title)` creates a tab, or returns the existing one with that title.
- `Menu.page(title, desc)` makes a page that is not in the Mods window, with the same rows; `Menu.open("TITLE", { page })` shows it in a window of its own. Leave out `id` and set `item.default` before opening to show the values of one thing in the world.
- Values with an `id` are saved to `Mods/TLCFramework/settings.lua` under the tab title. `onChange` runs only when a value changes, not at startup; read a saved value with `Menu.value(item)`, where `item` is what `tab:toggle{...}` returned.
- `picture = "full path"` (or a function returning one) on any row shows a png or jpg below the description.
- `critical = true` makes a button red.
- `tab.opacity = 0.6` (or a function returning one) makes the whole window that see-through while that tab is shown, to watch the game behind it; the pause menu (`VoyageInGameMenuWidget`) and visible `BackgroundBlur` widgets are hidden meanwhile and restored on another tab or when the window closes.
- `Menu.lookAtYourself{ distance = 230, aim = 10, rise = 20, fov = 65 }` (all optional, cm and degrees) closes the menu and shows the player from the front: it turns on the game's outside view, so the whole body is drawn, and looks through a camera of its own that follows the player and keeps out of walls. Calling it again goes back to the player's own eyes; it also ends by itself when the game takes the camera or a save is loaded, and survives Reload Mods (`Scripts/selfie.lua`).
- All UE4SS Lua functions are available. All mods share one Lua state, so keep variables `local`.
- While mods load, `LoopInGameThread...`, `ExecuteInGameThread...`, `NotifyOnNewObject` and `RegisterHook` are only noted down, and return nothing. They take effect together about 0.3 s after the last mod has loaded, because the game and UE4SS must not run Lua at the same time (`Scripts/gamethread.lua`).
- Stutters are recorded: when a frame takes over 100 ms, `UE4SS.log` gets a line `stutter: a frame took ... ms, ... ms of it in mods (which)`, and two minutes after the start one line with every mod's average per frame (`Scripts/gamethread.lua`).
- A mod that fails to load is skipped, and the error is shown in the description of Reload Mods and in `ue4ss/UE4SS.log`.

## The game API

`Menu.game`, `Menu.player`, `Menu.world`, `Menu.map`, `Menu.boats`, `Menu.modules`, `Menu.storage`, `Menu.quests` and `Menu.damage` answer the questions mods keep asking (where is the player, what is the weather, which boat is this on, what is in reach for crafting, who hit what) and do the type checks that keep a wrong object from crashing the game: see [API.md](API.md). **Mods > General > Check the game API** asks the running game all of it once and writes the answers to `UE4SS.log` (`api:` lines); it changes nothing. `tests/api_test.lua <Scripts folder>` runs it against a fake game.

## Items

Mods can add their own items and work with the game's: see [ITEMS.md](ITEMS.md). In short, `tools/items/build.py` makes them from a model and a short `item.json`, `Menu.items` gives, takes, unlocks and watches them, and `sync-items.ps1` (part of `install.ps1`) makes the game know them, so saves and crafting work.

## Paints

Own paints for the boat, character, guns and Felis from one picture: see [PAINTS.md](PAINTS.md). `python tools/paints/paint.py new <Name> <picture>` draws a preview, `build <Name>` makes the paint. No Unreal needed.

## Player models

Another character in the player's place, from any rigged humanoid model: see [PLAYERMODELS.md](PLAYERMODELS.md), which also lists the bones of the default player. `python tools/playermodel/playermodel.py new <Name> <model>` fits it to the game's skeleton and draws a preview, `build <Name>` makes the pak. Chosen under **Mods > Player Model** (`mods/PlayerModels`). `tests/playermodels_test.lua <TLCFramework folder>` runs the script against a fake game, `python tools/playermodel/selftest.py` checks the tool.

## Cartridges

Homemade games for the PECO terminals: see [CARTRIDGES.md](CARTRIDGES.md). `tools/cartridges/build.py` turns a script and a short `cartridge.json` into a cartridge with its own box, saved best score and place on every terminal. Start from `examples/CartridgeExample`.

## Mods for adults

Put an empty file called `adults_only.txt` in the mod's folder, next to `mod.lua`.

- None of that mod's Lua runs until the player confirms being 18 or older. The question appears once, in the main menu, and covers every 18+ mod.
- **Yes** starts those mods right away. **No** leaves them off; the game and all other mods work as usual. Both answers are saved. Closing the window without choosing also leaves them off, and the question returns at the next start.
- **Mods > General > 18+ Mods** asks again, so either answer can be changed later.
- This only holds back what is in the mod's folder under `TLCFramework/mods`. A `.pak` in the game's `Paks` folder, or a separate UE4SS mod, is loaded by the game or UE4SS whatever the answer is. Such files may only contain things that stay unseen until the gated `mod.lua` uses them, not replacements for the game's own assets.

## After a game update

1. `python tools/setup.py` reads the game's classes again, then `python tools/items/selftest.py`, `python tools/paints/selftest.py` and `python tools/playermodel/selftest.py` say whether the tools still understand its files.
2. Build items, paints and cartridges again and install them. Items made for an older version can stop the game from starting ("Bad name index"). If that happens, remove `TLCItem_*_P.*` from `Voyage/Content/Paks` until they are rebuilt.
3. In the game, press **Mods > General > Check the game API** and read the `api:` lines in `UE4SS.log`.

`tools/reflect/classes.txt` (made by `setup.py`) lists every native class, function and property. `python tools/reflect/sigs.py <game exe> <class regex> [function regex]` prints functions with the real class behind every parameter. Look there before calling a game function from Lua: UE4SS does not check types, and a wrong one crashes the game.

The Mods button in the pause menu relies on a hidden field (`NAV_OFFSET` in `pausemenu.lua`). If an update moves it, the mod notices, leaves it alone and logs `not numbered yet`; the button still opens the menu but does not stay selected.

## Tests

`lua framework/tests/mock_test.lua <copy of framework/TLCFramework>` checks the menu without the game. Use a copy: it writes `settings.lua`. The first lines of each file in `tests` say what it needs.
