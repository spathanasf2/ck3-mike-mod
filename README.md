# The Wars of the 20th Century

CK3 conversion for 1 January 1901 and 1 January 1929. This checkout targets
CK3 1.21.2 and Roads to Power. See [player instructions](src/README.txt) and
[British checks](src/Documentation/BritishPlaytest.txt).

## Working on the mod

Edit `src/mod/` and `src/Documentation/`. The source is deliberately separate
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
```

The Windows playtest uses the existing release ZIP. It starts a hidden CK3
process for each date with no graphics and exits after history setup. Add
`--year 1901` or `--year 1929` for a single start. Each run has a new user
directory under `build/`, its own logs and a `result.json`. The diagnostic
on-action is added only to the test copy. The test checks British rule at
startup. It does not exercise the UI, time progression or saves. Review the
engine messages separately even when the British checks pass. A profile
uses roughly 400 MB and can be discarded after reviewing its results.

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
- The source retains barony holders for research. `data/baronies.csv` identifies
  3,549 county capitals and 1,231 places with no holding, confirmed by both
  1.21.2 debug runs. Recheck these exceptions after changing province data
  or the installed map. The builder also skips 3,522 always-vacant baronies.
  See [unresolved equal-rank relationships](src/Documentation/UnsupportedLieges.csv).
- Use the supplied ZIP for playtesting. Never distribute local test profiles,
  game logs or the installed game's files.
