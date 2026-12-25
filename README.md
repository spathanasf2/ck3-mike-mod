# The Wars of the 20th Century

CK3 conversion for 1 January 1901 and 1 January 1929. This checkout targets
CK3 1.21.2 with Roads to Power. Add Silk & Silver for Assembly laws and decrees.

For **0.2.0**, choose **New Game → 1929 → Westminster**. Start with
[the short playtest](human/MorningReview.txt).
On **Families**, switch between Roads, Supply and Confidence to
read commitments under each portrait. Use [a hook to secure a family vote](human/Pressure.txt), start
[a member-led supply division](human/SupplyDebate.txt) or
open **Westminster → Election** for the [optional June handover](human/Election.txt).
Try **Stanley Baldwin** for the Cabinet or **Ramsay MacDonald** to
negotiate from opposition. Baldwin moved here from Europe Rulers 9.
Open **Westminster** at the bottom of the map. Use **Families → Interactions**
to review a Cabinet appointment or see how members lean in an active vote. George V holds Britannia.
Baldwin chairs the [House of Ministers](human/Ministers.txt).
Open **Families** to inspect all [40 political households](human/ElectorFamilies.txt)
or **Roads → Hear MacDonald** for a [local hiring bargain](human/LocalHiring.txt). A member can commit a personal
vote or [schedule a debate](human/Debate.txt) under an AI Prime Minister. **Assembly** opens
CK3's republic view for the native law test. Its graphical controls
still need a [playtest](human/BritishPlaytest.txt).

The government [runs its own business](human/GovernmentBusiness.txt) from March 1929 and writes to
you when the House divides. A player on the throne gets an audience.

Version 0.2.0 adds the industrial age: two new eras with fifteen innovations
each, a real prosperity for every county on both dates, and higher prices to
match. The number of innovations is no ranking of power. Prosperity shows the
difference. See [the economy](human/Economy.txt) and [the levies](human/Levies.txt).

Regular Select Character and Switch Character remain available.
A change of government leaves the player in control of their character.
The 1901 start keeps the Crown's parliamentary decision.
See [the Cabinet reports](human/CabinetPapers.txt) for local unrest and illness.
See [the latest findings](human/PlaytestResults.txt).

Mike created the original mod and directs the design. Codex contributed
implementation, testing and documentation up to 0.1.32. Claude continues from 0.1.33.
See [player instructions](human/PlayerGuide.txt), [ruler switching](human/RulerSwitching.txt),
[royal standing](human/RoyalStanding.txt) and [current priorities](human/WarMaster.txt).

## Review the project

Open [human](human/README.md) for the roadmap, playtest guide and historical
notes. Edit those files directly. In text files start each critique line with
`>>` to keep it out of the ZIP. The release reads only the files in
`data/release_docs.txt`. The playtest notes and index stay out of the player ZIP.
Tracked text, including review lines, is part of the GitHub source backup.

## Source backups

Back up completed, tagged checkpoints to
[spathanasf2/ck3-mike-mod](https://github.com/spathanasf2/ck3-mike-mod).
The main branch and version tags preserve the source used to rebuild each
release. Keep generated archives, test profiles, local saves and extra
copies of the old mod outside Git.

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
python -m tools.authority_probe --game "$game" --case release
python -m tools.cabinet_probe --game "$game"
python -m tools.hiring_probe --game "$game"
python -m tools.hiring_reload --game "$game" --point voted
python -m tools.debate_probe --game "$game" --case member
python -m tools.debate_probe --game "$game" --case reload
python -m tools.debate_probe --game "$game" --case confidence
python -m tools.debate_probe --game "$game" --case handover
python -m tools.return_probe --game "$game"
python -m tools.labour_cabinet_probe --game "$game"
python -m tools.election_probe --game "$game" --case calendar
python -m tools.election_probe --game "$game" --case votes
python -m tools.election_probe --game "$game" --case continuity
python -m tools.voice_probe --game "$game"
python -m tools.business_probe --game "$game" --case disputes
python -m tools.business_probe --game "$game" --case resigns
python -m tools.business_probe --game "$game" --case line
python -m tools.business_probe --game "$game" --case line_1901
python -m tools.business_probe --game "$game" --case calendar
python -m tools.business_probe --game "$game" --case member
python -m tools.business_probe --game "$game" --case successors
python -m tools.business_probe --game "$game" --case accession
python -m tools.business_probe --game "$game" --case audience
python -m tools.business_probe --game "$game" --case victoria
python -m tools.business_probe --game "$game" --case early
python -m tools.estimates_probe --game "$game" --case sitting
python -m tools.estimates_probe --game "$game" --case reload
python -m tools.estimates_probe --game "$game" --case takeover
python -m tools.portfolio_probe --game "$game"
python -m tools.ministry_probe --game "$game"
python -m tools.elector_probe --game "$game"
python -m tools.elector_probe --game "$game" --start-seat 34
python -m tools.playtest --game "$game"
python -m tools.playtest --game "$game" --succession
python -m tools.playtest --game "$game" --succession --without-silk
python -m tools.premier --game "$game"
python -m tools.premier --game "$game" --confidence
python -m tools.premier --game "$game" --without-silk
python -m tools.division_probe --game "$game"
python -m tools.division_probe --game "$game" --without-silk
python -m tools.bill_probe --game "$game"
python -m tools.bill_probe --game "$game" --without-silk
python -m tools.bill_reload --game "$game"
python -m tools.bill_reload --game "$game" --after-vote
python -m tools.bill_reload --game "$game" --majority --after-vote
python -m tools.continuity --game "$game" --first-day
python -m tools.map_probe --game "$game" --year 1901
python -m tools.map_probe --game "$game" --year 1929
python -m tools.continuity --game "$game"
```

The map is generated. `data/map/counties.csv` says who governed each county on
both dates, and the dispute tables in `data/map/review` hold the sources. After
an edit there, rebuild the title history and check it.

```powershell
python -m tools.realms --write
python -m tools.people --write
python -m tools.succession --write
python -m tools.map_check
python -m tools.realms_report --write
python -m tools.people_report --write
python -m tools.map_report
```

One command runs that whole list, several at a time when memory allows.
It reads the list above, so add new checks there.

```powershell
python -m tools.checks --game "$game"
python -m tools.checks --game "$game" --only business
```

The premier test starts with Baldwin and verifies a resignation or a
controlled confidence defeat before it deliberately changes character.
The division probe checks the two supply rolls and a no-confidence motion
against the recorded totals. It raises resistance for the second bill in
the test copy to exercise the path where the peers never vote.
The bill probe checks the eight lobbying targets through their shared
rules, uses a test-only favour hook, and covers passage, rejection,
repeal and the Middlesex order. The two reload checks use CK3's internal
startup save on either side of a division, then force a supply defeat
to test whether the legislative record survives a confidence vote.
The ministry probe checks all seats and offices through a handover,
royal succession and the death of a Prime Minister. The elector probe
changes player deliberately in its disposable copy to exercise each
member and check a known split in both Houses. The older assembly_trial
experiment predates the British government and its law groups.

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
