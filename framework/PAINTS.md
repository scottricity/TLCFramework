# Paints

A paint is an item (a bucket) that recolours the boat (hull, tower, deck, flag), the character (head, torso, arms, legs, scarf), the bolt guns and Felis. `tools/paints/paint.py` makes one from a single picture in under a minute. Unreal and Blender are not needed.

## From a picture to a paint

```powershell
cd tools\paints
python paint.py new Sunset C:\path\to\picture.png --title "Sunset"
```

This makes `paints/Sunset` with a copy of the picture, `paint.json` and **`preview.png`**. Look at the preview, change `paint.json`, and draw it again until it is right:

```powershell
python paint.py preview Sunset
python paint.py build Sunset
```

`build` writes `framework/paks/TLCPaint_Sunset_P.*` and the mod folder `PaintSunset`. Then close the game, run `framework/install.ps1`, start the game. Never install while the game runs.

### For a session that was handed an image

1. Look at the image. Choose a mode: a logo, character or badge is `emblem`; a scene or photo is `cover`; a pattern that repeats is `tile`. `auto` usually gets it right.
2. Run `new`, with a title and a short description in the style of the game's own: one or two dry sentences in quotation marks, as if someone aboard had said it.
3. Open `preview.png` and check: does the picture stand out from the base colour? Is the important part cut off on the hull (a very wide strip; move `focus`)? Do character and boat fit together? Other base colours per part often help most.
4. `preview` again after each change, then `build`. Show the user the preview. Install only with the game closed.

## paint.json

| Field | Meaning |
|---|---|
| `name` | Letters and digits. The item becomes `DA_Paint_<name>`. Never change it once the paint is in a save. |
| `title`, `description` | Shown in the game. |
| `image` | The picture, in the paint's folder. Any size; 1000 pixels or more is best. |
| `mode` | `cover`: every surface shows the whole picture, cut to fit. `tile`: the picture repeats. `emblem`: a badge at fixed places on the base colour, repeated on the scarf. A plain background is cut away by itself. |
| `base` | Colour under and around the picture, `#rrggbb`. The lower hull always has this colour. |
| `scale` | Size of the badge or of one repeat; 1 is normal. |
| `focus` | `[x, y]` from 0 to 1: the point of the picture that stays in view in `cover`. |
| `turn` | Quarter turns clockwise. |
| `recipe` | Such as `{ "DA_Pigment_Carbon_Black": 3 }`. Left out: pigments that match the colours. |
| `unlock` | `true`: can be crafted from the start. `false`: has to be found first. |
| `parts` | Other settings for a group (`Boat`, `Character`, `Weapons`, `Felis`) or one part (`Boat/Deck`, `Character/Scarf`, ...): `image`, `mode`, `base`, `scale`, `focus`, `turn`, or `texture`. |

Parts: `Boat/Hull`, `Boat/Tower`, `Boat/Flag`, `Boat/Deck`, `Character/Head`, `Character/Torso`, `Character/Arms`, `Character/Legs`, `Character/Scarf`, `Weapon_Bolt/Receiver`, `Weapon_Bolt_50cal/Receiver`, `Weapon_BoltPistol/Receiver` (uses the rifle's texture unless it has settings of its own), `Felis/Felis`, `Bucket`.

`examples/PaintExample` shows one with settings per part: `python paint.py preview ..\..\framework\examples\PaintExample`.

### Painting a part by hand

`python paint.py template` puts a clear sheet with outlines for every part in `paints/_template`. Paint under the outlines, delete them, save the sheet in the paint's folder and name it: `"parts": { "Boat/Hull": { "texture": "hull.png" } }`. See-through places show the base colour. Things to know:

- Hull: upper half is port, lower half starboard, both upright.
- Tower: top left starboard, top right port, bottom left aft, bottom right front. Port and aft are mirrored: draw text backwards there.
- Torso: left is the back, right is the chest. The second arm and leg are mirrored.
- Guns: both sides show the same strip, so text is backwards on one side.
- Deck: shown once, on the foredeck, bow to the right (repeated over the whole deck in `tile`).

## Limits

- The preview shows placement and colours. Wear, dirt and gloss come from the game's own paints and look different in the game.
- Other weapons and vehicles cannot be painted; the game's own paints do not cover them either.
- **After a game update** run `python selftest.py` and then `python paint.py build all`, and install again: paints refer to shaders in the game's archive, and an update can replace those.
- To remove a paint: close the game, delete `TLCPaint_<Name>_P.*` in `framework/paks` and in the game's `Content/Paks`, and the folder `PaintName` in both `mods` folders, then run `install.ps1`.

## How it works

Every part of a paint is a material instance with one picture (`PaintTexture`), a `BaseColor` and some numbers. The tool copies the cooked materials and textures of one of the game's paints from the archive, swaps names, picture and values, and writes them as a container of our own. The copies keep the ids of the original's compiled shaders, which the container's header must list as well.

- `layout.py`: per part, which material is copied, and where pictures go. Measured from the game's models (third UV channel).
- `art.py`: picture to textures. `paint_preview.py`: draws the preview and the icon; models are kept in `cache/`.
- `material.py`, `cooked_texture.py`: the copies. `../items/writer.py`: the container (Oodle, as in the game's).
- `build` reads the finished packages back and stops if anything is missing or differs from what was asked.
- `selftest.py [1/6]`: rebuilds all materials and textures of the game's paints; 528 and 360 identical on 2026-12-22, one unusual flag texture refused (expected, not used).
