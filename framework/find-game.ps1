# Finds the game: the folder this script is in (if it is inside the game), settings.json, or Steam's libraries.
param([string]$Game = '')
$exe = 'Voyage\Binaries\Win64\VoyageSteam-Win64-Shipping.exe'
if ($Game) { if (Test-Path (Join-Path $Game $exe)) { return $Game }; throw "Game not found at $Game" }
for ($d = $PSScriptRoot; $d; $d = Split-Path $d) { if (Test-Path (Join-Path $d $exe)) { return $d } }
$file = Join-Path $PSScriptRoot '..\settings.json'
if (Test-Path $file) { $g = (Get-Content $file -Raw | ConvertFrom-Json).game; if ($g) { if (Test-Path (Join-Path $g $exe)) { return $g }; throw "settings.json: game not found at $g" } }
$steam = (Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamPath
if ($steam -and (Test-Path "$steam\steamapps\libraryfolders.vdf")) {
    foreach ($m in [regex]::Matches((Get-Content "$steam\steamapps\libraryfolders.vdf" -Raw), '"path"\s+"([^"]+)"')) {
        $g = Join-Path ($m.Groups[1].Value -replace '\\\\', '\') 'steamapps\common\Voyage'
        if (Test-Path (Join-Path $g $exe)) { return $g }
    }
}
throw 'The Last Caretaker was not found. Run this again with -Game "<folder of the game>".'
