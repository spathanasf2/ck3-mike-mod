"""Put questions to ministers in a live 1929 House and check the mood it leaves."""
from pathlib import Path
import argparse

from .campaign_probe import Scenario

STATE = "title:e_britannia"
CROWN = "title:e_britannia.holder"
CHURCHILL, BALDWIN, CHAMBERLAIN = "1300000394", "1300000373", "1300000339"
MACDONALD, HENDERSON, LLOYD_GEORGE = "1300000358", "1300000219", "1300000240"
SPEAKER = "title:c_nf_w20c_westminster_33.holder"
PEER = "title:c_nf_w20c_westminster_34.holder"


def mood(n):
    return (f"{STATE} = {{ has_variable = w20c_house_mood var:w20c_house_mood = {n} }}" if n
            else f"NOT = {{ {STATE} = {{ has_variable = w20c_house_mood }} }}")


def rules():
    """Who may ask, who must answer, and what each result does. MacDonald asks in person."""
    test = Scenario("Questions", player="c_nf_w20c_1929_158", root=MACDONALD)
    c = test.expect
    test.step(f"""
        character:{BALDWIN} = {{ save_scope_as = w20c_minister }}
        {c("MacDonald can ask", "is_ai = no w20c_can_question_minister_trigger = yes")}
        {c("opposition", "w20c_government_bench_trigger = no w20c_labour_bench_trigger = yes")}
        {c("roles", f'''character:{LLOYD_GEORGE} = {{ w20c_questioner_trigger = yes w20c_government_bench_trigger = no w20c_labour_bench_trigger = no }}
            {PEER} = {{ w20c_questioner_trigger = yes w20c_government_bench_trigger = no }}
            {SPEAKER} = {{ w20c_questioner_trigger = no }} {CROWN} = {{ w20c_questioner_trigger = no }}
            character:{BALDWIN} = {{ w20c_questioner_trigger = no w20c_answering_minister_trigger = yes w20c_government_bench_trigger = yes }}
            character:{CHURCHILL} = {{ w20c_questioner_trigger = no w20c_answering_minister_trigger = yes }}
            character:{HENDERSON} = {{ w20c_answering_minister_trigger = no }}''')}
        {c("calm", mood(0))}
        w20c_question_policy_won_effect = yes
        {c("one", mood(1))}
        w20c_question_policy_won_effect = yes
        w20c_question_policy_won_effect = yes
        w20c_question_policy_won_effect = yes
        {c("no higher than three", mood(3))}
        w20c_read_mood_effect = yes
        {c("twelve points", "scope:w20c_unrest = 12")}
        w20c_question_helpful_won_effect = yes
        {c("settles", mood(2))}
        w20c_question_helpful_won_effect = yes
        w20c_question_helpful_won_effect = yes
        w20c_question_helpful_won_effect = yes
        {c("calm again", mood(0))}
        w20c_read_mood_effect = yes
        {c("no penalty", "scope:w20c_unrest = 0")}
        w20c_question_papers_won_effect = yes
        {c("favour", f"has_usable_hook = character:{BALDWIN}")}
        w20c_question_papers_won_effect = yes
        w20c_question_figures_won_effect = yes
        w20c_question_lost_effect = yes
        set_variable = {{ name = w20c_question_rest value = 1 days = 30 }}
        {c("one a month", "w20c_can_question_minister_trigger = no w20c_questioner_trigger = yes")}
        {STATE} = {{ w20c_stir_house_effect = yes }}
    """)
    return test


def handover():
    """The mood lapses six months after the last blow, survives a vote and does not follow a new ministry."""
    test = Scenario("Mood of the House", player=None, root=CHURCHILL)
    c = test.expect
    test.step(f"""
        {STATE} = {{ w20c_stir_house_effect = yes w20c_stir_house_effect = yes w20c_stir_house_effect = yes }}
        {c("hostile House", mood(3))}
        {CROWN} = {{ w20c_parliament_vote_effect = {{ GRANT = 25 RESISTANCE = 0 }} }}
        {c("division recorded", f"{STATE} = {{ has_variable = w20c_supply_closed var:w20c_supply_grant = 25 }}")}
        {c("mood outlasts the vote", mood(3))}
        if = {{ limit = {{ {STATE} = {{ has_variable = w20c_confidence_pending }} }} {STATE} = {{ remove_variable = w20c_confidence_pending }} }}
    """)
    test.step(f"{STATE} = {{ w20c_settle_house_effect = yes }}" + c("a good answer", mood(2)), days=100)
    test.step(c("still restless", mood(2)), days=75)
    test.step(f"""
        {c("settled in six months", mood(0))}
        {STATE} = {{ w20c_stir_house_effect = yes }}
        {c("unsettled again", mood(1))}
        character:{BALDWIN} = {{ w20c_parliament_step_down_effect = yes }}
        {c("new ministry starts calm", mood(0))}
    """, days=10)
    return test


def answering():
    """The quarterly calendar puts a question to a human minister from the other side."""
    test = Scenario("A minister answers", player="c_nf_w20c_1929_194", root=CHURCHILL)
    c = test.expect
    test.letters = True
    test.step(f"""
        {c("Churchill answers", "is_ai = no w20c_answering_minister_trigger = yes NOT = { has_variable = w20c_answer_rest }")}
        {CROWN} = {{ w20c_question_ministers_effect = yes }}
        {c("asked", "has_variable = w20c_answer_rest")}
        remove_variable = w20c_answer_rest
        {STATE} = {{ w20c_stir_house_effect = yes }}
        w20c_answer_policy_won_effect = yes
        {c("answer settles", mood(0))}
        w20c_answer_lost_effect = yes
        {c("poor answer", mood(1))}
    """)
    return test


CASES = {"rules": rules, "handover": handover, "answering": answering}
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", required=True, type=Path)
    parser.add_argument("--case", choices=CASES, required=True)
    parser.add_argument("--without-silk", action="store_true")
    args = parser.parse_args()
    raise SystemExit(bool(CASES[args.case]().run(args.game, args.without_silk)))
