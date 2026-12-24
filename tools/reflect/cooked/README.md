Reads the game's cooked assets offline. Unpack them first into `x/` here: `python ../unpack.py <oo2core dll> <pakchunk0 utoc> x <regex>`.

- `da.py <path under Content>...` prints every stored value of data assets; `bp.py` the same for blueprints (defaults and components).
- `clip.py <path under Animations>...` decodes animation clips (`acl/dec.exe`, built by `acl/b.bat`); `load()` and `fk()` give bone poses.
- `structs.txt` is the output of `../structs.py` for the weapon structs; add names there when a struct is unknown.
- `kismet.py <path under Content> [function regex]` prints a blueprint's code (functions, event graph) as statements. The way to learn what a blueprint of the game really does.
