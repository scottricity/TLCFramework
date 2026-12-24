# TLCFramework

Unofficial modding framework and toolkit for **The Last Caretaker** (Unreal Engine 5.8). Mods get a tab in a menu that looks like the game's own, a tested way to talk to the game from Lua, and tools that make new items, paints, player models, terminal games and music.

No file of the game is changed, and none of the game's files are in this repository. The tools read them from your own copy.

![A paint made from one picture](framework/examples/PaintExample/preview.png)

## What is in it

| Part | For | Guide |
|---|---|---|
| Mod menu | Toggles, sliders, lists and buttons under **Mods** in the pause menu or F10; saved settings, hot reload, an optional 18+ question | [framework/README.md](framework/README.md) |
| Game API | Player, world, weather, map, boats, storage, quests, damage | [framework/API.md](framework/API.md) |
| Items | New items from a model and a short `item.json`, known to saves, crafting and the build menu | [framework/ITEMS.md](framework/ITEMS.md) |
| Paints | A picture becomes a paint for boat, character, guns and Felis | [framework/PAINTS.md](framework/PAINTS.md) |
| Player models | Any rigged humanoid in the player's place | [framework/PLAYERMODELS.md](framework/PLAYERMODELS.md) |
| Cartridges | Games for the PECO terminals and music for the Data Recovery Deck | [framework/CARTRIDGES.md](framework/CARTRIDGES.md) |

### How far each part is tested

| Part | State |
|---|---|
| Mod menu, pause menu entry, hot reload, 18+ question | Used in the game |
| Items | Used in the game: they are built, and the game's catalogue knows them |
| Player models | A model was worn in the game; long play and vehicles are not checked yet |
| Paints, cartridges | The finished files are read back and checked; reports from the game are welcome |
| Game API | Checked against a fake game. **Mods > General > Check the game API** tries it in yours and changes nothing |

Made for the game's version of 17 December 2026. After an update of the game see [After a game update](framework/README.md#after-a-game-update).

## Install, to play

Download `TLCFramework-<version>.zip` from the releases, close the game and unpack it into the game's folder (Steam: right-click the game > Manage > Browse local files), so that its `Voyage` folder lands on the game's. It includes [UE4SS](https://github.com/UE4SS-RE/RE-UE4SS) 4.0.0. If you already have UE4SS 4, take `TLCFramework-<version>-without-UE4SS.zip`.

After adding or removing a mod with items, paints or cartridges, close the game and run `Update modded items.cmd` in `Voyage\Binaries\Win64\ue4ss\Mods\TLCFramework`.

## Install, to make mods

1. Clone this repository, or unpack its source.
2. Unpack `UE4SS_v4.0.0.zip` from [UE4SS's releases](https://github.com/UE4SS-RE/RE-UE4SS/releases/tag/v4.0.0) into `tools/ue4ss`, so that `tools/ue4ss/dwmapi.dll` exists.
3. Close the game and run

   ```powershell
   powershell -ExecutionPolicy Bypass -File framework\install.ps1
   ```

That is all for script mods: copy `framework/TLCFramework/mods/Example` and start.

```lua
return function(Menu, dir)
    local tab = Menu.tab("My mod")
    tab:button{ text = "Hello", onClick = function() Menu.log("hello") end }
end
```

The tools need more:

- **Python 3.12** or newer, 64-bit, then `python -m pip install -r requirements.txt`
- **An Oodle DLL** (`oo2core*.dll`) to read the game's archive. It is not free to share, so it is not here. Unreal Engine 5.8 brings one, which the tools find by themselves; or put one from a game you own into `tools/`.
- **Unreal Engine 5.8** and **Blender** for own models and artwork. Player models also need Visual Studio's C++ tools, once. Paints need neither.
- **ffmpeg** on the path, only for music made from recordings.

```powershell
python tools\setup.py
```

checks all of this and reads the class list from your game. If something is not found, copy `settings.example.json` to `settings.json` and correct the paths. Run it again after every update of the game.

## Sharing what you made

A mod is its folder in `TLCFramework/mods` and, if it has any, its `TLC*_<Name>_P.pak/.utoc/.ucas`. Zip them the way they lie in the game:

```
Voyage/Binaries/Win64/ue4ss/Mods/TLCFramework/mods/<Name>/
Voyage/Content/Paks/TLC..._<Name>_P.*
```

Name TLCFramework as a requirement, and tell players to run `Update modded items.cmd` if the mod has items. Only share models, pictures and music you may share. Never share models or textures exported from the game.

## Licence

MIT, see [LICENSE](LICENSE); mods made with it are yours. `tools/reflect/cooked/acl/dec.exe` is built from the `dec.cpp` next to it with the Animation Compression Library and Realtime Math (both MIT, see [licenses](licenses)). UE4SS is MIT-licensed work of its authors.

Not made or supported by the developers of The Last Caretaker. The game and its names belong to their owners. Back up your saves.
