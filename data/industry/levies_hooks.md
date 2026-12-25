# Levy hooks

For the programmer. `human/Levies.txt` explains the ten decisions to the designers. This file says what each answer touches. Nothing here is built. 0.2.0 ships no new levy rule.

`G/` is the installed game's `common/` folder, `DEF` is `G/defines/00_defines.txt`, `AI` is `G/defines/ai/00_ai.txt`. Line numbers are from CK3 1.21.2. **EXPERIMENT** marks what only the running game can show. New keys take the prefix `w20c_`.

## Innovations of 0.2.0 that serve as hooks

The effects of these innovations live in `data/industry/innovations.csv`. Test for them with `culture = { has_innovation = innovation_w20c_... }`. An innovation belongs to a culture, not to a state. `unlock_law` and `unlock_building` only write a line in the tooltip, `unlock_maa` really unlocks (`G/culture/innovations/_culture_innovations.info`).

| Innovation | Levy system may use it for | Decision |
|---|---|---|
| `national_conscription` | condition in `can_pass` of the selective and universal service laws and of the mobilisation decision. Leave its own `levy_size` empty, or the law and the innovation count twice | 3, 5 |
| `general_staff` | faster mobilisation (a higher step of the timed modifier, shorter delay) | 5 |
| `modern_arsenals` | condition for artillery regiments and for the building that carries them | 8 |
| `field_hospitals` | fewer dead (`hard_casualty_modifier`, already there). `levy_reinforcement_rate` belongs to `national_conscription` | 5 |
| `rifled_arms`, `magazine_rifles` | `levy_attack` | 2 |
| `trench_warfare` | `levy_toughness` | 2 |
| `breech_loading_artillery`, `quick_firing_artillery` | field artillery and its upgrade with `maa_upgrade` | 8 |
| `machine_guns`, `tanks`, `aeroplanes` | one regiment type each | 8 |
| `field_signals`, `electric_telegraph` | shorter time between two mobilisation steps | 5 |
| `ironclad_steamers` | cost of bringing a colonial army home (`embarkation_cost_mult`) | 9 |
| `railways`, `motor_car` | `supply_limit_mult`, speed of mobilisation | 5, 10 |
| `compulsory_schooling` | better reserves, officers in place of knights | 2, 8 |
| `central_banking` | war loan: `levy_maintenance` or a loan decision | 6 |
| `cheap_steel`, `mass_production` | price of the new regiments | 8 |

By `data/industry/adoption.csv` 38 of 83 peoples know National Conscription in 1901 and 43 in 1929. Britain, China, Persia and India do not in 1901. Britain and Germany do in 1929, because nobody forgets an innovation. So the law, and not the innovation, must say that Britain has volunteers and that Germany is bound by the treaty.

## Decision by decision

### 1. Scale
No file. It sets the targets for all others. At 1:20 a ruler needs a twentieth of the real peace army. If more men are wanted after all, ten lines set every levy building at once: `G/script_values/00_building_values.txt:43-54`. They hold for both starts and feed `building_levies`, from which popular risings are made.

### 2. What grows
| Answer | Modifier | Where |
|---|---|---|
| Share | `vassal_levy_contribution_add`, or the contract itself, see 3 | law or contract |
| Quality | `levy_attack`, `levy_toughness` (a levy has 10 of each, `DEF:601-605`) | law or innovation, `character_modifier` |
| More men, by date | `levy_size` | era or innovation. `county_modifier` follows the people of the county, `character_modifier` follows the ruler |
| More men, everywhere | the ten base values | changes risings too, avoid |

A republic law is a ready model of a law that improves levies: `G/laws/04_republic_laws.txt:2829-2917`.

### 3. Conscription law
**The law.** New group `w20c_army_service` in `common/law_groups/`, four laws in `common/laws/`: `w20c_army_none`, `w20c_army_small`, `w20c_army_selective`, `w20c_army_universal`. Give the starting law by script on the first day, as `w20c_state_forms_effect` does with `add_realm_law_skip_effects`. A law that starts through `should_start_with` never runs `on_pass` (`G/laws/_laws.info:415-416`). `ai_will_do` needs weights, or the computer never changes it.

**Reaching every step of the chain.** The law of a ruler with `vassal_levy_contribution_add = 0.25` changes only what his own vassals pay. Three ways to reach the lords below:

| Way | How | For and against |
|---|---|---|
| A, recommended | Rewrite `feudal_government_levies` (`G/subject_contracts/contracts/feudal.txt:128-189`) and the `levies` part of `clan_tax_collector_obligations` (`clan.txt:1-43`). `levies` accepts script math (`_subject_contracts.info:45`). Read the law with `scope:liege.top_liege`, a link that contracts already use in triggers (`japan_administrative.txt:94`) | one law, one place, the clan states included. EXPERIMENT L1: does the share follow at once when the law changes, and does the link work inside `levies`? |
| B | A second law group for vassals that must match the liege, as China's army laws do: `can_keep` compares with the liege (`G/laws/02_admininistrative_laws.txt:677-880`) | proven pattern, but a law on about 2,400 lords, and vassals of other government types drop out |
| C | `vassal_levy_contribution_add` in the `character_modifier` of `national_conscription` | one line. Follows culture, so Britain and Germany in 1929 get conscription they did not have |

- The contract depends on the government of the **vassal**. Turkey's president has a civil government in 1929, but his clan vassals still pay the clan way.
- Both mod governments use `vassal_contract_group = feudal_vassal`, so A covers them. Do not touch `w20c_constitution.txt` or any parliament file. A British conscription bill comes after 0.2.1.
- City barons (`republic.txt:4-40`, 10%) and temples (`theocratic.txt:4-13`) have contracts of their own. `baron_levy_contribution_add` exists (`G/modifier_definition_formats/00_definitions.txt:4611`), no game file uses it.
- A liege without the rightful title gets 75% or 50% of the share (`DEF:522, 526`). Check the top states on the mod's own map first.
- Crown authority 2 and 3 multiply the share by 1.10 and 1.25 (`G/laws/00_realm_laws.txt:163, 254`).
- `min_levies` can hold a floor, for example for a treaty contingent (`_subject_contracts.info:51`).

What the ruler gets if every step, towns included, pays the same share (own estimate from the holdings of 0.1.38, no control or opinion effects):

| | All levies | 10% | 25% | 35% | 50% | Needed at 1:20 |
|---|---|---|---|---|---|---|
| 1901 Britain | 307,700 | 7,400 | 21,600 | 35,500 | 65,800 | 20,000 |
| France | 168,000 | 4,600 | 14,000 | 23,200 | 42,400 | 30,100 |
| Germany | 121,500 | 2,500 | 8,700 | 15,200 | 29,000 | 30,000 |
| Russia | 141,500 | 2,400 | 9,000 | 16,000 | 31,500 | 44,800 |
| Austria-Hungary | 97,400 | 2,300 | 6,700 | 11,500 | 22,100 | 16,300 |
| Italy | 71,600 | 3,600 | 9,700 | 14,800 | 24,200 | 11,000 |
| Ottomans | 156,700 | 4,100 | 12,700 | 21,500 | 40,000 | 10,500 |
| Japan | 51,500 | 2,700 | 6,900 | 10,600 | 17,300 | 7,300 |
| China | 368,500 | 3,600 | 17,100 | 33,300 | 71,200 | 15,000 |
| Persia | 53,700 | 2,300 | 5,800 | 9,000 | 15,400 | 1,200 |
| 1929 Britain (no Indian Army in the need) | 330,500 | 6,600 | 20,200 | 34,500 | 66,700 | 9,500 |
| France | 221,300 | 5,200 | 16,700 | 28,300 | 53,000 | 32,800 |
| Germany | 106,200 | 1,400 | 4,800 | 8,800 | 18,700 | 5,000 |
| Soviet Union | 105,800 | 1,800 | 6,700 | 12,100 | 24,000 | 28,100 |
| Poland | 34,600 | 1,600 | 3,900 | 6,000 | 10,300 | 12,500 |
| Italy | 81,200 | 3,700 | 10,300 | 15,900 | 26,500 | 11,000 |
| Turkey | 70,100 | 2,500 | 7,300 | 11,700 | 20,300 | 6,000 |
| Japan | 76,700 | 2,800 | 7,700 | 12,200 | 21,100 | 9,500 |
| China | 343,200 | 3,300 | 14,200 | 27,500 | 60,100 | 75,000 |

China in 1929 stays far below its need on purpose: the 1.5 million under arms belonged to the warlords, who are its vassals.

### 4. Regiments of vassals
- An era or innovation cannot do it alone, because it strikes sovereign and vassal alike.
- China's law is the pattern: `men_at_arms_cap = -20` for vassals (`G/laws/02_admininistrative_laws.txt:796, 856`). With way B it comes with the same law. With way A, a contract may hold `enable_character_maa = no` (`_subject_contracts.info:96`), but no game file uses it. EXPERIMENT L2: load either, and see whether regiments owned on day one vanish, stay free, or stay and cost 20% more each (`DEF:656`).
- Limits in CK3: rank gives 2 regiments to a count and 5 to an emperor (`DEF:655`), 3 sub-regiments each (`DEF:654`). 0.2.0 lowers the first to 0 and 3 (`REGIMENT_MAA_CAP_BY_TIER` in `data/industry/economy_defines.csv`). If decision 4 gives regiments to the sovereign alone, take that change back for him. The medieval innovations add 4 regiments and 14 sub-regiments in all: `mustering_grounds` +1/+2, `house_soldiers` +1/+3, `men_at_arms` +1/+4, `standing_armies` +1/+5.
- China's title regiments (`men_at_arms_title_cap`) need a government of the administrative kind (`G/governments/_governments.info`, `title_maa_setup`). The mod's governments are feudal in kind, so this road is closed to them. The republics of Silk and Silver do have it, which matters if 0.2.1 rebuilds Britain on that model.

### 5. Mobilisation
- Decision in `common/decisions/`, `is_shown` with `is_at_war = yes`. Its effect is a timed character modifier with `vassal_levy_contribution_add`, `levy_reinforcement_rate`, `levy_size` if needed, and the price.
- For the computer, hang an effect on `on_war_started` through `on_actions`, as `07_w20c_succession.txt` does. The computer raises troops again only after 180 days (`AI:554`).
- EXPERIMENT L3 decides the form: does a bonus given on day 30 of a war fill at once or at 3% a month (`DEF:645`), and does it reach armies already raised? If it fills slowly, add a one-time high `levy_reinforcement_rate`. The hardest difficulty uses +3 (`G/modifiers/00_basic_modifiers.txt:393`), so such a value loads.
- `spawn_army` is the exact but foreign way. The game uses it about 420 times.

### 6. Price of war
- Raised levies: `GOLD_COST_PER_SOLDIER = 0.003` a month (`DEF:647`), one value for both starts.
- By date: `army_maintenance_mult`, `levy_maintenance`, `men_at_arms_maintenance` in the eras. The values of 0.2.0 are explained in `human/Economy.txt`. The conscription law should carry a negative `levy_maintenance` that undoes the era's rise, because it multiplies the men. EXPERIMENT L4: do these three add up or multiply on a raised levy and a raised regiment?
- Rule of thumb: savings of 14 months of income (measured with the computer playing) divided by (cost of the war in months of income, plus 0.25 running costs, minus 1) gives the months until debt. A cost of 1.0 lasts more than four years, 1.3 two years, 1.6 as today sixteen months, 4 four months.

### 7. Hired companies
`mercenary_hire_limit` counts companies (base 1, king +1, emperor +2, `DEF:1338`, `G/modifiers/00_basic_modifiers.txt`). A negative value in the Early Industrial era closes hiring for its rulers. The defines at `DEF:1312-1330` are global. Companies grow with the share of innovations their culture knows, up to double (`SIZE_INNOVATIONS_RATIO`, `DEF:1321`), so giving every culture the medieval innovations makes them larger.

### 8. New regiments and knights
- Types in `common/men_at_arms_types/`, unlocked by `unlock_maa` on the innovation. Put them on existing base types first: rifles on `gunpowder`, tanks on `heavy_cavalry`. EXPERIMENT L5: a wholly new `type`.
- Factory limit: copy the hand-gunners. `can_recruit` compares regiments with buildings (`G/men_at_arms_types/00_maa_types.txt:609-613`, `G/script_values/00_men_at_arms_values.txt:877-905`).
- `can_recruit` and unlocking by innovation exclude each other (`_men_at_arms_types.info`). A type with a factory limit must test the innovation inside `can_recruit`.
- The computer buys by its own score for damage, toughness and price (`AI:666-731`). Use `ai_quality` if it ignores a type.
- Art: one icon and two pictures for each type (`G/defines/graphic/00_graphics.txt:861, 877-878`).
- Knights: `knight_limit`, `knight_effectiveness_mult`, or `DEF:623-624`. Leave them alone if they are to fade.

### 9. Colonies
- The law of way A can use another share where the vassal's culture differs from the top ruler's, in the same script math.
- Indian Army: the government rule `subject_men_at_arms = yes` lets a ruler recruit types that his subjects can recruit (`G/governments/_governments.info:149-152`, `access_through_subject` in `_men_at_arms_types.info`). The game gives it to two of its governments. It would go into a government of Britain's own, so it touches 0.2.1. EXPERIMENT L6: does it work for vassals of a feudal-type ruler, and at what price (`DEF:1431`)?

### 10. Supply, garrisons, sieges
- `SUPPLY_PER_PROSPERITY` 150 and `BASE_SUPPLY_LIMIT` 2,000 (`DEF:1109, 1114`), `MINIMUM_SUPPLY_LIMIT` 1,000 (`DEF:668`), `supply_limit_mult` by innovation.
- `RELATIVE_ATTACKER_MEN_STACK_SIZE` 200 (`DEF:1009`): every 200 men above the garrison add 0.01 to a base loss of 1 morale a day.
- `garrison_size` exists as a modifier. A popular rising raises at least 1.2 times `building_max_garrison` (`G/script_values/00_faction_values.txt:108-111`). Whether that value includes `garrison_size` is not visible in the files. Never raise the garrisons of the buildings themselves.

## Popular risings: do not disturb

- **Size.** `county_levies_to_raise` = base levies of the buildings and their levels, times town size and Bannus, times unpopularity (`G/script_values/00_faction_values.txt:55-112`). Rulers' bonuses, control and `levy_size` do not enter. None of ways A, B or C changes it.
- **Frequency.** Peasant factions have `power_threshold = 0` and do not look at the ruler. Populist factions and those of lords start at 80% of his strength (`G/factions/00_populist_faction.txt:43-60`, `00_factions.txt:21`). If the law makes rulers three or four times stronger, populist risings become rare. Correct `power_threshold` for realms with the law. `COUNTY_INCOME_POWER_FACTOR` (`DEF:1220`) does not help: every popular faction has a `county_power` of its own, except the one of the republics (`G/factions/00_republic_popular_faction.txt`).
- **Side effect of 0.2.0.** Bannus adds 0.1 to the sum. 23 landed cultures with 819 of 11,490 baronies lack it today: khanty, buryat, sami, bisayan, dayak, javanese, estonian, komi, finnish, maluku, nivkh, karelian, bugis, toraja, oirat, iloko, tagalog, samoyed, senoi, papuan, acehnese, amis, nakkavaram. Once they know all medieval innovations, a rising there is up to a tenth larger.

## Experiments, in the order that unlocks most

| | Question | Test |
|---|---|---|
| L1 | Does a contract share with script math read the top ruler's law, and refresh when it changes? | Germany, law on and off, read the levies of the Kaiser, one prince and one count in the save |
| L2 | What happens to regiments above a cap of zero? | one count with two regiments, cap -20, read upkeep and list |
| L3 | Do levies called in a war arrive at once? | +300% on day 30 of a war, read size after 1, 30 and 90 days |
| L4 | How do the three upkeep modifiers combine? | one ruler, one modifier at a time, 1,000 levies and one regiment raised |
| L5 | Does a new base type load, counter, show and get bought? | one test type |
| L6 | Does `subject_men_at_arms` work for a feudal-type empire? | Britain with the rule, look at the recruiting list |
| L7 | Speed with five times the levies, with and without prosperity | one year, same seed, count the armies in the save |
