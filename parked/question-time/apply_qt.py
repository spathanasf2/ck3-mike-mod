"""Install Question Time into the tree once 0.1.33 is tagged."""
import shutil
from pathlib import Path
Q=Path(__file__).parent/"qt"; M=Path("src/mod")
for p in Q.rglob("*"):
    if not p.is_file(): continue
    r=p.relative_to(Q)
    if r.parts[0] in ("tools","tests","human"): shutil.copyfile(p,Path(r)); continue
    t=M/r; t.parent.mkdir(parents=True,exist_ok=True)
    t.write_bytes("\ufeff".encode()+p.read_bytes().replace(b"\r\n",b"\n"))
def sub(path,*pairs):
    p=Path(path); b=p.read_bytes(); bom=b.startswith(b"\xef\xbb\xbf"); s=b.decode("utf-8-sig")
    for a,c in pairs:
        assert s.count(a)==1,(path,s.count(a),a[:90]); s=s.replace(a,c)
    p.write_bytes((("\ufeff" if bom else "")+s).encode())
E=M/"common/scripted_effects"
sub(E/"w20c_parliament_effects.txt",
 ("			subtract = scope:w20c_resistance\n","			subtract = scope:w20c_resistance\n			subtract = scope:w20c_unrest\n"),
 ("		save_scope_value_as = { name = w20c_resistance value = $RESISTANCE$ }\n","		save_scope_value_as = { name = w20c_resistance value = $RESISTANCE$ }\n		w20c_read_mood_effect = yes\n"),
 ("		save_scope_value_as = { name = w20c_resistance value = 0 }\n		save_scope_value_as = { name = w20c_preparation value = 0 }\n","		save_scope_value_as = { name = w20c_resistance value = 0 }\n		save_scope_value_as = { name = w20c_preparation value = 0 }\n		w20c_read_mood_effect = yes\n"),
 ("				limit = { var:w20c_ayes > 16 }\n				save_scope_value_as = { name = w20c_opinion value = 0 }\n","				limit = { var:w20c_ayes > 16 }\n				save_scope_value_as = { name = w20c_opinion value = 0 }\n				# The mood belongs to the Commons.\n				save_scope_value_as = { name = w20c_unrest value = 0 }\n"),
 ("	change_variable = { name = w20c_ministry_term add = 1 }\n","	change_variable = { name = w20c_ministry_term add = 1 }\n	w20c_calm_house_effect = yes\n"))
sub(E/"w20c_election.txt",("		change_variable = { name = w20c_ministry_term add = 1 }\n","		change_variable = { name = w20c_ministry_term add = 1 }\n		w20c_calm_house_effect = yes\n"))
sub(M/"common/on_action/03_w20c_business.txt",("	effect = { w20c_government_business_effect = yes }\n","	effect = {\n		w20c_government_business_effect = yes\n		w20c_question_ministers_effect = yes\n	}\n"))
sub("tools/campaign_probe.py",('"announce_accession", "greet_premier", "request_audience")','"announce_accession", "greet_premier", "request_audience", "question_ministers")'),
 ("business|audience|accession)\\.|w20c_(?:bulletin|","business|audience|accession|questions)\\.|w20c_(?:bulletin|question|house_mood|mood|"))
sub("tools/government.py",
 ('''def name(panel, source,''','''def question(panel, source, x, y):
    """A minister's card opens the same guarded question as their portrait."""
    call = lambda method: (f"GetScriptedGui('w20c_house_question_minister').{method}(GuiScope.SetRoot("
                           f"GetPlayer.MakeScope).AddScope('w20c_minister',{source}.MakeScope).End)")
    panel.button(x, y, 100, "ask", "Question", CLOSE, call("Execute"),
                 when=both(source+".IsValid", call("IsShown")), valid=call("IsValid"),
                 tip="Put one question to this minister. You choose how to ask it, and you can withdraw. "
                     "Members and peers can ask once every 30 days, except in August and September.")


def name(panel, source,'''),
 ('''        name(panel, holder, f"incumbent_{i}", 100, 31 if i == 0 else 35, 333, 32, 22 if i == 0 else 19)
''','''        name(panel, holder, f"incumbent_{i}", 100, 31 if i == 0 else 35, 230, 32, 22 if i == 0 else 19)
        question(panel, holder, 333, 30 if i == 0 else 34)
'''),
 ('''    panel.text(460, 101, 422, "business", "#high Parliamentary business#!", h=39, font=22)
''','''    panel.text(460, 101, 240, "business", "#high Parliamentary business#!", h=39, font=22)
    calm = both(*(neg(gui(f"mood_{n}")) for n in (1, 2, 3)))
    for key, label, show, points in (("calm", "#P Calm#!", calm, 0), ("mood_1", "Uneasy", gui("mood_1"), 4),
                                     ("mood_2", "#N Restless#!", gui("mood_2"), 8),
                                     ("mood_3", "#N Hostile#!", gui("mood_3"), 12)):
        panel.text(700, 101, 182, key, "Commons   •   "+label, h=39, align="right", when=show,
                   tip=(f"Each undecided MP is {points} points less likely to support the Government on supply "
                        "and confidence. The mood clears after six months or with a new ministry." if points else
                        "Questions to ministers can unsettle the House and cost the Government support on supply and confidence."))
'''))
sub("tests/test_westminster.py",('        actions.update(blocks(read(MOD / "common/scripted_guis/w20c_estimates.txt")))\n','        actions.update(blocks(read(MOD / "common/scripted_guis/w20c_estimates.txt")))\n        actions.update(blocks(read(MOD / "common/scripted_guis/w20c_questions.txt")))\n'))
