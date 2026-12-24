# Create two entry points into a single, already extracted comparison profile.
[CmdletBinding()]
param(
    [string]$Game = 'C:\Program Files (x86)\Steam\steamapps\common\Crusader Kings III\game'
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$descriptor = Get-Content -LiteralPath (Join-Path $root 'src/mod/descriptor.mod') -Raw
if ($descriptor -notmatch '(?m)^version="(\d+\.\d+\.\d+)"') { throw 'Missing mod version' }
$version = $Matches[1]
$folder = (Resolve-Path -LiteralPath (Join-Path $root 'releases/Compare')).Path
$profile = (Resolve-Path -LiteralPath (Join-Path $folder "Profiles/$version")).Path
$gamePath = (Resolve-Path -LiteralPath $Game).Path
$bin = Join-Path (Split-Path -Parent $gamePath) 'binaries'
$exe = (Resolve-Path -LiteralPath (Join-Path $bin 'ck3.exe')).Path
$settings = Get-Content -LiteralPath (Join-Path $profile 'dlc_load.json') -Raw | ConvertFrom-Json
if ($settings.enabled_mods.Count -ne 1 -or $settings.enabled_mods[0] -ne "mod/20th_Century_Wars_$version.mod") {
    throw 'Expected a single enabled mod matching this release'
}
$common = '-userdir="' + $profile + '" -gdpr-compliant'
$starts = [ordered]@{
    "$version - Choose a Character.lnk" = $common
    "$version - Stanley Baldwin 1929.lnk" = $common + ' -skip -bookmark=bm_w20c_1929_europe_09 -play=c_nf_w20c_1929_173 -random_seed=12345'
}
$wsh = New-Object -ComObject WScript.Shell
foreach ($name in $starts.Keys) {
    $path = Join-Path $folder $name
    if (!(Test-Path -LiteralPath $path)) {
        $link = $wsh.CreateShortcut($path)
        $link.TargetPath = $exe
        $link.WorkingDirectory = $bin
        $link.Arguments = $starts[$name]
        $link.IconLocation = "$exe,0"
        $link.WindowStyle = 1
        $link.Description = if ($starts[$name] -eq $common) {
            "The Wars of the 20th Century $version | Main menu | Select New Game or load a save"
        } else {
            "The Wars of the 20th Century $version | Fresh 1929 start | Open Westminster at the bottom of the map and choose Laws"
        }
        $link.Save()
    }
    $check = $wsh.CreateShortcut($path)
    if ($check.TargetPath -ne $exe -or $check.Arguments -ne $starts[$name] -or $check.WorkingDirectory -ne $bin) {
        throw "Unexpected shortcut settings in $path"
    }
    Write-Output "Verified $name"
}
