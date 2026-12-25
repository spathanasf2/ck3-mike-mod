"""Check that a computer-run government works through its business, and its successors."""
import argparse
from pathlib import Path

from .campaign_probe import Scenario

BALDWIN, CHAMBERLAIN, MACDONALD = "1300000373", "1300000339", "1300000358"
CHURCHILL = "1300000394"
GEORGE, VICTORIA = "1300000259", "1300000190"
CHURCHILL_TITLE = "c_nf_w20c_1929_194"
CROWN = "title:e_britannia.holder"
STATE = "title:e_britannia"


def names(label):
    """Print the names a player would read. The run does not judge them."""
    return (f'debug_log = "W20C_NAME {label} [GetTitleByKey(\'e_britannia\').GetName] / '
            f'[GetTitleByKey(\'e_britannia\').GetHolder.GetNameNoTooltip]"')


def premier(person):
    return (f"{CROWN} = {{ has_diarchy_type = w20c_premiership diarch = character:{person} }} "
            f"character:{person} = {{ w20c_parliament_premier_trigger = yes }}")


def calendar():
    """No player at all. Every division must come from the ordinary pulse."""
    test = Scenario("Government timetable", player=None)
    check = test.expect
    # These steps wait on Baldwin for a year. He is 61 and can die of old age,
    # which would lose them, so spare him.
    test.step(f"""{names("January")}
        character:{BALDWIN} = {{ add_trait = immortal }}
        {check("Baldwin in office", premier(BALDWIN))}
        {check("forty members", f"{CROWN} = {{ any_vassal = {{ count = 40 w20c_elector_trigger = yes }} }}")}
    """)
    test.step(check("winter left to the player", f"""current_date < 1929.3.1 {STATE} = {{
        NOR = {{ has_variable = w20c_supply_closed has_variable = w20c_bill_closed has_variable = w20c_estimates_id }} }}"""), days=57)
    test.step(check("supply put to the House", f"""current_date < 1929.7.1
        {STATE} = {{ has_variable = w20c_supply_closed has_variable = w20c_vote_01 }}"""), days=116)
    test.step(check("Roads bill put to the House", f"{STATE} = {{ has_variable = w20c_bill_closed has_variable = w20c_bill_passed }}")
              + check("no lasting dispute", f"{STATE} = {{ NOT = {{ has_variable = w20c_confidence_pending }} }}")
              + check("Act and works agree", f"""{STATE} = {{ OR = {{
                    NOT = {{ has_variable = w20c_roads_act }} has_variable = w20c_order_closed }} }}"""), days=183)
    return test


def member():
    """Churchill's letters. They pause a headless game, so nothing here waits."""
    test = Scenario("Member's letters", player=CHURCHILL_TITLE, root=CHURCHILL)
    test.letters = True
    check = test.expect
    test.step(f"""
        {check("member", "is_ai = no w20c_elector_trigger = yes w20c_parliament_premier_trigger = no")}
        {CROWN} = {{ w20c_crown_business_effect = yes }}
        {check("nothing in January", f"{STATE} = {{ NOR = {{ has_variable = w20c_estimates_id has_variable = w20c_division_day }} }}")}
        w20c_parliament_ministry_effect = yes
        scope:proposer = {{ w20c_table_roads_effect = yes }}
        {check("debate opened", "w20c_debate_active_trigger = yes")}
        {STATE} = {{ w20c_end_debate_effect = yes set_variable = w20c_confidence_pending }}
        {CROWN} = {{ trigger_event = w20cbusiness.5 }}
    """)
    test.step(f"""
        {check("motion booked", f"w20c_estimates_active_trigger = yes {STATE} = {{ var:w20c_estimates_kind = 2 }}")}
        {check("can commit", "w20c_can_declare_confidence_trigger = yes")}
        w20c_declare_confidence_effect = {{ LIST = w20c_confidence_voice_noes }}
        {check("committed", "w20c_can_declare_confidence_trigger = no")}
        {STATE} = {{ save_scope_value_as = {{ name = w20c_estimates_session value = var:w20c_estimates_id }} }}
        {STATE} = {{ var:w20c_estimates_premier = {{ trigger_event = w20cestimates.1 }} }}
    """, days=0)
    test.step(f"""
        {check("motion decided", f"{STATE} = {{ NOT = {{ has_variable = w20c_confidence_pending }} has_variable = w20c_confidence_result var:w20c_motion_03 = 2 }}")}
        {check("still Churchill", f"is_ai = no this = character:{CHURCHILL}")}
    """, days=0)
    return test


def successors():
    """Each absence brings in a leader who can serve, and never a second one."""
    test = Scenario("Successors", player=None, root=CHURCHILL)
    check = test.expect
    test.step(f"""
        {check("Baldwin", premier(BALDWIN))}
        character:{BALDWIN} = {{ add_trait = incapable }}
        {check("cannot serve", f"character:{BALDWIN} = {{ w20c_parliament_premier_trigger = no }}")}
        {CROWN} = {{ w20c_government_business_effect = yes }}
    """)
    test.step(f"""
        {check("Chamberlain", premier(CHAMBERLAIN))}
        {CROWN} = {{ w20c_government_business_effect = yes }}
    """, days=3)
    test.step(f"""
        {check("one change", f"{STATE} = {{ var:w20c_ministry_term = 2 }}")}
        {STATE} = {{ w20c_parliament_replace_effect = yes }}
        {check("kept", f"{STATE} = {{ has_variable = w20c_ministry_kept has_variable = w20c_alternate_ministry }}")}
    """, days=3)
    test.step(f"""
        {check("Chamberlain stays", premier(CHAMBERLAIN))}
        character:{CHAMBERLAIN} = {{ death = {{ death_reason = death_natural_causes }} }}
    """, days=2)
    # January's House has no Labour premier to offer. Nothing should loop.
    test.step(f"""
        {check("vacant", f"{CROWN} = {{ has_active_diarchy = no }} character:{MACDONALD} = {{ w20c_parliament_premier_trigger = no }}")}
        {STATE} = {{ set_variable = {{ name = w20c_new_house value = 1 }} }}
        {CROWN} = {{ w20c_government_business_effect = yes }}
    """, days=4)
    test.step(check("MacDonald", premier(MACDONALD)), days=3)
    return test


def accession():
    """The heir takes a regnal name, the ministry and any dated handover."""
    test = Scenario("Accession", player=None, root=CHURCHILL)
    check = test.expect
    # Only a player can book the handover, so seed that one request.
    test.step(f"""
        {STATE} = {{ set_variable = {{ name = w20c_election_requested value = 1 }} }}
        {names("George")}
        character:{GEORGE} = {{ death = {{ death_reason = death_natural_causes }} }}
    """)
    test.step(f"""
        {names("Edward")}
        {check("Edward", f"{CROWN} = {{ this = character:1300000560 }}")}
        {check("ministry survives", premier(BALDWIN))}
        {check("booking survives", f"{STATE} = {{ has_variable = w20c_election_requested }}")}
        {check("forty members", f"{CROWN} = {{ any_vassal = {{ count = 40 w20c_elector_trigger = yes }} }}")}
    """, days=4)
    test.step(check("handover waits", f"current_date < 1929.6.5 {STATE} = {{ NOT = {{ has_variable = w20c_new_house }} }}"), days=149)
    test.step(check("handover follows the new King", f"{STATE} = {{ has_variable = w20c_new_house }} {premier(MACDONALD)}"), days=6)
    return test


def audience():
    """A player on the throne is asked. Nothing is spent or voted without them."""
    test = Scenario("Royal audience", player="e_britannia", root=GEORGE)
    test.letters = True
    check = test.expect
    test.step(f"""
        {check("Crown", "is_ai = no w20c_audience_trigger = yes w20c_audience_supply_trigger = yes w20c_audience_roads_trigger = yes")}
        w20c_government_business_effect = yes
    """)
    test.step(f"""
        {check("asked once", f"{STATE} = {{ has_variable = w20c_audience_rest }} w20c_audience_trigger = no")}
        {check("nothing decided", f"{STATE} = {{ NOR = {{ has_variable = w20c_supply_closed has_variable = w20c_bill_closed has_variable = w20c_estimates_id }} }}")}
        w20c_parliament_ministry_effect = yes
        scope:proposer = {{ w20c_table_roads_effect = yes }}
        {check("bill tabled for the King", "w20c_debate_active_trigger = yes")}
    """, days=0)
    return test


def victoria():
    """1901 has the audience, without any Roads papers."""
    test = Scenario("Victoria's audience", player="e_britannia", root=VICTORIA, year=1901)
    test.letters = True
    check = test.expect
    test.step(f"""{names("Victoria")}
        {check("Crown", "is_ai = no w20c_audience_trigger = yes w20c_audience_roads_trigger = no w20c_audience_works_trigger = no")}
        w20c_government_business_effect = yes
    """)
    test.step(check("asked once", f"{STATE} = {{ has_variable = w20c_audience_rest }} w20c_audience_trigger = no"), days=0)
    return test


def early():
    """The 1901 ministry and Crown both find a successor."""
    test = Scenario("1901 successors", player=None, root="1300000054", year=1901)
    check = test.expect
    test.step(f"""
        w20c_parliament_ministry_effect = yes
        {check("Salisbury", "scope:proposer = { this = character:1300000174 }")}
        character:1300000174 = {{ death = {{ death_reason = death_natural_causes }} }}
    """)
    test.step(f"""
        w20c_parliament_ministry_effect = yes
        {check("Balfour", f"scope:proposer = {{ this = character:1300000022 }} {STATE} = {{ has_variable = w20c_alternate_ministry }}")}
        {CROWN} = {{ death = {{ death_reason = death_natural_causes }} }}
    """, days=4)
    test.step(f"""{names("Edward")}
        {check("Edward", f"{CROWN} = {{ this = character:1300000054 }}")}
    """, days=3)
    return test


def crown_line(year, root, people, kingdoms):
    """Each sovereign in turn leaves every British kingdom to one heir, under a regnal name."""
    test = Scenario(f"Line of succession {year}", player=None, root=root, year=year)
    check = test.expect
    whole = " ".join(f"title:{key} = {{ holder = {CROWN} }}" for key in kingdoms)
    for n, (person, name) in enumerate(people):
        test.names[f"reign{n}"] = name
        end = (f"character:{person} = {{ death = {{ death_reason = death_natural_causes }} }}"
               if n + 1 < len(people) else "")
        test.step(f"""{names(f"reign{n}")}
            {check(name, f"{CROWN} = {{ this = character:{person} has_realm_law = single_heir_succession_law }}")}
            {check(name + " whole", whole)}
            {end}""", days=3 if n else 1)
    return test


def disputes():
    """No dispute outlives its fortnight, whatever else is booked and whoever reigns."""
    test = Scenario("Disputed ministries", player=None, root=CHURCHILL)
    check = test.expect
    booked = f"w20c_estimates_active_trigger = yes {STATE} = {{ var:w20c_estimates_kind = 2 }}"
    settled = (f"w20c_estimates_active_trigger = no {STATE} = {{ has_variable = w20c_confidence_result "
               f"NOT = {{ has_variable = w20c_confidence_pending }} }}")
    dispute = f"{STATE} = {{ set_variable = {{ name = w20c_confidence_pending value = 1 }} }}"
    # Keep other business off the floor. The sovereign dies during the dispute.
    test.step(f"""
        character:{CHURCHILL} = {{ add_trait = immortal }}
        {STATE} = {{
            set_variable = {{ name = w20c_supply_closed value = 1 years = 1 }}
            set_variable = {{ name = w20c_bill_closed value = 1 years = 1 }}
        }}
        {dispute}
        character:{GEORGE} = {{ death = {{ death_reason = death_natural_causes }} }}
    """)
    test.step(check("new reign hears the motion", booked), days=16)
    test.step(check("settled under Edward", settled), days=8)
    # The June handover is booked, and the last May date has passed.
    test.step(f"""
        {check("late May", "current_date >= 1929.5.28 current_date < 1929.6.5")}
        {STATE} = {{ remove_variable = w20c_confidence_result set_variable = {{ name = w20c_election_requested value = 1 }}
            holder = {{ trigger_event = {{ id = w20celection.2 days = 1 }} }} }}
        {dispute}
        w20c_prompt_confidence_effect = yes
    """, days=125)
    test.step(check("motion goes ahead", booked)
              + check("handover waits", f"{STATE} = {{ NOT = {{ has_variable = w20c_new_house }} }}"), days=16)
    test.step(check("settled in June", settled), days=8)
    test.step(check("handover follows", f"{STATE} = {{ has_variable = w20c_new_house }} {premier(MACDONALD)}"), days=3)
    return test


def resigns():
    """A Conservative who steps down in the new House hands over to a leader who can serve."""
    test = Scenario("Voluntary resignations", player=None, root=CHURCHILL)
    check = test.expect
    leads = lambda person: f"character:{person} = {{ w20c_parliament_premier_trigger = yes }}"
    leave = lambda person: (f"{STATE} = {{ if = {{ limit = {{ has_variable = w20c_resignation_closed }} "
                            f"remove_variable = w20c_resignation_closed }} }}\n"
                            f"character:{person} = {{ w20c_parliament_step_down_effect = yes }}")
    test.step(f"""
        {leave(BALDWIN)}
        {check("Chamberlain in January", leads(CHAMBERLAIN))}
        {leave(CHAMBERLAIN)}
        {check("Baldwin again", leads(BALDWIN))}
        {STATE} = {{ w20c_return_members_effect = yes w20c_first_labour_ministry_effect = yes }}
        {check("MacDonald", leads(MACDONALD))}
        {leave(MACDONALD)}
        {check("Baldwin's minority", leads(BALDWIN))}
        {leave(BALDWIN)}
        {check("Chamberlain comes first", leads(CHAMBERLAIN))}
        {leave(CHAMBERLAIN)}
        character:{CHAMBERLAIN} = {{ add_trait = incapable }}
        {leave(BALDWIN)}
        {check("MacDonald is sent for", leads(MACDONALD))}
        character:{MACDONALD} = {{ add_trait = incapable }}
        {STATE} = {{ remove_variable = w20c_labour_ministry }}
        {leave(BALDWIN)}
        {check("nobody else", leads(BALDWIN) + f" {STATE} = {{ has_variable = w20c_ministry_kept }}")}
    """)
    return test


def line():
    return crown_line(1929, CHURCHILL, ((GEORGE, "King George V "), ("1300000560", "King Edward VIII "),
                                        ("1300000561", "King George VI "), ("1300000571", "Queen Elizabeth II ")),
                      ("k_england", "k_scotland", "k_wales"))          # Bengal is the Viceroy's


def line_1901():
    return crown_line(1901, "1300000174", ((VICTORIA, "Queen Victoria "), ("1300000054", "King Edward VII "),
                                           (GEORGE, "King George V "), ("1300000560", "King Edward VIII ")),
                      ("k_england", "k_scotland", "k_wales", "k_ireland"))


CASES = {"disputes": disputes, "resigns": resigns, "line": line, "line_1901": line_1901, "calendar": calendar, "member": member, "successors": successors,
         "accession": accession, "audience": audience, "victoria": victoria, "early": early}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", required=True, type=Path)
    parser.add_argument("--case", choices=CASES, required=True)
    parser.add_argument("--without-silk", action="store_true")
    args = parser.parse_args()
    raise SystemExit(bool(CASES[args.case]().run(args.game, args.without_silk)))
