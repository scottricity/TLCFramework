# Removes what install.ps1 added: UE4SS with everything in its Mods folder, and all TLC*_P.* paks. Close the game first.
param([string]$Game = '')
$ErrorActionPreference = 'Stop'
$Game = & "$PSScriptRoot\find-game.ps1" $Game
$bin = Join-Path $Game 'Voyage\Binaries\Win64'
if (-not (Test-Path "$bin\ue4ss\TLCFramework.installed")) { throw 'Not installed by install.ps1; nothing removed.' }
if (Get-Process 'VoyageSteam-Win64-Shipping' -ErrorAction SilentlyContinue) { throw 'Close the game first.' }
Remove-Item "$bin\dwmapi.dll"
Remove-Item "$bin\ue4ss" -Recurse
Remove-Item (Join-Path $Game 'Voyage\Content\Paks\TLC*_P.*')
Write-Output 'Removed UE4SS and TLCFramework.'
