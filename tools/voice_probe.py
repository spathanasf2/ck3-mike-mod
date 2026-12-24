"""Drive binding Supply and confidence declarations in disposable 1929 campaigns."""
import argparse
from pathlib import Path

from .campaign_probe import Scenario
from .labour_cabinet_probe import GEORGE, JanuaryFormation
from .return_probe import CONTESTED, families


OPENING = {int(n): person for n, person, _, incoming in families() if not incoming}
RETURNED = {int(n): person for n, person, _, incoming in families() if incoming or n not in CONTESTED}
EMPTY = "NOR = { " + " ".join(
    f"has_variable_list = w20c_{division}_voice_{side}"
    for division in ("supply", "confidence") for side in ("ayes", "noes")
) + " }"
CLOSED = "w20c_can_declare_supply_trigger = no w20c_can_declare_confidence_trigger = no"


class Ballot:
    """Generate a hidden event. Only the current human can declare a vote."""

    def __init__(self, test):
        self.test = test
        self.player = test.root
        self.lines = []

    def switch(self, person):
        if self.player != person:
            self.lines.append(f"character:{self.player} = {{ set_player_character = character:{person} }}")
            self.player = person

    def act(self, script):
        self.lines.append(f"character:{self.player} = {{ {script} }}")

    def title(self, label, conditions):
        self.lines.append(self.test.expect(label, f"title:e_britannia = {{ {conditions} }}"))

    def blocked(self, label, person):
        self.switch(person)
        self.act("""
            w20c_declare_supply_effect = { LIST = w20c_supply_voice_ayes }
            w20c_declare_confidence_effect = { LIST = w20c_confidence_voice_ayes }
        """)
        self.act(self.test.expect(label, f"is_ai = no {CLOSED} title:e_britannia = {{ {EMPTY} }}"))

    def declare(self, label, person, division, aye):
        self.switch(person)
        desired, reverse = ("ayes", "noes") if aye else ("noes", "ayes")
        other = "supply" if division == "confidence" else "confidence"
        before = f"""is_ai = no w20c_can_declare_{division}_trigger = yes
            w20c_can_declare_{other}_trigger = no"""
        self.act(self.test.expect(label + " open", before))
        for side in (desired, reverse):
            self.act(f"w20c_declare_{division}_effect = {{ LIST = w20c_{division}_voice_{side} }}")
        locked = f"""is_ai = no {CLOSED}
            w20c_member_vote_trigger = {{ LIST = w20c_{division}_voice_{desired} }}
            NOT = {{ w20c_member_vote_trigger = {{ LIST = w20c_{division}_voice_{reverse} }} }}"""
        self.act(self.test.expect(label + " locked", locked))

    def finish(self):
        self.switch(self.test.root)
        self.act(self.test.expect("original player", "is_ai = no"))
        self.test.step("\n".join(self.lines))
        return self.test


def supply(test, *, returned, passes):
    """Every ordinary MP and peer declares. Failed Supply must discard all seven peer votes."""
    event = Ballot(test)
    event.blocked("Baldwin in office", OPENING[1])
    event.blocked("incoming before election", RETURNED[10])
    event.declare("outgoing MP", OPENING[10], "supply", False)
    event.declare("opening peer", OPENING[34], "supply", True)
    event.switch(OPENING[1])
    if returned:
        event.act("w20c_form_government_effect = yes")
        event.title("election cleared", "has_variable = w20c_new_house has_variable = w20c_labour_ministry " + EMPTY)
        people, pm, inactive = RETURNED, 22, OPENING[10]
    else:
        event.act("w20c_parliament_step_down_effect = yes")
        event.title("departure cleared", "has_variable = w20c_alternate_ministry var:w20c_confidence_result = 4 " + EMPTY)
        people, pm, inactive = OPENING, 2, RETURNED[10]

    for label, person in (("premier", people[pm]), ("Crown", GEORGE), ("Speaker", people[33]), ("outside", inactive)):
        event.blocked("supply " + label, person)
    # Both premiers have even seat numbers. One additional MP carries the bill.
    ayes = set(range(2, 33, 2))
    if passes:
        ayes.add(3)
    contents = {34, 36, 38, 40}
    for n in range(1, 41):
        if n not in (pm, 33):
            event.declare(f"supply seat {n:02}", people[n], "supply", n in ayes or n in contents)
    event.switch(people[pm])
    event.act(test.expect("call supply", "is_ai = no w20c_parliament_open_trigger = yes"))
    event.act("w20c_parliament_vote_effect = { GRANT = 25 RESISTANCE = 0 }")

    labour = set(range(22, 30)) | ({int(n) for n in CONTESTED} if returned else set())
    government = labour if returned else set(range(1, 22))
    opposition = set(range(1, 30)) - government
    event.title("bench counts", f"""var:w20c_government_ayes = {len(ayes & government)}
        var:w20c_opposition_ayes = {len(ayes & opposition)}
        var:w20c_other_ayes = {len(ayes & {30, 31, 32})}""")
    votes = {n: 1 if n in ayes else 2 for n in range(1, 33)}
    votes[33] = 0 if passes else 2
    votes.update({n: (1 if n in contents else 2) if passes else 0 for n in range(34, 41)})
    event.title("supply roll", " ".join(f"var:w20c_vote_{n:02} = {choice}" for n, choice in votes.items()))
    outcome = ("""var:w20c_ayes = 17 var:w20c_noes = 15 var:w20c_supply_passed = 1
        var:w20c_contents = 4 var:w20c_not_contents = 3 NOT = { has_variable = w20c_confidence_pending }"""
        if passes else """var:w20c_ayes = 16 var:w20c_noes = 17 var:w20c_supply_passed = 0
        var:w20c_contents = 0 var:w20c_not_contents = 0 has_variable = w20c_confidence_pending""")
    event.title("supply result", f"{outcome} has_variable = w20c_supply_closed {EMPTY}")
    event.switch(test.root)
    test.step("\n".join(event.lines))
    return people, pm, inactive


def challenge(test, people, pm, inactive, *, resign=False):
    # A separate day proves the challenge stays open across the daily tick.
    event = Ballot(test)
    for label, person in (("premier", people[pm]), ("Crown", GEORGE), ("Speaker", people[33]),
                          ("outside", inactive), ("peer", people[34])):
        event.blocked("confidence " + label, person)
    for n in (10, 11) if resign else range(1, 33):
        if n != pm:
            event.declare(f"confidence {n:02}", people[n], "confidence", n % 2 == 1)
    event.switch(people[pm])
    event.act(test.expect("challenge open", "is_ai = no w20c_parliament_challenge_trigger = yes"))
    if resign:
        event.act("w20c_parliament_resignation_effect = yes")
        event.title("resignation cleared", """var:w20c_confidence_result = 3 has_variable = w20c_new_house
            NOT = { has_variable = w20c_labour_ministry } NOT = { has_variable = w20c_motion_01 }""")
        event.lines.append(test.expect("Baldwin restored", f"character:{people[1]} = {{ w20c_parliament_premier_trigger = yes }}"))
    else:
        event.act("w20c_parliament_challenge_effect = yes")
        event.title("confidence roll", " ".join(
            f"var:w20c_motion_{n:02} = {1 if n % 2 else 2}" for n in range(1, 33)))
        event.title("confidence casting No", """var:w20c_motion_33 = 2 var:w20c_confidence_ayes = 16
            var:w20c_confidence_noes = 17 var:w20c_confidence_result = 1 has_variable = w20c_alternate_ministry""")
        event.act(test.expect("Chamberlain retained", "is_ai = no w20c_parliament_premier_trigger = yes"))
    event.title("challenge settled", f"""NOT = {{ has_variable = w20c_confidence_pending }}
        has_variable = w20c_supply_closed var:w20c_vote_33 = 2 var:w20c_ayes = 16 var:w20c_noes = 17 {EMPTY}""")
    event.blocked("after settlement", people[10])
    return event.finish()


def ties():
    test = Scenario("Chamberlain and both casting votes")
    return challenge(test, *supply(test, returned=False, passes=False))


def returned():
    test = JanuaryFormation("Labour Supply in both Houses", cutoff="1929.1.2")
    people, _, _ = supply(test, returned=True, passes=True)
    event = Ballot(test)
    event.blocked("incoming after passage", people[10])
    event.blocked("peer after passage", people[34])
    event.title("Labour recorded", "has_variable = w20c_vote_new_house has_variable = w20c_vote_labour")
    return event.finish()


def resignation():
    test = JanuaryFormation("Resignation with pending votes", cutoff="1929.1.2")
    return challenge(test, *supply(test, returned=True, passes=False), resign=True)


if __name__ == "__main__":
    cases = {"ties": ties, "returned": returned, "resignation": resignation}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--without-silk", action="store_true")
    parser.add_argument("--case", choices=cases)
    args = parser.parse_args()
    selected = [args.case] if args.case else cases
    results = [cases[name]().run(args.game.resolve(), args.without_silk) for name in selected]
    raise SystemExit(int(any(results)))
