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


class Scenario:
    def __init__(self, name, *, player=premier.BALDWIN, root="1300000373"):
        self.name = name
        self.root = root
        self.player = player
        self.setup = ""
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
                final = f"trigger_event = {{ id = {namespace}.{n+1} days = {self.steps[n][0]} }}"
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
        (mod/"events/w20c_trial.txt").write_bytes(("\n".join(events)+"\n").encode("utf-8-sig"))

    def run(self, game, without_silk=False):
        release = version(SOURCE/"mod")
        profile = playtest.prepare(game.resolve(), 1929, release, without_silk=without_silk, diagnostics=False)
        print(self.name, profile, flush=True)
        self.stage(continuity.isolate_scenarios(profile, release))
        stop = continuity.run_calendar(game, profile, premier.BOOKMARK, b"W20C_CHECK END",
                                       player=self.player, disable_ai=True)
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
        # Only blame the declaring file. Vanilla events triggered by the
        # test may include our scenario further down their call stack.
        faults = re.findall(r"^(?!\s+file:).*?(?:w20c(?:estimates|election|debate|ministry)\.|w20c_(?:bulletin|pressure|voice|estimates|return|debate|labour|minist|constitu|formation|trial|reshuffle|hiring|opposition|division_call|mandate|election|statute|declaration|parliament|cabinet|native_vote)|w20ctest\.|w20ccabinet\.).*$",errors,re.M)
        if faults:
            issues.append("Inspect CK3 errors " + repr(faults[:3]))
        report = dict(release=release, scenario=self.name, without_silk=without_silk,
                      observed=observed, expected=self.expected, issues=issues)
        (profile/"result.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
        print(observed, issues, flush=True)
        return issues
