# Tells the game about modded items.
#
# The game looks its items up in a catalogue that the engine fills while starting: first from the game's own AssetRegistry.bin, then from an
# AssetRegistry.bin in the folder of every enabled plugin, if a mounted pak holds one (FAssetRegistryImpl::LoadPremadeAssetRegistry). No
# plugin of the game brings such a file, so this script makes one for a plugin the game ships, listing every item that a mod declares in
# its items.json, and packs it as TLCItems_P.pak. Nothing of the game is changed. Items in the catalogue are found by name like the game's
# own: in saves, crafting queues, inventories and loot.
#
# The engine ignores a .pak without a .utoc beside it, so an empty container (paks\TLCItems_P.utoc and .ucas) goes with it.
#
# Run by install.ps1. Run it again after adding or removing a mod with items, with the game closed.
#   -Mods  folder with the mods, -Out  the pak to write, -Plugin  which plugin's folder to use (must be enabled in the game)
param(
    [string]$Game   = '',
    [string]$Mods   = '',
    [string]$Out    = '',
    [string]$Plugin = 'Engine/Plugins/2D/Paper2D'
)
$ErrorActionPreference = 'Stop'
if (-not $Mods -or -not $Out) { $Game = & "$PSScriptRoot\find-game.ps1" $Game }
if (-not $Mods) { $Mods = Join-Path $Game 'Voyage\Binaries\Win64\ue4ss\Mods\TLCFramework\mods' }
if (-not $Out) { $Out = Join-Path $Game 'Voyage\Content\Paks\TLCItems_P.pak' }
$ascii = [Text.Encoding]::ASCII
# Which list of the catalogue a class goes to, and a folder that list is filled from (tools/items/catalogue-folders.txt, read from the
# running game). Only the folder noted in the catalogue matters; the item itself can be anywhere under /Game.
$kinds = @{
    VoyageItem = 'Item', 'Items'; VoyageItemAmmo = 'Item', 'Ammo'; VoyagePaintItem = 'Item', 'Items'
    VoyageItemPart = 'Part', 'Parts'; VoyageItemMaterial = 'Material', 'Materials'; VoyageItemCable = 'Cable', 'Cable'
    VoyageItemEquipment = 'Equipment', 'Equipment'; VoyageItemHandEquipment = 'Equipment', 'Equipment'
    VoyageItemBallisticEquipment = 'Equipment', 'Equipment'; VoyageItemMeleeWeapon = 'Equipment', 'Equipment'
    VoyageItemConsumable = 'Consumable', 'Consumables'; VoyageCartridgeItem = 'Cartridge', 'Cartridges'
    VoyageItemWeaponAttachment = 'WeaponAttachment', 'Attachments'; VoyageItemWeaponMagazine = 'WeaponAttachment', 'Attachments'
    VoyageItemCassetteAttachment = 'WeaponAttachment', 'Attachments'; VoyageItemMacro = 'Macro', 'Macros'
}

# --- what the mods declare -------------------------------------------------------------------------------------------------------------
$items = New-Object Collections.ArrayList; $seen = @{}
foreach ($file in Get-ChildItem (Join-Path $Mods '*\items.json') -ErrorAction SilentlyContinue | Sort-Object FullName) {
    $mod = $file.Directory.Name
    try { $doc = [IO.File]::ReadAllText($file.FullName) | ConvertFrom-Json } catch { throw "$mod\items.json is not valid JSON: $($_.Exception.Message)" }
    foreach ($i in @($doc.items)) {
        if ($i.asset -notmatch '^/Game/([\w\-]+/)+[\w\-]+$') { throw "$mod\items.json: '$($i.asset)' is not a path like /Game/MyMod/DA_MyItem" }
        if ($i.class -notmatch '^\w+$') { throw "$mod\items.json: $($i.asset) needs a class, for example VoyageItem" }
        $name = $i.asset.Split('/')[-1]
        if ($seen[$name.ToLower()]) { throw "Two items are called ${name}: $($seen[$name.ToLower()]) and $mod. The game finds items by name, so names must be unique." }
        $seen[$name.ToLower()] = $mod
        $kind = $kinds[[string]$i.class]
        if (-not $kind) { throw "$mod\items.json: items of class $($i.class) are not supported" }
        $type, $folder = $kind
        if ($i.type) {                                                                   # some items name their list themselves
            $type = [string]$i.type; $folder = ($kinds.Values | Where-Object { $_[0] -eq $type } | Select-Object -First 1 | ForEach-Object { $_[1] })
            if (-not $folder) { throw "$mod\items.json: $($i.asset): the list '$type' is not known" }
            if ($type -eq 'Item') { $folder = 'Items' }
        }
        [void]$items.Add([pscustomobject]@{ Package = $i.asset; Name = $name; Folder = "/Game/Data/Assets/$folder"; Class = $i.class; Type = $type })
    }
}
if (-not $items.Count) {
    foreach ($e in 'pak', 'utoc', 'ucas') { $f = [IO.Path]::ChangeExtension($Out, $e); if (Test-Path $f) { try { Remove-Item $f } catch { Write-Warning "$(Split-Path $f -Leaf) is in use. Close the game and run this again." } } }
    Write-Output 'No mod declares items; no catalogue is needed.'; return
}
$items = @($items | Sort-Object Package)

# --- AssetRegistry.bin (format 24, UE 5.8) ------------------------------------------------------------------------------------------------
function New-Writer { $s = New-Object IO.MemoryStream; $w = New-Object IO.BinaryWriter($s); return , $w }
function Align($w) { while ($w.BaseStream.Position % 16) { $w.Write([byte]0) } }
$names = New-Object Collections.ArrayList; $index = New-Object 'Collections.Generic.Dictionary[string,int]'
# Engine names keep a trailing _<number> apart ("Crate_2" is "Crate" with number 3), unless it has leading zeros.
function Write-Name($w, [string]$text) {
    $number = -1
    if ($text -cmatch '^(.+)_(0|[1-9]\d{0,8})$') { $text = $Matches[1]; $number = [int]$Matches[2] + 1 }
    if (-not $index.ContainsKey($text)) { $index[$text] = $names.Count; [void]$names.Add($text) }
    if ($number -lt 0) { $w.Write([uint32]$index[$text]) } else { $w.Write([uint32]([int64]$index[$text] + 2147483648)); $w.Write([uint32]$number) }
}
$body = New-Writer; $tags = New-Object Collections.ArrayList   # values of the two tags of every item
$body.Write([int]$items.Count)
foreach ($i in $items) {
    Write-Name $body $i.Folder; Write-Name $body '/Script/Voyage'; Write-Name $body $i.Class; Write-Name $body $i.Package; Write-Name $body $i.Name
    $body.Write([uint32]$tags.Count); $body.Write([uint32](2147483648 + 2))            # two tags, starting here; top bit: keys without numbers
    [void]$tags.Add($i.Name); [void]$tags.Add($i.Type)
    $body.Write([int]0); $body.Write([int]0)                                            # no bundles, no chunk ids
    $body.Write([uint32]2147483648)                                                     # PKG_FilterEditorOnly, as on every cooked asset
}
$body.Write([int64]4); $body.Write([int]0); $body.Write([int]0)                         # no dependencies, no package data

$store = New-Writer
$offsets = @(); $chars = New-Object IO.MemoryStream
foreach ($t in $tags) { $offsets += [uint32]$chars.Length; $b = $ascii.GetBytes($t + "`0"); $chars.Write($b, 0, $b.Length) }
$store.Write([uint32]0x12345679)
foreach ($n in 0, 0, 0, 0, 0, $tags.Count, 0, [int]$chars.Length, 0, $tags.Count, 0) { $store.Write([int]$n) }
$store.Write([int]0); Align $store                                                      # localised texts: none
foreach ($v in 1..4) { Align $store }                                                   # plain names, names, export paths: none
Align $store; foreach ($o in $offsets) { $store.Write($o) }
Align $store; Align $store; $store.Write($chars.ToArray()); Align $store
Align $store; for ($k = 0; $k -lt $tags.Count; $k++) {
    Write-Name $store $(if ($k % 2) { 'PrimaryAssetType' } else { 'PrimaryAssetName' }); $store.Write([uint32](0 + ($k -shl 3)))   # 0: plain text value
}
Align $store; $store.Write([uint32]2271560481)

$reg = New-Writer
$reg.Write([byte[]](0xe7, 0x9e, 0x7f, 0x71, 0x3a, 0x49, 0xb0, 0xe9, 0x32, 0x91, 0xb3, 0x88, 0x07, 0x81, 0x38, 0x1b)); $reg.Write([int]24); $reg.Write([int]1)
$bytes = 0; foreach ($n in $names) { $bytes += $n.Length }
$reg.Write([uint32]$names.Count); $reg.Write([uint32]$bytes); $reg.Write([uint64]0)     # hash version 0: the engine works the hashes out itself
foreach ($n in $names) { $reg.Write([uint64]0) }
foreach ($n in $names) { $reg.Write([byte]($n.Length -shr 8)); $reg.Write([byte]($n.Length -band 255)) }
foreach ($n in $names) { $reg.Write($ascii.GetBytes($n)) }
Align $reg; $reg.Write($store.BaseStream.ToArray()); $reg.Write($body.BaseStream.ToArray())
$data = $reg.BaseStream.ToArray()

# --- the pak (version 8: the last one with a plain list of files, which the engine still reads) ---------------------------------------------
$sha = [Security.Cryptography.SHA1]::Create(); $hash = $sha.ComputeHash($data)
function Write-Text($w, [string]$t) { $w.Write([int]($t.Length + 1)); $w.Write($ascii.GetBytes($t + "`0")) }
function Write-Entry($w) { $w.Write([int64]0); $w.Write([int64]$data.Length); $w.Write([int64]$data.Length); $w.Write([uint32]0); $w.Write($hash); $w.Write([byte]0); $w.Write([uint32]0) }
$list = New-Writer; Write-Text $list "../../../$Plugin/"; $list.Write([int]1); Write-Text $list 'AssetRegistry.bin'; Write-Entry $list
$listBytes = $list.BaseStream.ToArray()
$pak = New-Writer; Write-Entry $pak; $pak.Write($data); $at = $pak.BaseStream.Position; $pak.Write($listBytes)
$pak.Write((New-Object byte[] 16)); $pak.Write([byte]0); $pak.Write([uint32]0x5A6F12E1); $pak.Write([int]8); $pak.Write([int64]$at); $pak.Write([int64]$listBytes.Length)
$pak.Write($sha.ComputeHash($listBytes)); $pak.Write((New-Object byte[] 160))
$new = $pak.BaseStream.ToArray()

$same = (Test-Path $Out) -and [Convert]::ToBase64String([IO.File]::ReadAllBytes($Out)) -eq [Convert]::ToBase64String($new)
foreach ($e in 'utoc', 'ucas') {
    $f = [IO.Path]::ChangeExtension($Out, $e)
    if (-not (Test-Path $f)) { Copy-Item (Join-Path $PSScriptRoot "paks\TLCItems_P.$e") $f }
}
if (-not $same) {
    try { [IO.File]::WriteAllBytes($Out, $new) } catch { Write-Warning "$(Split-Path $Out -Leaf) is in use. Close the game and run this again."; return }
}
Write-Output "Catalogue: $($items.Count) modded items$(if (-not $same) { '; restart the game to use it' })."
