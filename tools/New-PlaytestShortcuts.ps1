# Create a picker, a Baldwin start and a separate folder of Westminster starts.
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
    "$version - Stanley Baldwin 1929.lnk" = $common + ' -skip -bookmark=bm_w20c_1929_westminster -play=c_nf_w20c_1929_173 -random_seed=12345'
}
# Source the family keys from the same ordered title filters as Westminster.
$seats = @(Import-Csv -LiteralPath (Join-Path $root 'data/westminster_1929.csv') -Encoding UTF8)
$rules = Get-Content -LiteralPath (Join-Path $root 'src/mod/common/scripted_triggers/w20c_constitution.txt') -Raw
$titles = [regex]::Matches($rules, '(?m)^\s*has_title\s*=\s*title:(c_nf_\w+)')
if ($titles.Count -ne 40 -or $seats.Count -ne 40) { throw 'Expected the 40 Westminster families' }
$bench = "$version - Parliament"
$null = New-Item -ItemType Directory -Path (Join-Path $folder $bench) -Force
for ($i = 0; $i -lt $seats.Count; $i++) {
    $row = $seats[$i]
    $key = $titles[$i].Groups[1].Value
    if ($row.seat -ne ('{0:00}' -f ($i + 1)) -or $row.name.IndexOfAny([IO.Path]::GetInvalidFileNameChars()) -ge 0) {
        throw "Unexpected Westminster roster entry at $i"
    }
    $filename = "$($row.seat) - $($row.name) ($($row.group)).lnk"
    $starts[(Join-Path $bench $filename)] = $common + " -skip -bookmark=bm_w20c_1929_westminster -play=$key -random_seed=12345"
}
# The seven incoming families have careers in January but no vote until the poll.
$returnedFolder = "$version - Election"
$incoming = @(Import-Csv -LiteralPath (Join-Path $root 'data/westminster_return_1929.csv') -Encoding UTF8)
$slots = @('10','11','12','16','17','20','21')
if ($incoming.Count -ne $slots.Count) { throw "Expected seven incoming families" }
$null = New-Item -ItemType Directory -Path (Join-Path $folder $returnedFolder) -Force
for ($i = 0; $i -lt $incoming.Count; $i++) {
    $row = $incoming[$i]
    $key = "c_nf_w20c_return_$($slots[$i])"
    if ($row.seat -ne $slots[$i] -or $row.character_id -ne "13000292$($slots[$i])" -or
        $row.name.IndexOfAny([IO.Path]::GetInvalidFileNameChars()) -ge 0 -or !$rules.Contains("title:$key")) {
        throw "Unexpected returning family at $i"
    }
    $filename = "$($row.seat) - $($row.name) (Labour).lnk"
    $starts[(Join-Path $returnedFolder $filename)] = $common + " -skip -bookmark=bm_w20c_1929_westminster -play=$key -random_seed=12345"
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
            "The Wars of the 20th Century $version | Fresh 1929 start | Open Westminster at the bottom of the map to meet the Cabinet and Parliament"
        }
        $link.Save()
    }
    $check = $wsh.CreateShortcut($path)
    if ($check.TargetPath -ne $exe -or $check.Arguments -ne $starts[$name] -or $check.WorkingDirectory -ne $bin) {
        throw "Unexpected shortcut settings in $path"
    }
    Write-Output "Verified $name"
}
