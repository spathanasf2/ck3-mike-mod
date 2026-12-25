"""Install the newest release into the one play profile and give it one shortcut.

    python -m tools.play
    python -m tools.play --prune    after the push: drop the older packages

The shortcut opens CK3 at its main menu, where the player picks the year and the
character. Saved games, settings and the outliner stay from version to version.
"""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import zipfile

from .validate import ROOT, SOURCE, version

GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Crusader Kings III\game")
FOLDER = ROOT / "releases"
PROFILE = FOLDER / "Profile"
SHORTCUT = FOLDER / "20th Century Wars.lnk"
LINK = """$ErrorActionPreference = 'Stop'
$s = (New-Object -ComObject WScript.Shell).CreateShortcut('{shortcut}')
$s.TargetPath = '{exe}'
$s.Arguments = '{arguments}'
$s.WorkingDirectory = '{folder}'
$s.IconLocation = '{exe},0'
$s.Description = 'The Wars of the 20th Century {release}'
$s.Save()
$t = (New-Object -ComObject WScript.Shell).CreateShortcut('{shortcut}')
if ($t.TargetPath -ne '{exe}' -or $t.Arguments -ne '{arguments}') {{ throw 'The shortcut was not saved as asked' }}
"""


def arguments(profile):
    """No bookmark and no character, so CK3 stops at the main menu."""
    return f'-userdir="{profile}" -gdpr-compliant'


def playing(profile):
    """Is somebody in this profile right now?"""
    query = "Get-CimInstance Win32_Process -Filter \"Name='ck3.exe'\" | ForEach-Object { $_.CommandLine }"
    lines = subprocess.run(["powershell", "-NoProfile", "-Command", query], capture_output=True, text=True).stdout
    return str(profile).lower() in lines.lower()


def install(archive, profile, release):
    """Put this release in place of the last one. Nothing but the mod itself is replaced."""
    name = f"20th_Century_Wars_{release}"
    mods = profile / "mod"
    fresh = profile / "mod.new"
    if fresh.exists():
        shutil.rmtree(fresh)
    with zipfile.ZipFile(archive) as z:
        if z.testzip():
            raise ValueError(f"{archive.name} is damaged")
        for item in z.namelist():
            if item.startswith("mod/") and not item.endswith("/"):
                target = fresh / item[4:]
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(z.read(item))
    if not (fresh / f"{name}.mod").is_file() or not (fresh / name / "descriptor.mod").is_file():
        raise ValueError(f"{archive.name} does not hold {name}")
    if mods.exists():
        strange = [p.name for p in mods.iterdir() if not re.fullmatch(r"20th_Century_Wars_[\d.]+(\.mod)?", p.name)]
        if strange:
            raise ValueError(f"Other mods are in the play profile, look at them first: {strange}")
        shutil.rmtree(mods)
    fresh.rename(mods)
    (profile / "dlc_load.json").write_text(json.dumps({"disabled_dlcs": [], "enabled_mods": [f"mod/{name}.mod"]}), encoding="utf-8")


def shortcut(release, game=GAME):
    exe = game.parent / "binaries/ck3.exe"
    if not exe.is_file():
        raise ValueError(f"CK3 is not at {exe}")
    script = LINK.format(shortcut=SHORTCUT, exe=exe, arguments=arguments(PROFILE), folder=exe.parent, release=release)
    done = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script], capture_output=True, text=True)
    if done.returncode:
        raise ValueError(done.stderr[-600:])


def published(remote="origin"):
    """Versions whose tag is on GitHub, so that git can give them back."""
    found = subprocess.run(["git", "ls-remote", "--tags", remote], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return set(re.findall(r"refs/tags/v(\d+\.\d+\.\d+)$", found, re.M))


def prune(folder, release, tags):
    """Remove the packages of older versions. One that is not on GitHub stays."""
    number = lambda v: tuple(map(int, v.split(".")))
    gone = []
    for archive in sorted(folder.glob("20th_Century_Wars_v*.zip")):
        old = archive.stem.rsplit("_v", 1)[1]
        if old in tags and number(old) < number(release):
            archive.unlink()
            gone.append(old)
    return gone


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--game", type=Path, default=GAME)
    parser.add_argument("--prune", action="store_true", help="only delete older packages that are tagged on GitHub")
    options = parser.parse_args()
    release = version(SOURCE / "mod")
    if options.prune:
        print("Removed", ", ".join(prune(FOLDER, release, published())) or "nothing")
        raise SystemExit
    if playing(PROFILE):
        raise SystemExit("Somebody is playing from this profile. Close CK3 first.")
    PROFILE.mkdir(parents=True, exist_ok=True)
    install(FOLDER / f"20th_Century_Wars_v{release}.zip", PROFILE, release)
    shortcut(release, options.game)
    print(f"{release} is ready: {SHORTCUT}")
