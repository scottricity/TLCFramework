"""Where a picture goes on each painted part. Measured from the game's own models (third set of texture coordinates, 0..1, y down); pixels are square on
the model everywhere, so nothing needs stretching.

  size      width and height of the texture
  material  the game's material that is copied, and what is changed in it; opaque / clear: textures copied when the paint has no / has see-through places
  areas     (x0, y0, x1, y1, flip, turn): pieces that each show the whole picture in mode "cover". flip: mirrored on the model; turn: quarter turns clockwise
  spots     (x, y, width, flip, turn): places for a badge in mode "emblem"
  cm        centimetres across the whole texture;  tile: centimetres of one repeat in mode "tile"
"""
BC = 'AssetSets/Channel37/Large_Boat_Carpe/Large_Boat/BoatCustomization/'; PP = 'Characters/PlayerCharacter/PlayerPaints/'
PLAIN = dict(Scale=1, XOffset=0, YOffset=0, Rotation=0, ColorizationAmount=1)
def by_paint(name, part): return (name, part)                               # the material that this paint of the game uses there
PARTS = {
 'Boat/Hull': dict(size=(8192, 2048), material=by_paint('DA_Paint_France', 'Boat/Hull'), set=dict(ColorizationAmount=1), opaque='BoatDecoration_France', clear='BoatDecoration_electric', cm=4540, tile=600,
    areas=[(0, .083, 1, .52, 0, 0), (0, .53, 1, .966, 0, 0)], spots=[(.17, .28, .07, 0, 0), (.83, .73, .07, 0, 0)]),
 'Boat/Tower': dict(size=(2048, 1024), material=by_paint('DA_Paint_Catalonia', 'Boat/Tower'), set=dict(ColorizationAmount=1), opaque='BoatDecoration_cockpit_France', clear='BoatDecoration_cockpit_electric', cm=1645, tile=300,
    areas=[(.039, 0, .483, .5, 0, 0), (.512, 0, .955, .5, 1, 0), (.035, .505, .497, 1, 1, 0), (.513, .505, .958, 1, 0, 0)], spots=[(.26, .11, .09, 0, 0), (.885, .22, .12, 1, 0), (.265, .585, .07, 1, 0), (.735, .585, .07, 0, 0)]),
 'Boat/Flag': dict(size=(1024, 512), material=by_paint('DA_Paint_France', 'Boat/Flag'), set={}, opaque='BoatFlag_France', cm=200, tile=80, areas=[(0, 0, 1, 1, 0, 0)], spots=[(.5, .5, .4, 0, 0)]),
 'Boat/Deck': dict(size=(2048, 2048), material=by_paint('DA_Paint_FutureNow', 'Boat/Deck'), set=dict(ColorizationAmount=1, XOffset=-.55, YOffset=0, PaintAlpha=.75), clear='BoatDeck_France', cm=1546, tile=400,
    tiled=by_paint('DA_Paint_Xmas', 'Boat/Deck'), tiled_set=dict(ColorizationAmount=1, XOffset=0, YOffset=0, PaintAlpha=.75),       # its shader repeats the picture over the whole deck
    areas=[(0, .03, 1, .97, 0, 1)], spots=[(.45, .5, .32, 0, 1)]),
 'Character/Head': dict(size=(2048, 2048), material=by_paint('DA_Paint_Undersea', 'Character/Head'), set=PLAIN, opaque='Head_DinoNite', clear='T_Head_Skull', cm=83, tile=30,
    areas=[(.27, .13, .755, .91, 0, 0)], spots=[(.513, .575, .12, 0, 0), (.513, .27, .16, 0, 2)]),
 'Character/Torso': dict(size=(2048, 2048), material=by_paint('DA_Paint_Octopus2', 'Character/Torso'), set=PLAIN, opaque='Head_DinoNite', clear='T_Head_Skull', cm=145, tile=30,
    areas=[(.49, .6, .94, .98, 0, 0), (.47, .02, .88, .66, 0, 0), (.1, .015, .445, .67, 0, 0)], spots=[(.676, .25, .11, 0, 0), (.272, .23, .15, 0, 0)]),                 # front, back
 'Character/Arms': dict(size=(2048, 2048), material=by_paint('DA_Paint_ComicMonster', 'Character/Arms'), set=PLAIN, opaque='Head_DinoNite', clear='T_Head_Skull', cm=86, tile=30,
    areas=[(.02, .09, .5, .875, 0, 0), (.508, .09, .99, .875, 1, 0)], spots=[(.31, .25, .13, 0, 0), (.796, .25, .13, 1, 0)]),
 'Character/Legs': dict(size=(2048, 2048), material=by_paint('DA_Paint_ComicMonster', 'Character/Legs'), set=PLAIN, opaque='Head_DinoNite', clear='T_Head_Skull', cm=149, tile=30,
    areas=[(.06, .025, .492, .985, 0, 0), (.494, .025, .985, .985, 1, 0)], spots=[(.275, .12, .08, 0, 0), (.71, .115, .08, 1, 0)]),
 'Character/Scarf': dict(size=(1024, 1024), material=by_paint('DA_Paint_Octopus2', 'Character/Scarf'), set=PLAIN, opaque='Scarf_Electric', clear='Scarf_reddragon', cm=90, tile=25, repeat=True,
    areas=[(0, 0, .25, 1, 0, 0), (.25, 0, .5, 1, 0, 0), (.5, 0, .75, 1, 0, 0), (.75, 0, 1, 1, 0, 0)], spots=[]),
 'Weapon_Bolt/Receiver': dict(size=(4096, 1024), material=by_paint('DA_Paint_Dragon', 'Weapon_Bolt/Receiver'), set=dict(PLAIN, BaseColorAmount=1), opaque='Rifle_Electric', clear='Rifle_Skull', cm=129, tile=20,
    areas=[(0, .08, .945, .92, 0, 0)], spots=[(.09, .37, .04, 0, 0), (.475, .47, .035, 0, 0)]),
 'Weapon_Bolt_50cal/Receiver': dict(size=(4096, 1024), material=by_paint('DA_Paint_France', 'Weapon_Bolt_50cal/Receiver'), set=dict(PLAIN, BaseColorAmount=1), opaque='Sniper_Electric', clear='Sniper_sKULL', cm=129, tile=20,
    areas=[(0, .09, .83, .93, 0, 0)], spots=[(.05, .45, .035, 0, 0), (.42, .4, .04, 0, 0)]),
 'Weapon_BoltPistol/Receiver': dict(size=(4096, 1024), material=by_paint('DA_Paint_Octopus2', 'Weapon_BoltPistol/Receiver'), set=dict(PLAIN, BaseColorAmount=1), same='Weapon_Bolt/Receiver', cm=129, tile=20, areas=[], spots=[]),
 'Felis/Felis': dict(size=(2048, 2048), material=by_paint('DA_Paint_Skull2', 'Felis/Felis'), set=dict(PLAIN, BaseColorAmount=1), opaque='Head_DinoNite', clear='T_Head_Skull', cm=520, tile=130,
    areas=[(.4, .56, 1, 1, 0, 0), (.05, .01, .61, .74, 0, 0)], spots=[(.335, .37, .2, 0, 0)]),
 'Bucket': dict(size=(1024, 256), material=by_paint('DA_Paint_Canada', 'Bucket'), set={}, opaque='Paint_France', cm=70, tile=18, areas=[(0, 0, 1, 1, 0, 0)], spots=[(.56, .5, .19, 0, 0)]),
}
