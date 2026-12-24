# Copies UE4SS and TLCFramework into the game folder. Adds files only; no game file is changed.
param(
    [string]$Game  = '',
    [string]$Ue4ss = (Join-Path $PSScriptRoot '..\tools\ue4ss')
)
$ErrorActionPreference = 'Stop'
$Game = & "$PSScriptRoot\find-game.ps1" $Game
$bin = Join-Path $Game 'Voyage\Binaries\Win64'
if (-not (Test-Path "$bin\VoyageSteam-Win64-Shipping.exe")) { throw "Game not found at $bin" }
if (-not (Test-Path "$Ue4ss\dwmapi.dll")) { throw "UE4SS is not unpacked at $Ue4ss. Get UE4SS_v4.0.0.zip from https://github.com/UE4SS-RE/RE-UE4SS/releases/tag/v4.0.0" }
$marker = "$bin\ue4ss\TLCFramework.installed"
$proxy = "$bin\dwmapi.dll"
if (-not (Test-Path $marker)) {
    if ((Test-Path $proxy) -or (Test-Path "$bin\ue4ss")) { throw 'Another mod loader is already installed; not overwriting it.' }
    Copy-Item "$Ue4ss\*" $bin -Recurse
    # UE4SS's bundled console/cheat/blueprint mods are not needed; turn them on here if you want them.
    $list = "$bin\ue4ss\Mods\mods.txt"
    $m = (Get-Content $list -Raw) -replace '(?m)^(?!Keybinds)(\w+)\s*:\s*1', '$1 : 0'
    [IO.File]::WriteAllText($list, $m)
    New-Item -ItemType File $marker | Out-Null
}
$ini = "$bin\ue4ss\UE4SS-settings.ini"
$t = Get-Content $ini -Raw
# Hot reload is Ctrl+End, because the default Ctrl+R is easy to hit while playing.
$want = @{ MajorVersion = 5; MinorVersion = 8; GuiConsoleEnabled = 0; GuiConsoleVisible = 0; EnableHotReloadSystem = 1; HotReloadKey = 'END' }
foreach ($k in $want.Keys) { $t = $t -replace "(?m)^$k\s*=[^\r\n]*", "$k = $($want[$k])" }
[IO.File]::WriteAllText($ini, $t)
$mod = "$bin\ue4ss\Mods\TLCFramework"
New-Item -ItemType Directory -Force $mod | Out-Null
# Replace the framework's own scripts; everything in mods\ that is not in this source folder is left alone.
if (Test-Path "$mod\Scripts") { Remove-Item "$mod\Scripts" -Recurse }
# Never settings.lua: it holds the player's own choices (and the 18+ answer) in the game, and a test run can leave one in the source folder.
Get-ChildItem "$PSScriptRoot\TLCFramework" -Exclude 'settings.lua' | Copy-Item -Destination $mod -Recurse -Force
# Models, items and animation clips of the mods. New files next to the game's own; the game reads them only while starting.
$paks = Join-Path $Game 'Voyage\Content\Paks'
foreach ($f in Get-ChildItem "$PSScriptRoot\paks\TLC*_P.*") {
    $to = Join-Path $paks $f.Name
    if ((Test-Path $to) -and (Get-FileHash $to).Hash -eq (Get-FileHash $f.FullName).Hash) { continue }
    try { Copy-Item $f.FullName $to -Force; Write-Output "Added $($f.Name): restart the game to load it." }
    catch { Write-Warning "$($f.Name) is in use. Close the game and run this again." }
}
# Modded items: puts every mod's items.json in the game's item catalogue. See ITEMS.md.
& "$PSScriptRoot\sync-items.ps1" -Game $Game
Write-Output "Installed. Restart the game (or Ctrl+End if it is already running this version), then press the menu key (F10). Log: $bin\ue4ss\UE4SS.log"
