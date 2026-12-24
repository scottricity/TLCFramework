# Homemade cartridges

New games for the PECO terminals, on cartridges like the game's own: an item with a box and an icon, listed under Cartridges on every terminal, with its best score in the player's save game.

A cartridge is a folder with a `cartridge.json` and a script. `cart.js` (in `tools/cartridges`) brings the screen, pictures, letters, buttons, sound and saving. `examples/CartridgeExample` is the smallest complete one: copy it to start.

```json
{
  "mod": "MyGame",
  "title": "My Game",
  "description": "Shown on the terminal and in the tooltip.",
  "scripts": ["game.js"],
  "icon": "icon.png",
  "art": "art.png",
  "box": "box.png",
  "sounds": { "sunk": "MTS_Sys_Peco_Game_Athletics_Fault" },
  "recipe": { "DA_Material_Plastic": 1 },
  "unlock": true
}
```

| Field | Meaning |
|---|---|
| `mod` | Short and unique, letters and digits. Never change it once the cartridge is in a save. |
| `scripts` | In this order, after `cart.js`. Left out: `game.js`. Everything ends up in one page, so pictures must be drawn by the script or be `data:` addresses. |
| `icon`, `art` | Square .png, 256 x 256: the item, and the picture on the terminal. Left out: those of the game's Boing Ball cartridge. |
| `box` | 4096 x 2048 .png printed on the box. In quarters of that size: back 63-489, spine 490-544, front 545-957, other spine 958-1024 from the left, full height. |
| `sounds` | Event name and a sound of the game, which plays it on `Cart.notify(name)`. |
| `recipe` | Makes it craftable. |
| `unlock` | `false`: not on the terminals until the player has one. |

## Build

```powershell
python tools\cartridges\build.py try C:\path\to\MyGame
```
writes `try.html` into the folder, to play in a browser: arrows or WASD, Enter or Space for Select, X Y C, Q and E.

```powershell
python tools\cartridges\build.py C:\path\to\MyGame
```
makes everything. Then close the game, run `framework\install.ps1` and start it. With artwork this needs Unreal 5.8 and some minutes; without, seconds.

After that, changing the script needs no restart: run `build.py page <folder>`, copy the mod's `cartridge.html` to the same place in the game, and start the cartridge again.

Players need only the mod's folder and its `TLC*_MyGame_P.*` files.

## Music cartridges

With `song` in place of `scripts` the cartridge holds music, for the Data Recovery Deck (the boombox) and the terminals, like the game's own tracker songs:

```json
{ "mod": "MySong", "title": "My Song", "author": "Who wrote it", "description": "...", "song": "song.ogg", "box": "box.png" }
```

`song` is an `.xm` tracker module, which goes in untouched, or any recording ffmpeg can read, up to 18 minutes. A recording is cut into overlapping pieces that play as one; it takes about 6 MB a minute and is loaded with the item, so keep an eye on the size. `"louder": 5` makes a recording 5 dB louder (up to 12) and holds back the peaks that would not fit, for pieces with very quiet parts. `icon`, `art`, `box`, `recipe` and `unlock` work as above. `"weight"` is 0.3 if left out, 0.001 at least. A `CREDITS.md` in the folder is copied into the mod: put the licence of the recording there.

After changing only texts, songs or weights, `build.py items <folder>` skips the artwork and Unreal.

Several songs can share one mod, which is much quicker to build than one mod each: `{ "mod": "MyAlbum", "cartridges": [ { "name": "First", "title": ..., "song": ... }, ... ] }`. Never change a `name` once its cartridge is in a save. A cartridge that used to be a mod of its own joins with `"was": "ItsOldMod"`, so that copies in saves stay valid; then remove the old mod. `tools/cartridges/boxart.py` lays out box and icon around one picture.

`python tools\cartridges\module.py song.xm song.wav` plays a module into a sound file. `tests/song_pak_test.py` reads the finished pak back.

## Cart

```js
Cart.run({ width: 320, height: 200, crt: true, start() {}, tick() {}, draw(g) {} });
```

`tick` runs 60 times a second whatever the frame rate; `draw` once per picture. The picture is enlarged by a whole number; `crt: false` turns scanlines and dark corners off.

| | |
|---|---|
| `Cart.pressed(b)` | Was it pressed since the last tick? `left right up down select special1 special2 special3 prev next`. **The terminal reports presses only, never holding or letting go.** Back always closes the cartridge. |
| `Cart.sprite(rows, colours)` | A picture from text, one letter per pixel, `.` is see-through. |
| `Cart.picture(w, h, fn(g))` | Painted once, shown often, such as a level. |
| `Cart.sounds({ name: { wave, step, volume, slide, notes } })`, `Cart.play(name)` | `wave` is square, triangle, sawtooth or noise; `notes` like `"C4:2 E4 - F#4:4"`; `slide` in semitones. |
| `Cart.music({ step, voices: [{ wave, volume, notes }] })` | Repeats until `Cart.music(null)`. `Cart.tempo = 1.5` speeds it up. |
| `Cart.save(object)`, `Cart.saved` | Kept in the save game. Already filled in when `start` runs. |
| `Cart.notify(event, value)` | Tells the terminal; plays the sound listed for it. |
| `Cart.random(seed)` | Returns `rnd()` 0 to 1, `rnd(6)` 0 to 5, `rnd(list)` one of it. |

`g` in `draw`: `clear(colour)`, `rect(x, y, w, h, colour)`, `box(...)` (outline), `sprite(s, x, y, { flipX, flipY, tint, scale, centre })`, `text(t, x, y, colour, { align, scale, shadow })`, `measure(t, scale)`, `fade(amount, fn)`, `context` (the canvas itself). Capital letters, digits and common signs only.

An error in a script is shown on the terminal's screen.

## Tests

Set `window.CART_TEST` before `cart.js` runs: nothing moves until `Cart.step(['left'], true)`. A whole game can be played that way without a browser.

## How it works

A cartridge item (`VoyageCartridgeItem`) points to a `VoyageWebPage`. If that has no native game class, the terminal reads the file in its `Path`, puts its scripts in place and shows it in the game's own browser. Paths count from the game's `Content` folder, and ours lead to the mod's folder. The buttons arrive as calls of `navLeft()`, `navSelect()` and so on; `window.ue.voyage` takes values to save and events. The build tool copies the game's Boing Ball cartridge and its page, and changes what differs.
