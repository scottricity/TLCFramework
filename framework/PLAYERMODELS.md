# Player models

Puts another character in the player's place. `tools/playermodel/playermodel.py` takes a rigged humanoid model with **any** skeleton (Mixamo, VRM, Unreal, Rigify, Biped, Daz, Character Creator, MMD or your own names), moves it onto the game's skeleton and makes a mod of it. In the game it is chosen under **Mods > Player Model**.

The animations, held tools, holsters, collision and the first-person view stay the game's own. The model keeps its own proportions.

Everything in this guide is measured from the game's unmodded player, `/Game/Characters/Mechanical_Light_01_A/SKM_PlayerCharacter`.

## From a model to a mod

```powershell
cd tools\playermodel
python playermodel.py new Diver C:\path\to\diver.fbx
```

This makes `playermodels/Diver` with a copy of the model, `model.json` and **`preview.png`**: your model beside the default player in seven poses, most of them real clips of the game. Look at the preview, change `model.json`, draw it again until it is right, then build:

```powershell
python playermodel.py preview Diver
python playermodel.py build Diver
```

`preview` takes about 20 seconds, `build` about 2 minutes (Unreal 5.8). The very first build takes about 13 minutes: it also compiles a small Unreal plugin, which needs Visual Studio, and Unreal's shaders. It writes `framework/paks/TLCPlayer_Diver_P.*` and `framework/TLCFramework/mods/PlayerModels/models/Diver.lua`. Then close the game, run `framework/install.ps1`, start the game and choose the model. Never install while the game runs.

### For a session that was handed a model

1. Check that the model may be used for this (licence, maker), and note the maker for `author`.
2. Run `new`. If it says `no counterpart found for: ...`, run `python playermodel.py bones <Name>` (or read the list in the message) and fill in `"bones"` in `model.json`. Then `preview`.
3. Read what the tool prints. Every line with `!` needs an answer: parts left out, points without weights, see-through materials, size.
4. Check the bone lines: is each of the game's bones matched with the right one? A swapped left and right or a twist bone taken for the arm shows here first.
5. Open `preview.png` and go through [Reading the preview](#reading-the-preview).
6. `build`. It reads the finished files back and stops if anything is not as the game needs it. Show the user the preview.
7. Install only with the game closed, then go through [First test in the game](#first-test-in-the-game).

To try the whole road without a model of your own: `python playermodel.py reference` exports the default player to `exports/PlayerReference/DefaultPlayer.glb`, and `new Test ..\..\exports\PlayerReference\DefaultPlayer.glb` makes a model of it that must look exactly like the original. That file is the game's own; use it to work with, do not pass it on.

## What the model needs

- **File**: `.fbx`, `.glb`, `.vrm` or `.blend`. A `.glb` or `.blend` keeps the textures best.
- **One armature** that moves the visible meshes, with vertex groups (skin weights) named like its bones. Several meshes are fine. Meshes without the armature are left out: give them an Armature modifier and weights, or parent them to a bone and apply.
- **A humanoid** with the bones marked *needed* below, standing upright (Z up in Blender) in its rest pose. A-pose, T-pose or anything between is fine; arms and legs should be roughly straight and the feet flat. Which way it looks does not matter.
- **Weights**: up to 8 bones per point; the largest 8 count.
- **UV map** and ordinary textures (Principled shader: Base Color, Normal, Roughness, Metallic).
- **Size**: anything; the tool scales it. Up to about 250,000 triangles (the default player has 164,760).
- Not used: bone names and bone rolls of your own (any will do), IK and control bones, shape keys, cloth, animations.

## The rig

![The default player's rig](pictures/player-rig.png)

The game's skeleton is `/Game/Characters/Mannequins/Meshes/SK_Mannequin` with **343 bones**: Unreal's mannequin plus helpers. You do **not** have to build it. The tool writes all 343 and needs these from you:

- **needed**: `pelvis`, `head`, and left and right `upperarm`, `lowerarm`, `hand`, `thigh`, `calf`, `foot`, plus **at least one spine bone**. Without them the model is refused.
- **wanted**: `neck_01`, `clavicle`, `ball` and three joints per finger. Without them the model works but looks stiffer; without finger bones the hands do not close around tools.
- **filled in**: the tool places them; they carry no skin unless your model has the same names.

Positions are those of the default player's joints in its rest pose: centimetres, x = its left, y = forward, z = up, ground at 0. In Blender forward is -y, so there the sign of y is the other way round. Your joints may be elsewhere; the table shows where a joint belongs in the body. The right side mirrors the left (`_r`, x negative).

### Body

| Bone | Parent | Joint at x / y / z (cm) | From parent (cm) | In your model |
|---|---|---|---|---|
| `pelvis` | `root` | 0.0 / 2.3 / 95.9 | 95.9 | **needed**: hips |
| `spine_01` | `pelvis` | 0.0 / 2.0 / 99.6 | 3.7 | spine: lowest |
| `spine_02` | `spine_01` | 0.0 / 3.3 / 106.2 | 6.8 | spine |
| `spine_03` | `spine_02` | 0.0 / 4.3 / 113.4 | 7.2 | spine |
| `spine_04` | `spine_03` | 0.0 / 3.7 / 121.9 | 8.5 | spine |
| `spine_05` | `spine_04` | 0.0 / 0.5 / 141.1 | 19.4 | spine: chest, carries neck and shoulders. **At least one of the five is needed** |
| `neck_01` | `spine_05` | 0.0 / -1.6 / 152.8 | 11.9 | wanted: neck |
| `neck_02` | `neck_01` | 0.0 / -0.3 / 157.8 | 5.1 | filled in |
| `head` | `neck_02` | 0.0 / 0.7 / 162.6 | 4.9 | **needed**: head; also carries the view |

### Arm and leg (left)

| Bone | Parent | Joint at x / y / z (cm) | From parent (cm) | In your model |
|---|---|---|---|---|
| `clavicle_l` | `spine_05` | 1.4 / -1.7 / 146.3 | 5.8 | wanted: collar bone / shoulder |
| `upperarm_l` | `clavicle_l` | 19.0 / -2.6 / 143.6 | 17.8 | **needed**: upper arm, joint in the shoulder |
| `lowerarm_l` | `upperarm_l` | 35.0 / -1.9 / 120.9 | 27.8 | **needed**: forearm, joint in the elbow |
| `hand_l` | `lowerarm_l` | 47.8 / 15.7 / 104.5 | 27.3 | **needed**: hand, joint in the wrist |
| `thigh_l` | `pelvis` | 10.0 / 2.5 / 93.5 | 10.2 | **needed**: thigh, joint in the hip |
| `calf_l` | `thigh_l` | 12.3 / 2.6 / 50.3 | 43.3 | **needed**: shin, joint in the knee |
| `foot_l` | `calf_l` | 14.1 / -1.0 / 8.2 | 42.2 | **needed**: foot, joint in the ankle |
| `ball_l` | `foot_l` | 15.8 / 13.9 / 0.8 | 16.8 | wanted: toes, joint in the ball of the foot |

### Hand (left)

| Bone | Parent | Joint at x / y / z (cm) | From parent (cm) | In your model |
|---|---|---|---|---|
| `thumb_01_l` | `hand_l` | 46.2 / 18.5 / 103.0 | 3.5 | wanted: first joint |
| `thumb_02_l` | `thumb_01_l` | 45.2 / 22.2 / 100.9 | 4.4 | wanted: second joint |
| `thumb_03_l` | `thumb_02_l` | 45.0 / 24.2 / 98.6 | 3.1 | wanted: last joint |
| `index_metacarpal_l` | `hand_l` | 48.1 / 19.7 / 103.2 | 4.2 | filled in (inside the palm) |
| `index_01_l` | `index_metacarpal_l` | 50.5 / 23.7 / 99.7 | 5.9 | wanted: first joint |
| `index_02_l` | `index_01_l` | 51.0 / 25.9 / 96.3 | 4.1 | wanted: second joint |
| `index_03_l` | `index_02_l` | 50.8 / 26.9 / 93.9 | 2.6 | wanted: last joint |
| `middle_metacarpal_l` | `hand_l` | 49.7 / 18.1 / 102.9 | 3.5 | filled in (inside the palm) |
| `middle_01_l` | `middle_metacarpal_l` | 52.6 / 22.0 / 99.2 | 6.1 | wanted: first joint |
| `middle_02_l` | `middle_01_l` | 53.0 / 24.3 / 94.6 | 5.2 | wanted: second joint |
| `middle_03_l` | `middle_02_l` | 52.4 / 24.9 / 92.3 | 2.5 | wanted: last joint |
| `ring_metacarpal_l` | `hand_l` | 50.3 / 17.1 / 102.4 | 3.6 | filled in (inside the palm) |
| `ring_01_l` | `ring_metacarpal_l` | 53.7 / 19.8 / 98.7 | 5.6 | wanted: first joint |
| `ring_02_l` | `ring_01_l` | 54.5 / 21.7 / 94.2 | 5.0 | wanted: second joint |
| `ring_03_l` | `ring_02_l` | 54.2 / 22.2 / 92.0 | 2.3 | wanted: last joint |
| `pinky_metacarpal_l` | `hand_l` | 50.9 / 16.1 / 101.9 | 4.1 | filled in (inside the palm) |
| `pinky_01_l` | `pinky_metacarpal_l` | 53.5 / 17.6 / 98.0 | 5.0 | wanted: first joint |
| `pinky_02_l` | `pinky_01_l` | 54.5 / 18.8 / 94.5 | 3.8 | wanted: second joint |
| `pinky_03_l` | `pinky_02_l` | 54.4 / 19.2 / 92.5 | 2.0 | wanted: last joint |

### All the others

| Bones | What they are | What to do |
|---|---|---|
| `root` | the ground under the player | nothing |
| `scarf_front_01`, `scarf_front_02`, `scarf_back_01`, `scarf_back_02` | the ends of the scarf | nothing; only the default player's scarf uses them |
| `lowerarm_correctiveRoot_l/_r`, `lowerarm_in_l/_r`, `lowerarm_out_l/_r`, `wrist_outer_l/_r`, `upperarm_fwd_l`, `clavicle_out_l/_r`, `clavicle_scap_l`, `clavicle_pec_l/_r`, `ankle_bck_l/_r`, `ankle_fwd_l/_r`, `thigh_correctiveRoot_l/_r` | helpers that carry skin on the default player | may be weighted if you work on the game's rig, not needed |
| `lowerarm_twist_02_l/_r`, `lowerarm_twist_01_l/_r`, `lowerarm_fwd_l/_r`, `lowerarm_bck_l/_r`, `wrist_inner_l/_r`, `weapon_l/_r`, `upperarm_twist_01_l/_r`, `upperarm_twistCor_01_l/_r`, `upperarm_twist_02_l/_r`, `upperarm_tricep_l/_r`, `upperarm_bicep_l/_r`, `upperarm_twistCor_02_l/_r`, `upperarm_correctiveRoot_l/_r`, `upperarm_bck_l/_r`, `upperarm_in_l/_r`, `upperarm_out_l/_r`, `upperarm_fwd_r`, `clavicle_scap_r`, `spine_04_latissimus_l/_r`, `calf_twist_02_l/_r`, `calf_twistCor_02_l/_r`, `calf_twist_01_l/_r`, `calf_correctiveRoot_l/_r`, `calf_kneeBack_l/_r`, `calf_knee_l/_r`, `thigh_twist_01_l/_r`, `thigh_twistCor_01_l/_r`, `thigh_twist_02_l/_r`, `thigh_twistCor_02_l/_r`, `thigh_bck_l/_r`, `thigh_fwd_l/_r`, `thigh_out_l/_r`, `thigh_bck_lwr_l/_r`, `thigh_in_l/_r`, `thigh_fwd_lwr_l/_r` | helpers without skin on the default player | nothing |
| `ik_foot_root`, `ik_foot_l/_r`, `ik_hand_root`, `ik_hand_gun`, `ik_hand_l/_r`, `interaction`, `center_of_mass` | markers for the animations | nothing |
| 178 bones ending in `_end` or `_end_end` | left over from an export | nothing |

All 343 with parent, position and rotation: `python playermodel.py reference` writes `exports/PlayerReference/bones.csv`.

### How bones are matched

1. A model that uses the game's names (at least 40 of them) is taken as it is, helpers included.
2. Otherwise by name, for the families listed at the top; left and right as `Left`, `_l`, `.L`, `l` in front, 左 and so on. `python selftest.py` shows which are tested.
3. Spine bones by their order: the lowest becomes `spine_01`, the highest `spine_05`, the others go to the nearest height. A single one becomes `spine_03`.
4. What `"bones"` in `model.json` says comes before all of that.
5. Every other bone (hair, tail, skirt, twist, eyes, jaw) gives its skin to the nearest matched bone above it. Such parts are therefore stiff in the game.

## model.json

| Field | Meaning |
|---|---|
| `name` | Letters and digits. Never change it once it is installed. |
| `title`, `author`, `description` | Shown in the menu. |
| `model` | The model, in the same folder. |
| `height` | `"game"`: the head joint as high as the default player's, so that the view, ladders and seats fit (recommended). `"own"`: as the file says. A number: total height in cm. |
| `bones` | `{ "game bone": "bone of the model" }` for whatever was not matched or matched wrongly. `""` as the model's bone means: treat it as missing. |
| `eyes` | `"auto"`, or `[up, forward]` in cm from the head joint: the place of the view. The default player has `[13.1, 14]`. |
| `sockets` | Moves an attachment point: `{ "backSocket": { "bone": "spine_05", "location": [5.4, -35.8, 0], "rotation": [0, 18.3, -90] } }`. Rotation is pitch, yaw, roll in degrees; leave it out and it is 0, not the game's. All points are listed below. |
| `textures` | Largest texture: 512, 1024, 2048 (usual) or 4096. |
| `materials` | Settings per material of the model, by its name; see below. |
| `jiggle` | Breasts and buttocks that bounce; see [Jiggle](#jiggle). |

```json
"materials": {
  "Suit":  { "tint": "#8899aa" },
  "Visor": { "game": "/Game/Characters/PlayerCharacter/Materials/MI_Player_Character_LCD" },
  "Skin":  { "color": "skin.png", "normal": "skin_n.png", "orm": "skin_orm.png" },
  "Glass": { "hide": true }
}
```

| Setting | Meaning |
|---|---|
| `color`, `normal`, `orm` | Pictures in the model's folder instead of those in the file. Normal maps the Unreal way round (green down); ORM: red occlusion, green roughness, blue metal. |
| `tint` | Colours the material, `#rrggbb`. The preview does not show it. |
| `game` | A material of the game instead of one of our own. |
| `paint` | `Head`, `Torso`, `Arms`, `Legs` or `Scarf`: this material takes that part of the character paints. The paints' pictures are drawn for the default player's UV map, so this only makes sense for models that share it. Without it, paints leave the model alone. |
| `hide` | Leaves the material's parts out. |

## Jiggle

Breasts, buttocks and a penis can bounce or sway when the player walks, jumps, lands or turns (parts `breast_l`, `breast_r`, `butt_l`, `butt_r`, `penis`):

```json
"jiggle": {
  "breast_l": { "skin": { "Breast.L": 0.5, "Breast.L.001": 1 } },
  "breast_r": { "skin": { "Breast.R": 0.5, "Breast.R.001": 1 } },
  "butt_l":   { "skin": { "Butt_L": 3 }, "reach": 2.5 },
  "butt_r":   { "skin": { "Butt_R": 3 }, "reach": 2.5 }
}
```

| Setting | Meaning |
|---|---|
| `skin` | Bones of the model and how much of their weight bounces: 1 all of it, 0.5 half (soft at the base), 3 three times as much (for bones that hold only a little weight), never more than the point has. |
| `bounce` | How fast it swings, in Hz. Breasts 2.4, buttocks 3, penis 2. Lower is softer. |
| `damping` | How quickly it calms down: 0 never, 1 at once. Breasts 0.15, buttocks and penis 0.2. |
| `reach` | The farthest it moves from its place, in cm. Breasts 4, buttocks 3, penis 4. |

`new` and `preview` say when a model has bones that look like such parts. Every part takes its skin only from the game bone it rests on (the tool picks the one most of that skin is on and prints it), so without bouncing the model moves exactly as without jiggle. The preview shows it at rest; the bounce is seen only in the game.

How it works: the game's skeleton has no bones for this, so helpers that carry no skin on the default player (and so none on clothes made for it) take the parts: `spine_04_latissimus_l/_r` the breasts, `thigh_twistCor_01_l/_r` the buttocks, `thigh_twistCor_02_l` the penis. The mesh gets a post-process animation blueprint (`ABP_<Name>_Jiggle`, run by the engine after the game's own animation, on this mesh only): for each part a *Copy Bone* puts the helper exactly on the bone it rests on, then a *Spring Controller* lets it lag behind and spring back, by no more than `reach`. Steady walking does not move it, only changes of speed. Other mods that move these helpers will be overruled. The spring only shifts the part (it does not turn it), so a penis is best weighted from almost nothing at its base to all at the tip.

## Reading the preview

- **Rest, Stride**: feet flat on the ground? Knees bending forward? No tearing at hips and shoulders?
- **Tool, Rifle, Binoculars, Melee**: arms the way the default player holds them? Elbows and wrists twisted like a sweet wrapper mean a wrong bone, often a twist bone taken for the arm. Broad models put their hands through the chest; that cannot be changed here.
- **Seated**: buttocks and thighs in one piece?
- **From behind**: hair, bags and coats that stick through the body move with one bone only.
- **What you see of yourself**: the left picture must be empty. If the nose, hair or a helmet shows, raise the second number of `eyes` a little (up to about 22), or hide that material. The right one looks down.

The walking clips cannot be read outside the game, so *Stride* is made by hand; everything else is what the game's clips do to your model, without the extra corrections the game adds at run time (hands to tools, head to view).

## First test in the game

1. **Mods > Player Model**, choose it. It changes at once. "Look at yourself" shows it from the front.
2. Walk, run, jump, crouch, climb a ladder, swim, sit in a vehicle.
3. Hold a tool, a gun and something large. Attack with melee.
4. Look straight down and all the way up: nothing of the head may be in the picture.
5. Holstered things on hips and back: far from the body or inside it? Move them with `sockets`.
6. Save, load, and choose "Caretaker (the game's own)" to go back.

`UE4SS.log` in the game's `ue4ss` folder says `playermodel: Diver put on: ... bones (... before), view socket true`, with the same number twice (343 and the few the game adds itself). Anything else names the reason, and the menu shows it too.

## Attachment points

All belong to the game's skeleton and work with every player model. `headSocket` carries the first-person camera, and the game uses it to tell whether the head is under water; the tool writes it anew from `eyes`. Places are in the bone's own axes: on spine and head x is up and y forward; on the left hand x runs to the fingers, on the right hand away from them.

| Socket | On bone | Place on the bone (cm) |
|---|---|---|
| `foot_l_Socket` | `foot_l` | 0.0 / 0.0 / 0.0 |
| `foot_r_Socket` | `foot_r` | 0.0 / 0.0 / 0.0 |
| `hand_lSocket` | `hand_l` | 9.5 / -2.6 / -2.6 |
| `hand_mag_762` | `hand_l` | 11.4 / -2.7 / -11.1 |
| `hand_rSocket` | `hand_r` | -9.5 / 3.3 / -1.7 |
| `hand_rSocketBino` | `hand_r` | -13.1 / 12.2 / -1.3 |
| `hand_rSocketTele` | `hand_r` | -7.6 / 5.1 / -14.2 |
| `hand_rSocketTool` | `hand_r` | -6.8 / 2.8 / -4.2 |
| `WaterJetSocket` | `head` | 5.4 / 13.0 / -0.0 |
| `hatSocket` | `head` | 5.4 / 0.0 / 0.0 |
| `headSocket` | `head` | 13.1 / 14.0 / 0.0 |
| `HolsterAnchor_0` | `pelvis` | 3.2 / -10.6 / 19.1 |
| `HolsterAnchor_1` | `spine_01` | 5.8 / -7.3 / -17.8 |
| `HolsterAnchor_2` | `spine_01` | -0.0 / -13.6 / -0.0 |
| `HolsterAnchor_3` | `spine_01` | -0.0 / 14.1 / 0.0 |
| `powerSocket` | `spine_04` | -15.0 / -3.4 / -0.0 |
| `backSocket` | `spine_05` | 5.4 / -35.8 / -0.0 |
| `craftingFXSocket` | `spine_05` | 17.0 / 48.1 / -5.0 |
| `shoulderSocket` | `spine_05` | 11.3 / -1.4 / -16.7 |
| `stowSocket` | `spine_05` | 0.0 / -15.5 / 0.0 |
| `weapon_r_muzzle` | `weapon_r` | 45.0 / 0.0 / 25.0 |

## Material slots

Every player model begins with the game's eight slots, by name and number, even if nothing is drawn with them: the paints look for the slot names on the part tagged `Body`, and other mods may too. Your own materials follow from number 8.

| Number | Slot | Material of the default player | Part of a paint |
|---|---|---|---|
| 0 | `MI_Player_Character_Eyes1` | `/Game/Characters/PlayerCharacter/Materials/MI_Player_Character_Eyes1_Inst` | - |
| 1 | `MI_Player_Character_LCD` | `/Game/Characters/PlayerCharacter/Materials/MI_Player_Character_LCD` | - |
| 2 | `MI_Player_Character_Head` | `/Game/Characters/PlayerCharacter/Materials/MI_Player_Character_Head` | Head |
| 3 | `MI_Player_Character_Torso` | `/Game/Characters/PlayerCharacter/PlayerPaints/MI_Player_Character_Torso_Custom_Inst` | Torso |
| 4 | `MI_Player_Character_Arms` | `/Game/Characters/PlayerCharacter/Materials/MI_Player_Character_Arms` | Arms |
| 5 | `MI_Player_Character_Hands` | `/Game/Characters/PlayerCharacter/Materials/MI_Player_Character_Hands` | - |
| 6 | `MI_Player_Character_Legs` | `/Game/Characters/PlayerCharacter/Materials/MI_Player_Character_Legs` | Legs |
| 7 | `MI_Player_Character_Scarf` | `/Game/Characters/PlayerCharacter/PlayerPaints/M_CustomPaintScarf_Inst` | Scarf |

## Limits

- Humanoids only. The game's clips move the body.
- Hair, tails, coats and skirts are stiff; the scarf's cloth belongs to the default player. Only breasts, buttocks and a penis can bounce ([Jiggle](#jiggle)).
- No see-through materials, no glow of your own, no facial expressions.
- The body the game collides with stays the same size, whatever the model's.
- One level of detail; heavy models cost speed in the outside view.
- Clothes made for the default player do not fit models of another shape.
- The choice is one for all saves, and nothing of it is written into a save.

## If something is wrong

| What | Why, and what to do |
|---|---|
| `no counterpart found for: ...` | Fill in `bones`; the names are in the message. |
| `does not stand upright` | Rotate the model in Blender so that Z is up, apply the rotation, save. |
| `the toes point backwards` | Left and right are swapped, in the file or in `bones`. |
| Parts missing in the preview | They have no armature or belong to another one; the tool names them. |
| Spikes or parts staying behind | Points without weights, or weights on the wrong bone: fix them in Blender. |
| Grey, or without textures | The material has no Principled shader with pictures; name them under `materials`. |
| The menu says the model is not loaded | The pak was added while the game ran. Restart the game. |
| The menu says it is not on the game's skeleton | It was not made with this tool; see below. |
| Everything is grey or default in the game after an update | Build it again. |

## Without the tool

Whoever builds the mesh in Unreal by hand needs exactly this, or the running animation is thrown away or the model collapses:

1. Unreal 5.8, a skeletal mesh whose skeleton asset lies at `/Game/Characters/Mannequins/Meshes/SK_Mannequin`. A stand-in with the same path and bones is enough; it must not end up in your pak.
2. All 343 bones, same names, same parents, **same order** as in `bones.csv`. Clothes and other parts that follow the body are matched to it by the bones' place in the list.
3. The rest pose keeps the game's bone axes: every joint lies in the same direction from its parent, in the parent's axes, as in `bones.csv` (`local x/y/z`). **Only the length may differ**, except at `ball_l/_r`. The clips give each bone its rotation and take the length from the mesh.
4. Collision shapes: `/Game/Characters/Mechanical_Light_01_A/SKM_PlayerCharacter_PhysicsAsset`, again only as a stand-in.
5. The eight material slots above first, three UV channels, materials compiled for skeletal meshes. The tool's are instances of `/Game/Characters/PlayerCharacter/PlayerPaints/M_CustomPaintCharacter` (`MainTexture`, `Normal`, `ORM`, `BaseColor`, `ColorizationAmount`), whose textures must be virtual textures.
6. A pak of its own (`TLC..._P.pak/.utoc/.ucas`) with a chunk number no other mod uses.

Then add it from a mod: a file in `mods/PlayerModels/models/`, or from any mod that loads later in the alphabet than PlayerModels:

```lua
Menu.playerModels.add{ id = "Diver", name = "Diver", author = "...", text = "...", mesh = "/Game/TLC/PlayerModels/Diver/SK_Diver", picture = "full path" }
local m = Menu.playerModels.current()      -- the chosen model, or nil for the game's own
```

## How it works

- `extract.py` (Blender) reads the model in its rest pose: points, weights, joints, materials. `bones.py` finds the counterparts. `convert.py` does the fitting, `poses.py`, `render.py` and `rig.py` the preview, with the same arithmetic the game uses for its clips.
- **Fitting**: the game's skeleton stores for each bone where its length comes from when a clip plays; for the whole body that is the model (`AnimationScaled`), the direction always comes from the clip. So `convert.py` turns and stretches the game's rest pose bone by bone until it runs through your joints. A T-pose, long legs or a wide hip then need nothing further. The hips and the spine keep the game's own curve between your hips and neck.
- **Standing**: the soles are set as high as the default player's in the game's standing pose.
- `ue/PlayerTools` builds the mesh in Unreal with exactly these bones; `ue/scripts/import_player.py` adds textures and materials. The game's own assets are stand-ins and are left out of the pak.
- `verify.py` opens the finished pak and compares bones, rest pose, slots, size, weights and references with what was asked and with the game.
- `mods/PlayerModels/mod.lua` puts the mesh on the player's body component (`SetSkeletalMeshAsset`). With the same skeleton the running animation goes on.
- Tests: `python selftest.py` (a few seconds: the default player must come out as it went in, and a foreign rig must move like it) and `lua framework/tests/playermodels_test.lua framework/TLCFramework`.

**After a game update** run `python selftest.py`. If it passes, installed models should still fit; build them again if they turn grey. If it fails, the game's rig has changed, and it says where.

**To remove a model**: choose the game's own, close the game, delete `TLCPlayer_<Name>_P.*` in `framework/paks` and in the game's `Voyage/Content/Paks`, and `<Name>.lua` and `<Name>.png` in `mods/PlayerModels/models` in both places.
