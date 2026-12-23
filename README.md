# The Wars of the 20th Century

CK3 conversion for 1 January 1901 and 1 January 1929. This checkout targets
CK3 1.21.2 and Roads to Power. Silk & Silver adds member opinion and
ministerial preparation to [Westminster](human/Parliament.txt).
In 0.1.18, a Commons defeat opens a confidence motion. A peacetime
sovereign can also [arrange a royal tour](human/RoyalStanding.txt).
See [player instructions](human/PlayerGuide.txt), [ruler switching](human/RulerSwitching.txt),
[royal standing](human/RoyalStanding.txt) and [current priorities](human/WarMaster.txt).

## Review the project

Open [human](human/README.md) for the roadmap, playtest guide and historical
notes. Edit those files directly. In text files start each critique line with
`>>` to keep it out of the ZIP. The release reads only the files in
`data/release_docs.txt`. Extra notes and the review index stay local.

## Working on the mod

Edit `src/mod/` and `human/`. The source is deliberately separate
from the packaged game files. Run these commands from the repository root
with Python 3.10 or later. Only the standard library is needed.

```powershell
python -m unittest discover
python -m tools.validate
python -m tools.build
```

The build validates first, generates the matching launcher descriptor, resolves
titles from highest rank to lowest, localizes names, draws provisional selector
rings and verifies the ZIP. The version comes from `src/mod/descriptor.mod`.
For a new release, update both the name and version there and update the
release notes. The archive in `releases/` is the installable copy.

For a stronger check, use the game folder from your own CK3 installation.

```powershell
$game = 'C:\Program Files (x86)\Steam\steamapps\common\Crusader Kings III\game'
python -m tools.build --game "$game"
python -m tools.playtest --game "$game"
python -m tools.playtest --game "$game" --succession
python -m tools.playtest --game "$game" --succession --without-silk
python -m tools.continuity --game "$game" --first-day
python -m tools.continuity --game "$game"
```

The Windows playtest uses the existing release ZIP. It starts a hidden CK3
process for each date with no graphics and exits after history setup. Add
`--year 1901` or `--year 1929` for a single start. Each run has a new user
directory under `build/`, its own logs and a `result.json`. The diagnostic
on-action is added only to the test copy. It checks British rule, territorial
rulers' playability, royal standing, Parliament and tours. The optional
succession test then simulates the death of the British monarch and checks
the successor's Crown, capital, playability, ministry and both timers.
The DLC switch affects only the temporary profile.

`tools.continuity` lets CK3 serialize the initial state and load it internally.
Use `--first-day` to select Britain and check the division, ministry,
tour and player changes to Russia, China and back on 2 January.
The longer run uses observer mode
to avoid waiting for a human response. It checks the supply restriction
before, on and after the anniversary, then exercises a no-confidence
motion and a resignation. It observes the county benefits expiring and
the Crown's tour timer ending. A five-minute limit or 55 seconds of log
inactivity stops the test. See [results](human/PlaytestResults.txt) for
limitations. Use a normal campaign to check named saves and the UI.
Review engine messages separately even when checks pass. A profile uses
several hundred MB and can be discarded after reviewing its results.

## Editing guide

- Named people and relationships live in `history/characters/00_w20c_people.txt`
  under `src/mod/`. Use literal names in source. Keep IDs stable across dates.
  Placeholder rulers and retimed legacy history have separate files.
- For new leaders, update the character, title, dynasty, house, card, English
  text and research record together. Add a test and update the reviewed counts
  in `tools/validate.py` when the roster or map intentionally grows.
- Keep title history dated to the actual start. CK3 resolves many lieges as
  history loads. The builder preserves order within each rank and writes
  higher ranks first. Avoid assigning a liege directly to a barony.
- Each named territorial ruler needs a personal county. Keep
  [RealmSeats.csv](human/RealmSeats.csv), the dated title history
  and the barony list in sync. Use one seat per person in a personal union.
- The source retains barony holders for research. `data/baronies.csv` identifies
  3,549 county capitals and 1,231 places with no holding, confirmed by both
  1.21.2 debug runs. Recheck these exceptions after changing province data
  or the installed map. The builder also skips 3,522 always-vacant baronies.
  See [unresolved equal-rank relationships](human/UnsupportedLieges.csv).
- Use the supplied ZIP for playtesting. Never distribute local test profiles,
  game logs or the installed game's files.
