# Asset exporter

Reads models and textures straight from the game's archive (never writes to the game) and saves them in `exports/<name>/`.

    python export.py find repair tool        list models, textures and materials by words in their path
    python export.py SK_Repair_Tool          export by name or path; several at once are fine
        --lod N   --out FOLDER   --no-textures

- `<name>.glb`: open in Blender (File > Import > glTF). Real size, textures applied, bones and weights for `SK_` models.
- `textures/*.png`: as the game has them; normal maps are the Unreal way round (green down), ORM = occlusion, roughness, metallic.
- `info.json`: size, material slots, bones, attachment points (sockets), in Unreal units and axes.

Limits: most `SM_` models are stored in full only as Nanite data, which is not read; you get the simplified version and a warning with the real
triangle count. Models with cloth (flags) do not decode. Materials are rebuilt from texture names; shader effects (snow, dirt layers) are not.

`archive.py` archive and packages, `mesh.py` geometry, `texture.py` images, `export.py` glTF and command line. It uses `../reflect/cooked/` for names and properties,
and the Oodle DLL that `../tlcpaths.py` finds.
