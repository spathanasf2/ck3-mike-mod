"""Run a short Westminster scenario inside a disposable copy of the current ZIP."""
from pathlib import Path
import argparse
import json
import re

from . import continuity, playtest, premier
from .validate import SOURCE, version


def arguments(doc):
    parser = argparse.ArgumentParser(description=doc)
    parser.add_argument("--game", required=True, type=Path)
    parser.add_argument("--without-silk", action="store_true")
    return parser.parse_args()


LETTERS = [f"w20c_{name}_effect" for name in (
    "report_supply", "report_confidence", "report_bill", "announce_sitting", "announce_debate",
    "announce_accession", "greet_premier", "request_audience")]


class Scenario:
    def __init__(self, name, *, player=premier.BALDWIN, root="1300000373", year=1929):
        self.name = name
        self.year = year
        self.root = root
        self.player = player
        self.setup = ""
        self.letters = False
        self.names = {}
        self.steps = []
        self.expected = []

    def expect(self, key, condition):
        self.expected.append(key)
        return f'if = {{ limit = {{ {condition} }} debug_log = "W20C_CHECK {key}" }}'

    def step(self, script, days=1):
        self.steps.append((days,script))

    def stage(self, mod):
        namespace = "w20ctest"
        action = f"""on_game_start = {{ on_actions = {{ w20c_stage_test }} }}
w20c_stage_test = {{
    effect = {{
        {self.setup}
        character:{self.root} = {{ trigger_event = {{ id = {namespace}.1 days = {self.steps[0][0]} }} }}
    }}
}}
"""
        events = [f"namespace = {namespace}"]
        for n, (_, script) in enumerate(self.steps, 1):
            if n < len(self.steps):
                # A letter to the player pauses a headless calendar. A step of
                # zero days still runs, on the same date.
                wait = f" days = {self.steps[n][0]}" if self.steps[n][0] else ""
                final = f"trigger_event = {{ id = {namespace}.{n+1}{wait} }}"
            else:
                final = 'debug_log = "W20C_CHECK END" while = { count = 45 debug_log = "W20C test buffer" }'
            events.append(f"""{namespace}.{n} = {{
    type = character_event
    hidden = yes
    immediate = {{
        {script}
        {final}
    }}
}}""")
        (mod/"common/on_action/zz_w20c_probe.txt").write_bytes(action.encode("utf-8-sig"))
        if not self.letters:
            # An open letter pauses a headless calendar. Drop the player's mail
            # from this disposable copy and leave the government's work alone.
            quiet = mod/"common/scripted_effects/zzz_w20c_quiet.txt"
            quiet.parent.mkdir(parents=True, exist_ok=True)
            quiet.write_bytes(
                "".join(f'{key} = {{ debug_log = "W20C quiet {key}" }}\n' for key in LETTERS).encode("utf-8-sig"))
        (mod/"events/w20c_trial.txt").write_bytes(("\n".join(events)+"\n").encode("utf-8-sig"))

    def run(self, game, without_silk=False):
        """An ordinary CK3 event can open for the player and pause the calendar. Try one other seed."""
        issues = self.once(game, without_silk, 12345)
        if self.player and any(i.startswith("No CK3 log progress") for i in issues):
            print("The calendar paused. Trying another random seed.", flush=True)
            issues = self.once(game, without_silk, 1)
        return issues

    def once(self, game, without_silk, seed):
        release = version(SOURCE/"mod")
        profile = playtest.prepare(game.resolve(), self.year, release, without_silk=without_silk, diagnostics=False)
        print(self.name, profile, flush=True)
        self.stage(continuity.isolate_scenarios(profile, release))
        stop = continuity.run_calendar(game, profile, premier.BOOKMARK if self.year == 1929 else "1901_europe_07",
                                       b"W20C_CHECK END",
                                       player=self.player, disable_ai=True, seed=seed)
        debug, errors = [(profile/"logs"/name).read_text(encoding="utf-8-sig", errors="replace")
                         for name in ("debug.log","error.log")]
        observed = re.findall(r": W20C_CHECK (.+)",debug)
        issues = [stop] if stop else []
        if self.setup:
            timeline = [debug.find(marker) for marker in ("W20C_CHECK before ", "Savegame time",
                        "Setting idler 'Load Save'", "CGameState::InitPostRead", "Setting idler 'In Game'",
                        "W20C_CHECK after ")]
            if min(timeline) < 0 or timeline != sorted(timeline):
                issues.append("Missing startup reload between the two observations")
        if observed != self.expected + ["END"]:
            issues.append(f"Order mismatch or missing {sorted(set(self.expected)-set(observed))}")
        for label, text in self.names.items():
            shown = re.findall(rf": W20C_NAME {re.escape(label)} (.+)", debug)
            if not shown or text not in shown[-1]:
                issues.append(f"Expected {text!r} for {label}, read {shown[-1:]}")
        # Only blame the declaring file. Vanilla events triggered by the
        # test may include our scenario further down their call stack.
        faults = re.findall(r"^(?!\s+file:).*?(?:w20c(?:estimates|election|debate|ministry|business|audience|accession)\.|w20c_(?:bulletin|business|audience|accession|regnal|british|pressure|voice|estimates|return|debate|labour|minist|constitu|formation|trial|reshuffle|hiring|opposition|division_call|mandate|election|statute|declaration|parliament|cabinet|native_vote)|w20ctest\.|w20ccabinet\.).*$",errors,re.M)
        if not self.letters:
            # Muting the letters above leaves their events without a caller.
            faults = [line for line in faults if not line.rstrip().endswith("is orphaned")]
        if faults:
            issues.append("Inspect CK3 errors " + repr(faults[:3]))
        report = dict(release=release, scenario=self.name, without_silk=without_silk,
                      observed=observed, expected=self.expected, issues=issues)
        (profile/"result.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
        print(observed, issues, flush=True)
        return issues
