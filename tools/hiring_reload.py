"""Reload a local hiring clause at one of three points in the spending cycle."""
import argparse
from pathlib import Path

from .campaign_probe import Scenario
from .hiring_probe import division


def scenario(point):
    test = Scenario("Hiring reload " + point)
    check = test.expect
    accepted = "title:e_britannia = { w20c_hiring_accepted_trigger = yes }"
    voted = """title:e_britannia = {
        has_variable = w20c_hiring_last has_variable = w20c_hiring_due
        has_variable = w20c_roads_act var:w20c_bill_ayes = 17 var:w20c_bill_contents = 4
    }"""
    funded = """title:e_britannia = {
        has_variable = w20c_hiring_last has_variable = w20c_order_closed
        NOT = { has_variable = w20c_hiring_due }
    } title:c_middlesex = {
        has_county_modifier = w20c_hiring_modifier has_county_modifier = w20c_roads_modifier
    }"""
    # During startup the human has not yet taken control. Seed the agreement
    # here and use unmodified voting and spending effects for the two stages.
    setup = """title:e_britannia = {
        holder = { add_gold = 100 }
        set_variable = { name = w20c_hiring_offer value = 2 }
    }
    character:1300000373 = {"""
    vote = division(4)
    pay = "w20c_roads_order_effect = yes"
    if point != "accepted":
        setup += vote
    if point == "funded":
        setup += "\n" + pay
    condition = dict(accepted=accepted, voted=voted, funded=funded)[point]
    test.setup = setup + "\n" + check("before " + point,condition) + " }"
    test.step("\n".join([check("Baldwin", "is_ai = no w20c_parliament_premier_trigger = yes"),
                           check("after " + point,condition), vote if point == "accepted" else "",
                           pay, pay, check("funded once",funded+" w20c_order_open_trigger = no")]))
    return test


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--point", choices=("accepted","voted","funded"),required=True)
    args = parser.parse_args()
    raise SystemExit(int(bool(scenario(args.point).run(args.game))))
