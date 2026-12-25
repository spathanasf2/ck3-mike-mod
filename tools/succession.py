"""How power passes in each state and province, and which pacts bind the states.

    python -m tools.succession --write

data/realms/succession.csv gives every crown and office its rule and its real
heirs or candidates. Provinces say in data/map/provinces.csv whether their
ruler inherits, is sent or is elected. data/realms/pacts.csv holds alliances,
guarantees, friendships and quarrels.
"""
import argparse
import csv
from pathlib import Path

from .realms import MOD, ROOT, YEARS, build, table as map_table, wording
from .forms import state_key

DATA = ROOT / "data/realms"
LAWS = MOD / "common/laws/05_w20c_succession.txt"
ELECTIONS = MOD / "common/succession_election/w20c_elections.txt"
POOLS = MOD / "common/pool_character_selectors/w20c_officials.txt"
EFFECTS = MOD / "common/scripted_effects/w20c_succession.txt"
OPINIONS = MOD / "common/opinion_modifiers/w20c_pacts.txt"
ACTIONS = MOD / "common/on_action/07_w20c_succession.txt"
ENGLISH = MOD / "localization/english/w20c_succession_l_english.yml"
# Offices whose holder really stood again, or could. A French president retired after one term.
AGAIN = {("e_germany", 1929), ("k_austria", 1929), ("k_bohemia", 1929), ("k_finland", 1929), ("k_livonia", 1929),
         ("k_esthonia", 1929), ("k_lithuania", 1929), ("k_poland", 1929), ("k_portugal", 1929), ("k_anatolia", 1929),
         ("k_hellas", 1929), ("d_lebanon", 1929), ("d_pomerelia", 1929), ("d_bassa", 1901), ("d_bassa", 1929),
         ("e_russia", 1929), ("h_china", 1929), ("e_mongolia", 1929), ("k_tuva", 1929), ("k_bavaria", 1929),
         ("k_swabia", 1929), ("k_syria", 1929), ("k_hungary", 1929)}
PARKED = {"e_britannia", "k_ireland"}      # their constitutions are written elsewhere
# The holder at the start who did not stand again when his term ended, though his successors could.
RETIRING = {("k_finland", 1929), ("k_esthonia", 1929), ("k_livonia", 1929), ("k_hellas", 1929), ("d_pomerelia", 1929), ("d_bassa", 1929)}
RULING = {"1300000070"}                    # Franz Ferdinand holds the title of his family
OFFICE = {"presidential", "party", "dictatorship", "council", "regency", "appointed"}
TERMS = (1, 2, 3, 4, 5, 6, 7)
RULES = {
    "men": ("w20c_crown_men_succession_law", "Eldest Son", "The eldest son follows, then his line, then the nearest men of the house."),
    "any": ("w20c_crown_any_succession_law", "Eldest Son, Then Daughter", "Sons come before daughters, and children before other kin."),
    "house": ("w20c_house_succession_law", "Choice Within the House", "The great men of the realm choose a man of the ruling house."),
    "eldest": ("w20c_eldest_succession_law", "Eldest of the House", "The oldest man of the ruling house follows."),
    "office": ("w20c_office_succession_law", "Elected Office", "The realm elects a politician. The family of the holder has no claim."),
    "sent": ("w20c_appointed_succession_law", "Appointed Office", "When the holder dies, a new official is sent."),
    "reborn": ("w20c_reborn_succession_law", "Reincarnation", "The holder is found again in a child."),
}


def table(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def rule(law, women):
    if law in OFFICE:
        return "office"
    if law == "reincarnation":
        return "reborn"
    if law == "house_elective":
        return "house"
    if law == "seniority":
        return "eldest"
    return "any" if women == "yes" else "men"


def lineage():
    """Parents of everyone in the mod's own history files."""
    from .build import PEOPLE
    from .script import blocks, read, scalar
    fathers = {}
    for path in PEOPLE:
        for key, body in blocks(read(MOD / path)):
            if key.startswith("13"):
                fathers[key] = scalar(body, "father"), scalar(body, "mother")
    return fathers


def near(heir, ruler, fathers):
    """Will CK3's own inheritance find him: a son, grandson, brother or nephew?"""
    up = lambda x: fathers.get(x, ("", ""))
    line = {ruler, *up(ruler)} - {""}
    return any(a in line for a in (*up(heir), *up(up(heir)[0]), *up(up(heir)[1])))


def rules(years):
    """(title, year) -> rule, term in years, heirs."""
    found, fathers = {}, lineage()
    for r in table("succession.csv"):
        if r["title"] in PARKED:
            continue
        y = int(r["year"])
        kind = "house" if r["title"] == "k_arabia" else rule(r["law"], r["women"])
        if r["title"] == "d_luxembourg":        # no man of Nassau was left, and the daughters followed
            kind = "any"
        heirs = [r[f"heir_{i}"] for i in range(1, 5) if r[f"heir_{i}"]]
        state = years[y]
        ruler = state.holder.get(r["title"], "0")
        # Inheritance passes over cousins, and over an heir who already has a title of his own.
        if kind in ("men", "any") and heirs and (not near(heirs[0], ruler, fathers) or heirs[0] in RULING):
            kind = "house"
        term = r["term_years"] if kind == "office" and r["term_years"] in map(str, TERMS) else ""
        found[r["title"], y] = kind, term, heirs
    words = {"hereditary": "men", "appointed": "sent", "elected": "sent", "religious": "sent", "seniority": "eldest"}
    for y, r in years.items():
        homes = r.plan.seats(r.heads)
        for n in r.plan.nodes:
            title = n.title if n.rank < 4 else min(homes[id(n)], key=lambda c: c != r.plan.seat(n)) if id(n) in homes else None
            if title and r.holder[title] != "0" and n.ruler not in r.heads and (title, y) not in found:
                found[title, y] = words[n.row["succession"]], "", []
    return found


LAW = """{key} = {{
	law_group_type = succession_order_laws
	index = {index}
	can_have = {{ always = yes }}
	can_keep = {{ always = yes }}
	can_pass = {{ always = no }}
	should_start_with = {{ always = no }}
	potential = {{ has_realm_law = {key} }}
	succession = {{
{body}	}}
{flags}	ai_will_do = {{ value = 0 }}
}}

"""
BODIES = {
    "men": "\t\torder_of_succession = inheritance\n\t\ttraversal_order = children\n\t\trank = oldest\n\t\ttitle_division = single_heir\n\t\tgender_law = male_only\n",
    "any": "\t\torder_of_succession = inheritance\n\t\ttraversal_order = children\n\t\trank = oldest\n\t\ttitle_division = single_heir\n\t\tgender_law = male_preference\n",
    "house": "\t\torder_of_succession = election\n\t\telection_type = w20c_house_election\n\t\tgender_law = male_preference\n",
    "eldest": "\t\torder_of_succession = inheritance\n\t\ttraversal_order = dynasty_house\n\t\trank = oldest\n\t\ttitle_division = single_heir\n\t\tgender_law = male_only\n",
    "office": "\t\torder_of_succession = election\n\t\telection_type = w20c_office_election\n\t\tallow_same_successor = yes\n\t\tuse_term_length = yes\n\t\tgender_law = equal\n",
    "sent": "\t\torder_of_succession = generate\n\t\tpool_character_config = w20c_official\n",
    "reborn": "\t\torder_of_succession = generate\n\t\tpool_character_config = w20c_reborn_child\n",
}


def laws():
    text = "# Written by tools/succession.py. A ruler gets one of these at the start, and whoever follows keeps it.\n"
    for i, (kind, (key, _, _)) in enumerate(RULES.items(), 70):
        flags = "\tflag = elective_succession_law\n" if kind in ("house", "office") else ""
        flags += "\tflag = succession_uses_term_length\n" if kind == "office" else ""
        text += LAW.format(key=key, index=i, body=BODIES[kind], flags=flags)
    # CK3 counts a term only with a law of this group.
    for n in TERMS:
        text += (f"w20c_term_{n} = {{\n\tlaw_group_type = republic_assembly_term_length_laws\n\tindex = {60 + n}\n"
                 "\tcan_have = { always = yes }\n\tcan_keep = { always = yes }\n\tcan_pass = { always = no }\n"
                 f"\tshould_start_with = {{ always = no }}\n\tterm_length = {{ value = {12 * n} }}\n}}\n\n")
    return text


ELECTION = """# Parliament, party or people choose a politician. Voters are the vassals who are not foreign subjects.
w20c_office_election = {
	elector_vote_strength = { base = 1 }
	electors = {
		character_sets = {
			w20c_head = { type = holder }
			w20c_voters = {
				type = holder_direct_vassals
				limit = {
					OR = {
						culture = { has_same_culture_heritage = scope:holder.culture }
						NOT = { scope:holder = { any_vassal = { culture = { has_same_culture_heritage = scope:holder.culture } } } }
					}
				}
			}
		}
	}
	candidates = {
		character_sets = {
			w20c_holder = { type = holder limit = { has_character_flag = w20c_may_run_again } }
			w20c_politicians = { type = title_claimants }
			w20c_ministers = {
				type = holder_council_members
				limit = { NOT = { scope:title = { any_claimant = { is_adult = yes is_imprisoned = no is_incapable = no } } } }
			}
		}
		limit = {
			is_adult = yes
			is_imprisoned = no
			is_incapable = no
			is_independent_ruler_or_holder = yes
			trigger_if = {
				limit = { NOT = { this = scope:holder } }
				NOT = { is_close_family_of = scope:holder }
				OR = {
					is_male = yes
					has_claim_on = scope:title
				}
			}
		}
	}
	candidate_score = {
		base = 10
		modifier = { add = 130 scope:candidate = scope:holder }
		modifier = { add = 50 scope:candidate = { has_character_flag = w20c_former } }
		modifier = { add = 90 scope:candidate = { has_character_flag = w20c_candidate_1 } }
		modifier = { add = 60 scope:candidate = { has_character_flag = w20c_candidate_2 } }
		modifier = { add = 40 scope:candidate = { has_character_flag = w20c_candidate_3 } }
		modifier = { add = 25 scope:candidate = { has_character_flag = w20c_candidate_4 } }
		modifier = { add = 15 scope:candidate = { prestige_level >= 2 } }
		modifier = { add = 15 scope:candidate = { prestige_level >= 3 } }
		modifier = { add = 15 scope:candidate = { diplomacy >= 14 } }
		modifier = { add = 15 opinion = { target = scope:candidate value >= 25 } }
		modifier = { add = -25 opinion = { target = scope:candidate value <= -25 } }
	}
}

# The family chooses among its own men. The real heirs of the time have the best chance.
w20c_house_election = {
	elector_vote_strength = { base = 1 modifier = { add = 2 this = scope:holder } }
	electors = {
		character_sets = {
			w20c_head = { type = holder }
			w20c_notables = { type = holder_direct_vassals }
		}
	}
	candidates = {
		character_sets = {
			w20c_kin = { type = holder_close_or_extended_family }
			w20c_named = { type = title_claimants }
		}
		limit = {
			is_imprisoned = no
			is_incapable = no
			NOT = { this = scope:holder }
			OR = {
				has_character_flag = w20c_candidate_1
				has_character_flag = w20c_candidate_2
				has_character_flag = w20c_candidate_3
				has_character_flag = w20c_candidate_4
				AND = {
					dynasty ?= scope:holder.dynasty
					OR = {
						is_male = yes
						AND = {
							is_child_of = scope:holder
							scope:title = { has_variable = w20c_daughters }
						}
					}
				}
			}
			# A player's campaign ends when the crown leaves his dynasty.
			trigger_if = {
				limit = { scope:holder = { is_ai = no } }
				dynasty ?= scope:holder.dynasty
			}
		}
	}
	candidate_score = {
		base = 10
		modifier = { add = 100 scope:candidate = { has_character_flag = w20c_candidate_1 } }
		modifier = { add = 60 scope:candidate = { has_character_flag = w20c_candidate_2 } }
		modifier = { add = 40 scope:candidate = { has_character_flag = w20c_candidate_3 } }
		modifier = { add = 25 scope:candidate = { has_character_flag = w20c_candidate_4 } }
		modifier = {
			add = 200
			scope:candidate = {
				is_child_of = scope:holder
				OR = {
					is_male = yes
					scope:title = { has_variable = w20c_daughters }
				}
			}
		}
		modifier = { add = 20 scope:candidate = { is_adult = yes } }
		modifier = { add = 10 scope:candidate = { age >= 25 } }
	}
}
"""
ELECTION = ELECTION.replace("\t\t\tis_independent_ruler_or_holder = yes\n", "")

POOL = """# A new official comes from the government that sends him.
w20c_official = {
	valid_character = {
		is_ruler = no
		is_male = yes
		is_adult = yes
		is_claimant = no
		is_betrothed = no
		is_incapable = no
		scope:base.liege.culture ?= culture
		trigger_if = {
			limit = { exists = scope:base.dynasty }
			NOT = { dynasty ?= scope:base.dynasty }
		}
	}
	character_score = {
		base = 1
		modifier = { add = { value = age max = 50 } }
		modifier = { add = 40 has_education_stewardship_trigger = yes }
		modifier = { add = 30 prestige_level >= 1 }
	}
	config = { age = { 38 58 } }
	selection_count = 10
	pool = faith
	court = yes
	gender = male
}

# The search party finds a child of the country.
w20c_reborn_child = {
	valid_character = { always = no }
	character_score = { base = 1 }
	config = { age = { 3 5 } }
	pool = faith
	court = no
	gender = male
}
"""


def effects(years):
    found, styles = rules(years), wording(years)
    # How long the holder of 1 January still had to serve, in whole years.
    left = {}
    for r in table("succession.csv"):
        if r["term_years"] in map(str, TERMS) and r["term_end"]:
            year, month, _ = map(int, r["term_end"].split("."))
            left[r["title"], int(r["year"])] = min(max(1, round(year - int(r["year"]) + (month - 1) / 12)), int(r["term_years"]))
    daughters = {(r["title"], int(r["year"])) for r in table("succession.csv") if r["women"] == "yes"}
    out = ["# Written by tools/succession.py from data/realms and data/map.\n\n"
           "w20c_set_law = {\n\tif = {\n\t\tlimit = { NOT = { has_realm_law = $LAW$ } }\n\t\tadd_realm_law_skip_effects = $LAW$\n\t}\n}\n\n"
           "# Title scope. The holder of an office lives by its rule and bears its style.\n"
           "w20c_take_office_effect = {\n\tif = {\n\t\tlimit = {\n\t\t\texists = holder\n\t\t\tholder.primary_title = this\n\t\t}\n"
           "\t\tsave_scope_as = w20c_office\n\t\tholder = {\n"
           "\t\t\t# He goes back to his family when he leaves office, and a player goes with him. CK3 makes whoever\n"
           "\t\t\t# gets a family title a governor and resets his laws, so this comes first.\n"
           "\t\t\tif = {\n"
           "\t\t\t\tlimit = {\n"
           "\t\t\t\t\tscope:w20c_office = { var:w20c_rule ?= flag:office }\n"
           "\t\t\t\t\tOR = {\n"
           "\t\t\t\t\t\tgovernment_has_flag = government_is_feudal\n"
           "\t\t\t\t\t\tgovernment_has_flag = government_is_clan\n"
           "\t\t\t\t\t\tgovernment_has_flag = government_is_administrative\n"
           "\t\t\t\t\t\tgovernment_has_flag = government_is_tribal\n"
           "\t\t\t\t\t}\n"
           "\t\t\t\t\tOR = {\n"
           "\t\t\t\t\t\tNOT = { has_government = w20c_civil_government }\n"
           "\t\t\t\t\t\tAND = {\n"
           "\t\t\t\t\t\t\tis_house_head = yes\n"
           "\t\t\t\t\t\t\tNOT = { any_held_title = { is_noble_family_title = yes } }\n"
           "\t\t\t\t\t\t}\n"
           "\t\t\t\t\t}\n"
           "\t\t\t\t}\n"
           "\t\t\t\tevery_held_title = {\n"
           "\t\t\t\t\tlimit = {\n"
           "\t\t\t\t\t\ttier = tier_county\n"
           "\t\t\t\t\t\ttitle_province = { has_holding_type = tribal_holding }\n"
           "\t\t\t\t\t}\n"
           "\t\t\t\t\ttitle_province = { set_holding_type = castle_holding }\n"
           "\t\t\t\t}\n"
           "\t\t\t\tif = {\n"
           "\t\t\t\t\tlimit = {\n"
           "\t\t\t\t\t\thas_dlc_feature = roads_to_power\n"
           "\t\t\t\t\t\tis_house_head = yes\n"
           "\t\t\t\t\t\tNOT = { any_held_title = { is_noble_family_title = yes } }\n"
           "\t\t\t\t\t}\n"
           "\t\t\t\t\tgive_noble_family_title = {\n"
           "\t\t\t\t\t\tname = noble_family_name\n"
           "\t\t\t\t\t\ttier = county\n"
           "\t\t\t\t\t\tarticle = DEFAULT_TITLE_NAME_ARTICLE\n"
           "\t\t\t\t\t\tgovernment = administrative_government\n"
           "\t\t\t\t\t\tliege = this\n"
           "\t\t\t\t\t\tsave_scope_as = w20c_family_title\n"
           "\t\t\t\t\t}\n"
           "\t\t\t\t}\n"
           "\t\t\t\tchange_government = w20c_civil_government\n"
           "\t\t\t}\n"
           "\t\t\tif = {\n\t\t\t\tlimit = { scope:w20c_office = { has_variable = w20c_rule } }\n"
           "\t\t\t\tswitch = {\n\t\t\t\t\ttrigger = scope:w20c_office.var:w20c_rule\n"]
    out += [f"\t\t\t\t\tflag:{kind} = {{ w20c_set_law = {{ LAW = {key} }} }}\n" for kind, (key, _, _) in RULES.items()]
    out.append("\t\t\t\t}\n\t\t\t}\n\t\t\tif = {\n\t\t\t\tlimit = { scope:w20c_office = { has_variable = w20c_left } }\n"
               "\t\t\t\tswitch = {\n\t\t\t\t\ttrigger = scope:w20c_office.var:w20c_left\n")
    out += [f"\t\t\t\t\t{n} = {{ w20c_set_law = {{ LAW = w20c_term_{n} }} }}\n" for n in TERMS]
    out.append("\t\t\t\t}\n\t\t\t}\n\t\t\tif = {\n\t\t\t\tlimit = {\n\t\t\t\t\tscope:w20c_office = { has_variable = w20c_again }\n\t\t\t\t\tNOT = { has_character_flag = w20c_retires }\n\t\t\t\t}\n"
               "\t\t\t\tadd_character_flag = w20c_may_run_again\n\t\t\t}\n"
               "\t\t\telse_if = {\n\t\t\t\tlimit = { has_character_flag = w20c_may_run_again }\n\t\t\t\tremove_character_flag = w20c_may_run_again\n\t\t\t}\n"
               "\t\t\tif = {\n\t\t\t\tlimit = { scope:w20c_office = { has_variable = w20c_style } }\n"
               "\t\t\t\tswitch = {\n\t\t\t\t\ttrigger = scope:w20c_office.var:w20c_style\n")
    keys = sorted({state_key(r) for r in styles})
    out += [f"\t\t\t\t\tflag:{k} = {{ w20c_set_law = {{ LAW = {k} }} }}\n" for k in keys]
    out.append("\t\t\t\t}\n\t\t\t}\n\t\t}\n\t}\n}\n\n"
               "# Title scope. Keep at least three politicians in the running for an elected office.\n"
               "w20c_refill_candidates_effect = {\n\tif = {\n\t\tlimit = {\n\t\t\texists = holder\n\t\t\tvar:w20c_rule ?= flag:office\n"
               "\t\t\tNOT = { any_claimant = { count >= 3 is_adult = yes is_incapable = no is_imprisoned = no NOT = { this = prev.holder } } }\n\t\t}\n"
               "\t\tsave_scope_as = w20c_office\n\t\tholder = {\n\t\t\tsave_scope_as = w20c_president\n"
               "\t\t\tordered_courtier = {\n\t\t\t\tmax = 2\n\t\t\t\tcheck_range_bounds = no\n"
               "\t\t\t\tlimit = {\n\t\t\t\t\tis_male = yes\n\t\t\t\t\tis_adult = yes\n\t\t\t\t\tage < 72\n\t\t\t\t\tis_incapable = no\n\t\t\t\t\tis_imprisoned = no\n"
               "\t\t\t\t\tNOT = { is_close_family_of = scope:w20c_president }\n\t\t\t\t\tNOT = { has_claim_on = scope:w20c_office }\n"
               "\t\t\t\t\tculture = { has_same_culture_heritage = scope:w20c_president.culture }\n\t\t\t\t}\n"
               "\t\t\t\torder_by = {\n\t\t\t\t\tvalue = prestige\n\t\t\t\t\tadd = { value = diplomacy multiply = 40 }\n\t\t\t\t}\n"
               "\t\t\t\tadd_unpressed_claim = scope:w20c_office\n\t\t\t}\n\t\t}\n\t}\n}\n\n"
               "# Title scope. A ruling family of whom history gives no heir gets a young kinsman, so that the line goes on.\n"
               "w20c_ensure_heir_effect = {\n\tif = {\n\t\tlimit = {\n\t\t\texists = holder.house\n\t\t\tOR = { var:w20c_rule ?= flag:men var:w20c_rule ?= flag:house var:w20c_rule ?= flag:any }\n"
               "\t\t\tholder = {\n\t\t\t\tis_male = yes\n\t\t\t\tage >= 20\n"
               "\t\t\t\tNOT = { any_close_or_extended_family_member = { is_male = yes is_alive = yes dynasty = prev.dynasty } }\n\t\t\t}\n"
               "\t\t\tNOT = { any_claimant = { is_alive = yes OR = { has_character_flag = w20c_candidate_1 has_character_flag = w20c_candidate_2 } } }\n\t\t}\n"
               "\t\tholder = {\n\t\t\tsave_scope_as = w20c_head\n\t\t\tcreate_character = {\n\t\t\t\tlocation = scope:w20c_head.capital_province\n"
               "\t\t\t\tgender = male\n\t\t\t\tage = { 1 16 }\n\t\t\t\tculture = scope:w20c_head.culture\n\t\t\t\tfaith = scope:w20c_head.faith\n"
               "\t\t\t\tdynasty_house = scope:w20c_head.house\n\t\t\t\tfather = scope:w20c_head\n\t\t\t\tsave_scope_as = w20c_son\n\t\t\t}\n\t\t\tscope:w20c_son = { add_character_flag = w20c_kinsman }\n"
               "\t\t}\n\t}\n}\n\n"
               "# A president's family has no claim to his office. When a player holds one and has no family in the\n"
               "# game, a child keeps the family title, so that the campaign does not end with him.\n"
               "w20c_player_family_effect = {\n\tevery_player = {\n\t\tif = {\n\t\t\tlimit = {\n\t\t\t\tis_ruler = yes\n\t\t\t\texists = house\n"
               "\t\t\t\tage >= 20\n\t\t\t\tNOT = { exists = player_heir }\n\t\t\t}\n\t\t\tsave_scope_as = w20c_head\n"
               + "".join(f"\t\t\t{word} = {{\n\t\t\t\tlimit = {{ {limit} }}\n\t\t\t\tw20c_player_child = {{ PARENT = {parent} YOUNG = {a} OLD = {b} }}\n\t\t\t}}\n"
                         for word, limit, parent, a, b in (("if", "is_male = yes age >= 42", "father", 17, 22), ("else_if", "is_male = yes", "father", 1, 3),
                                                           ("else_if", "age >= 42", "mother", 17, 22), ("else_if", "age >= 20", "mother", 1, 3)))
               + "\t\t}\n\t}\n}\n\n"
               "w20c_player_child = {\n\tcreate_character = {\n\t\tlocation = scope:w20c_head.location\n\t\tgender = male\n\t\tage = { $YOUNG$ $OLD$ }\n"
               "\t\tculture = scope:w20c_head.culture\n\t\tfaith = scope:w20c_head.faith\n\t\tdynasty_house = scope:w20c_head.house\n"
               "\t\t$PARENT$ = scope:w20c_head\n\t\tsave_scope_as = w20c_child\n\t}\n"
               "\tif = {\n\t\tlimit = { NOT = { scope:w20c_child = { is_courtier_of = scope:w20c_head } } }\n\t\tadd_courtier = scope:w20c_child\n\t}\n}\n\n"
               "w20c_term = {\n\ttitle:$TITLE$ = {\n\t\tset_variable = { name = w20c_term value = $YEARS$ }\n"
               "\t\tset_variable = { name = w20c_left value = $LEFT$ }\n\t\tset_variable = { name = w20c_until value = $UNTIL$ }\n\t}\n}\n\n"
               "# Title scope. A full term begins this year.\n"
               "w20c_new_term_effect = {\n\tif = {\n\t\tlimit = { has_variable = w20c_term }\n"
               "\t\tset_variable = { name = w20c_left value = var:w20c_term }\n"
               "\t\tset_variable = { name = w20c_until value = { value = current_year add = var:w20c_term } }\n\t}\n}\n\n"
               "# Title scope, every January. CK3 forgets the length of a term outside its own republics, so the\n"
               "# year is kept here. The election decides who follows, or whether the holder stays.\n"
               "w20c_end_term_effect = {\n\tif = {\n\t\tlimit = {\n\t\t\texists = holder\n\t\t\thas_variable = w20c_until\n\t\t\tvar:w20c_until <= current_year\n"
               "\t\t\tholder = { has_realm_law = w20c_office_succession_law primary_title = prev }\n\t\t}\n"
               "\t\tw20c_new_term_effect = yes\n\t\tw20c_take_office_effect = yes\n\t\tholder = { end_elective_term = yes }\n\t}\n}\n\n"
               "w20c_office = {\n\ttitle:$TITLE$ = {\n\t\tset_variable = { name = w20c_rule value = flag:$RULE$ }\n"
               "\t\tadd_to_global_variable_list = { name = w20c_offices target = this }\n\t}\n}\n\n"
               "w20c_candidate = {\n\tcharacter:$WHO$ ?= {\n\t\tif = {\n\t\t\tlimit = { is_alive = yes }\n"
               "\t\t\tadd_character_flag = w20c_candidate_$PLACE$\n\t\t\tif = {\n\t\t\t\tlimit = { NOT = { has_claim_on = title:$TITLE$ } NOT = { has_title = title:$TITLE$ } }\n"
               "\t\t\t\tadd_unpressed_claim = title:$TITLE$\n\t\t\t}\n\t\t}\n\t}\n}\n\n"
               "w20c_succession_start_effect = {\n")
    for y in YEARS:
        out.append(f"\tif = {{\n\t\tlimit = {{ game_start_date = {y}.1.1 }}\n")
        for (t, year), (kind, term, heirs) in sorted(found.items()):
            if year != y:
                continue
            out.append(f"\t\tw20c_office = {{ TITLE = {t} RULE = {kind} }}\n")
            if term:
                first = left.get((t, y), int(term))
                out.append(f"\t\tw20c_term = {{ TITLE = {t} YEARS = {term} LEFT = {first} UNTIL = {y + first} }}\n")
            if kind == "house" and (t, y) in daughters:
                out.append(f"\t\ttitle:{t} = {{ set_variable = w20c_daughters }}\n")
            if (t, y) in RETIRING:
                out.append(f"\t\ttitle:{t}.holder = {{ add_character_flag = w20c_retires }}\n")
            if (t, y) in AGAIN:
                out.append(f"\t\ttitle:{t} = {{ set_variable = w20c_again }}\n")
            if kind in ("office", "house"):
                out += [f"\t\tw20c_candidate = {{ TITLE = {t} WHO = {h} PLACE = {i} }}\n" for i, h in enumerate(heirs, 1)]
        for r in styles:
            if r["year"] == str(y):
                out.append(f"\t\ttitle:{r['title']} = {{ set_variable = {{ name = w20c_style value = flag:{state_key(r)} }} }}\n")
        out.append("\t}\n")
    out.append("\tevery_in_global_list = {\n\t\tvariable = w20c_offices\n\t\tw20c_take_office_effect = yes\n\t}\n"
               "\tevery_in_global_list = {\n\t\tvariable = w20c_offices\n\t\tw20c_ensure_heir_effect = yes\n\t}\n"
               "\tevery_in_global_list = {\n\t\tvariable = w20c_offices\n\t\tlimit = { OR = { var:w20c_rule = flag:office var:w20c_rule = flag:house } }\n"
               "\t\tw20c_refill_candidates_effect = yes\n\t\tevery_elector = { recalculate_succession_election_vote = yes }\n\t}\n}\n\n")
    out.append(pacts())
    return "".join(out)


def pacts():
    """Alliances outlive the men who signed them. They end when the partners fight each other."""
    out = ["# Both titles held by independent rulers who are not yet allied and not at war.\n"
           "w20c_alliance = {\n\tif = {\n\t\tlimit = {\n\t\t\tNOT = { has_global_variable = w20c_ended_$PACT$ }\n"
           "\t\t\texists = title:$A$.holder\n\t\t\texists = title:$B$.holder\n\t\t\tNOT = { title:$A$.holder = title:$B$.holder }\n"
           "\t\t\ttitle:$A$.holder = { is_independent_ruler = yes }\n\t\t\ttitle:$B$.holder = { is_independent_ruler = yes }\n\t\t}\n"
           "\t\tif = {\n\t\t\tlimit = { title:$A$.holder = { is_at_war_with = title:$B$.holder } }\n"
           "\t\t\tset_global_variable = w20c_ended_$PACT$\n\t\t}\n"
           "\t\telse_if = {\n\t\t\tlimit = { NOT = { title:$A$.holder = { is_allied_to = title:$B$.holder } } }\n"
           "\t\t\ttitle:$A$.holder = {\n\t\t\t\tcreate_alliance = {\n\t\t\t\t\ttarget = title:$B$.holder\n"
           "\t\t\t\t\tallied_through_owner = title:$A$.holder\n\t\t\t\t\tallied_through_target = title:$B$.holder\n\t\t\t\t}\n\t\t\t}\n\t\t}\n\t}\n}\n\n"
           "w20c_feeling = {\n\tif = {\n\t\tlimit = {\n\t\t\texists = title:$A$.holder\n\t\t\texists = title:$B$.holder\n"
           "\t\t\tNOT = { title:$A$.holder = title:$B$.holder }\n"
           "\t\t\tNOT = { title:$A$.holder = { has_opinion_modifier = { target = title:$B$.holder modifier = $MOOD$ } } }\n\t\t}\n"
           "\t\ttitle:$A$.holder = { add_opinion = { target = title:$B$.holder modifier = $MOOD$ } }\n"
           "\t\ttitle:$B$.holder = { add_opinion = { target = title:$A$.holder modifier = $MOOD$ } }\n\t}\n}\n\n"
           "# Run at the start, every January and whenever one of these states changes hands.\nw20c_pacts_effect = {\n"]
    rows = table("pacts.csv")
    for y in YEARS:
        out.append(f"\tif = {{\n\t\tlimit = {{ game_start_date = {y}.1.1 }}\n")
        for i, r in enumerate(rows):
            if r["year"] != str(y):
                continue
            pair = f"A = {r['title_a']} B = {r['title_b']}"
            if r["kind"] == "alliance":
                out.append(f"\t\tw20c_alliance = {{ {pair} PACT = {i} }} # {r['name']}\n")
            mood = {"alliance": "w20c_allied_states", "guarantee": "w20c_friendly_states", "entente": "w20c_friendly_states",
                    "rivalry": "w20c_rival_states"}[r["kind"]]
            out.append(f"\t\tw20c_feeling = {{ {pair} MOOD = {mood} }} # {r['name']}\n")
        out.append("\t}\n")
    out.append("}\n\n# scope:war, scope:attacker and scope:defender. A power that has promised protection comes to help.\n"
               "w20c_guarantee = {\n\tif = {\n\t\tlimit = {\n\t\t\tscope:defender = title:$WARD$.holder\n\t\t\texists = title:$POWER$.holder\n"
               "\t\t\ttitle:$POWER$.holder = {\n\t\t\t\tis_independent_ruler = yes\n\t\t\t\tNOR = {\n\t\t\t\t\tthis = scope:attacker\n\t\t\t\t\tthis = scope:defender\n"
               "\t\t\t\t\tthis = scope:attacker.top_liege\n\t\t\t\t\tis_at_war_with = scope:defender\n\t\t\t\t\tis_allied_to = scope:attacker\n\t\t\t\t}\n"
               "\t\t\t\tis_ai = yes\n\t\t\t}\n\t\t}\n\t\tscope:war = { add_defender = title:$POWER$.holder }\n\t}\n}\n\nw20c_guarantees_effect = {\n")
    for y in YEARS:
        out.append(f"\tif = {{\n\t\tlimit = {{ game_start_date = {y}.1.1 }}\n")
        for r in rows:
            if r["year"] == str(y) and r["kind"] == "guarantee" and r["defends"]:
                foe = r["against"]
                call = f"w20c_guarantee = {{ WARD = {r['title_b'] if r['direction'] == r['title_a'] else r['title_a']} POWER = {r['direction']} }}"
                if foe:
                    call = f"if = {{ limit = {{ OR = {{ " + " ".join(f"scope:attacker.top_liege = title:{f}.holder" for f in foe.split()) + f" }} }} {call} }}"
                out.append(f"\t\t{call} # {r['name']}\n")
        out.append("\t}\n")
    return "".join(out) + "}\n"


OPINION = """w20c_allied_states = {
	opinion = 30
	years = 10
}

w20c_friendly_states = {
	opinion = 15
	years = 10
}

w20c_rival_states = {
	opinion = -35
	years = 10
}
"""

ACTION = """# Rules of succession and the pacts between states.
on_game_start = { on_actions = { w20c_succession_start } }
yearly_global_pulse = { on_actions = { w20c_succession_yearly } }
on_title_gain = { on_actions = { w20c_office_gained } }
quarterly_playable_pulse = { on_actions = { w20c_player_family } }
on_death = { on_actions = { w20c_player_succession } }
on_war_started = { on_actions = { w20c_guarantees } }

w20c_succession_start = {
	trigger = {
		OR = {
			game_start_date = 1901.1.1
			game_start_date = 1929.1.1
		}
		NOT = { has_global_variable = w20c_succession_started }
	}
	effect = {
		set_global_variable = w20c_succession_started
		w20c_succession_start_effect = yes
		w20c_capitals_effect = yes
		w20c_pacts_effect = yes
	}
}

w20c_succession_yearly = {
	trigger = { has_global_variable = w20c_succession_started }
	effect = {
		every_in_global_list = {
			variable = w20c_offices
			limit = { exists = holder holder = { is_ai = yes } }
			w20c_take_office_effect = yes
			w20c_refill_candidates_effect = yes
		}
		every_in_global_list = {
			variable = w20c_offices
			limit = { has_variable = w20c_until }
			w20c_end_term_effect = yes
		}
		w20c_pacts_effect = yes
		w20c_player_family_effect = yes
	}
}

# A player may take over somebody else at any time.
w20c_player_family = {
	trigger = {
		is_ai = no
		has_global_variable = w20c_succession_started
	}
	effect = {
		w20c_player_family_effect = yes
		primary_title ?= {
			if = {
				limit = { has_variable = w20c_term }
				w20c_take_office_effect = yes
			}
		}
	}
}

# root is about to die. CK3 passes over an heir who already governs something, and would end a
# player's campaign. When the crown stays in his dynasty, he goes on as the man who gets it.
w20c_player_succession = {
	trigger = {
		is_ai = no
		has_global_variable = w20c_succession_started
		exists = primary_title
		primary_title = {
			has_variable = w20c_rule
			NOR = {
				var:w20c_rule = flag:office
				var:w20c_rule = flag:sent
				var:w20c_rule = flag:reborn
			}
		}
	}
	effect = {
		# Only his own dynasty may follow a player, so the votes are counted again.
		if = {
			limit = { primary_title = { var:w20c_rule = flag:house } }
			primary_title = { every_elector = { recalculate_succession_election_vote = yes } }
		}
		if = {
			limit = {
				exists = primary_title.current_heir
				primary_title.current_heir = { is_ai = yes }
				primary_title.current_heir.dynasty ?= dynasty
				NOT = { player_heir ?= primary_title.current_heir }
			}
			primary_title.current_heir = { save_scope_as = w20c_next }
			set_player_character = scope:w20c_next
		}
	}
}

# root is the new holder, scope:title the title.
w20c_office_gained = {
	trigger = {
		has_global_variable = w20c_succession_started
		scope:title = { OR = { has_variable = w20c_rule has_variable = w20c_style } }
	}
	effect = {
		# An old president has had his turn. Where the office goes round every year, he may come back.
		if = {
			limit = {
				scope:title = { var:w20c_rule ?= flag:office }
				exists = scope:previous_holder
				NOT = { scope:previous_holder = root }
				scope:previous_holder = { is_alive = yes }
			}
			if = {
				limit = { scope:title = { var:w20c_term ?= 1 } }
				scope:previous_holder = {
					remove_character_flag = w20c_retires
					add_character_flag = w20c_former
					if = {
						limit = { NOT = { has_claim_on = scope:title } }
						add_unpressed_claim = scope:title
					}
				}
			}
			else_if = {
				limit = { scope:previous_holder = { has_claim_on = scope:title } }
				scope:previous_holder = { remove_claim = scope:title }
			}
		}
		scope:title = {
			w20c_new_term_effect = yes
			w20c_take_office_effect = yes
			w20c_refill_candidates_effect = yes
		}
		# CK3 has just taken the family title of the man who left office. Found it again under his
		# successor, so that he lives on as the head of his family. With another government than the
		# successor's, CK3 would take it once more as soon as the capital changes hands.
		if = {
			limit = {
				has_dlc_feature = roads_to_power
				exists = scope:previous_holder
				scope:title = { var:w20c_rule ?= flag:office }
				scope:previous_holder = {
					is_alive = yes
					is_ruler = no
					is_house_head = yes
				}
			}
			save_scope_as = w20c_successor
			scope:previous_holder = {
				give_noble_family_title = {
					name = noble_family_name
					tier = county
					article = DEFAULT_TITLE_NAME_ARTICLE
					government = w20c_civil_government
					liege = scope:w20c_successor
					save_scope_as = w20c_family_title
				}
				domicile ?= { set_up_domicile_estate_effect = yes }
			}
		}
		if = {
			limit = { root.highest_held_title_tier >= tier_kingdom root = { is_independent_ruler = yes } }
			w20c_pacts_effect = yes
		}
	}
}

w20c_guarantees = {
	trigger = { has_global_variable = w20c_succession_started }
	effect = { w20c_guarantees_effect = yes }
}
"""


def capitals(years):
    """CK3 gives a title the capital of its medieval namesake. Set the real ones."""
    out = ["\n# A head of state who holds his capital lives there.\n"
           "w20c_seat = {\n\tif = {\n\t\tlimit = {\n\t\t\texists = title:$TITLE$.holder\n\t\t\ttitle:$TITLE$.holder = {\n"
           "\t\t\t\tprimary_title = title:$TITLE$\n\t\t\t\thas_title = title:$COUNTY$\n\t\t\t\tNOT = { capital_county ?= title:$COUNTY$ }\n\t\t\t}\n\t\t}\n"
           "\t\ttitle:$TITLE$.holder = { set_realm_capital = title:$COUNTY$ }\n\t}\n}\n",
           "\nw20c_capitals_effect = {\n"]
    for y in YEARS:
        r, done = years[y], {}
        for o, t in r.top.items():
            seat = r.seats.get(t)
            if seat:
                done[t] = seat
        homes = r.plan.seats(r.heads)
        for n in r.plan.nodes:
            if n.rank < 4 and r.holder[n.title] != "0":
                done[n.title] = min(homes[id(n)], key=lambda c: c != r.plan.seat(n)) if id(n) in homes else r.plan.seat(n)
                if n.core:
                    done[n.core] = done[n.title]
        for row in table("capitals.csv"):
            if row["year"] == str(y) and row["title"] in r.top.values() and row["change"] == "yes" and row["county"]:
                done[row["title"]] = row["county"]
        out.append(f"\tif = {{\n\t\tlimit = {{ game_start_date = {y}.1.1 }}\n")
        out += [f"\t\ttitle:{t} = {{ set_capital_county = title:{c} }}\n" for t, c in sorted(done.items())]
        out += [f"\t\tw20c_seat = {{ TITLE = {t} COUNTY = {done[t]} }}\n" for t in sorted(r.top.values()) if t in done]
        out.append("\t}\n")
    return "".join(out) + "}\n"


def outputs(years):
    words = {}
    for key, name, text in RULES.values():
        words[key], words[key + "_desc"] = name, text
    for n in TERMS:
        words[f"w20c_term_{n}"] = "Term of One Year" if n == 1 else f"Term of {n} Years"
        words[f"w20c_term_{n}_desc"] = "The office is filled anew when the term ends."
    words |= {"w20c_allied_states": "Allied States", "w20c_friendly_states": "Friendly States", "w20c_rival_states": "Rival States",
              "w20c_office_election": "Election to Office", "w20c_house_election": "Choice of the House",
              "w20c_office_election_candidates": "Politicians of the Day",
              "w20c_office_election_candidates_tooltip": "Politicians with a claim to the office can stand. A holder may stand again where the law of the land lets him. His family cannot.",
              "w20c_office_election_electors": "Members and Governors",
              "w20c_office_election_electors_tooltip": "The holder and his [vassals|E] vote. Governors of foreign peoples have no vote.",
              "w20c_house_election_candidates": "Men of the House",
              "w20c_house_election_candidates_tooltip": "Kinsmen of the ruler can follow him. His own sons come first, then the heir of the time.",
              "w20c_house_election_electors": "The Ruler and His Great Men",
              "w20c_house_election_electors_tooltip": "The ruler and his [vassals|E] vote."}
    return {LAWS: laws(), ELECTIONS: ELECTION, POOLS: POOL, EFFECTS: effects(years) + capitals(years), OPINIONS: OPINION, ACTIONS: ACTION,
            ENGLISH: "l_english:\n" + "".join(f' {k}:0 "{v}"\n' for k, v in sorted(words.items()))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true")
    options = parser.parse_args()
    changed = 0
    for path, text in outputs(build()[1]).items():
        data = ("\ufeff" + text).encode()
        if not path.is_file() or path.read_bytes() != data:
            changed += 1
            if options.write:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
    print(f"{changed} files {'written' if options.write else 'differ'}")
