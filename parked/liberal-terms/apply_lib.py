"""Install Liberal terms into the tree once 0.1.34 is tagged."""
import shutil
from pathlib import Path
Q=Path(__file__).parent/"lib"; M=Path("src/mod")
for p in Q.rglob("*"):
    if not p.is_file() or "__pycache__" in p.parts: continue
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
 ("				set_variable = { name = w20c_vote_new_house value = 1 }\n","				set_variable = { name = w20c_vote_new_house value = 1 }\n				w20c_liberal_bind_effect = { AYES = w20c_supply_voice_ayes NOES = w20c_supply_voice_noes LIST = w20c_supply_voice_ayes }\n"),
 ("					set_variable = { name = w20c_vote_labour value = 1 }\n","					set_variable = { name = w20c_vote_labour value = 1 }\n					w20c_liberal_base_effect = { FREE = 56 PACT = 40 }\n"),
 ("LIBBASE = 56","LIBBASE = 56 SIMONBASE = scope:w20c_liberal_base"),
 ("					if = { limit = { has_variable = w20c_vote_labour } remove_variable = w20c_vote_labour }\n","					if = { limit = { has_variable = w20c_vote_labour } remove_variable = w20c_vote_labour }\n					w20c_liberal_base_effect = { FREE = 32 PACT = 22 }\n"),
 ("LIBBASE = 32","LIBBASE = 32 SIMONBASE = scope:w20c_liberal_base"),
 ("					set_variable = { name = w20c_motion_new_house value = 1 }\n","					set_variable = { name = w20c_motion_new_house value = 1 }\n					w20c_liberal_bind_effect = { AYES = w20c_confidence_voice_ayes NOES = w20c_confidence_voice_noes LIST = w20c_confidence_voice_noes }\n"),
 ("						w20c_return_benches_effect = {\n							CON = w20c_confidence_noes LAB = w20c_confidence_noes LIB = w20c_confidence_noes\n							CBASE = 8 LBASE = 88 LIBBASE = 52","						w20c_liberal_base_effect = { FREE = 52 PACT = 30 }\n						w20c_return_benches_effect = {\n							CON = w20c_confidence_noes LAB = w20c_confidence_noes LIB = w20c_confidence_noes\n							CBASE = 8 LBASE = 88 LIBBASE = 52 SIMONBASE = scope:w20c_liberal_base"),
 ("						w20c_return_benches_effect = {\n							CON = w20c_confidence_noes LAB = w20c_confidence_noes LIB = w20c_confidence_noes\n							CBASE = 86 LBASE = 8 LIBBASE = 30","						w20c_liberal_base_effect = { FREE = 30 PACT = 20 }\n						w20c_return_benches_effect = {\n							CON = w20c_confidence_noes LAB = w20c_confidence_noes LIB = w20c_confidence_noes\n							CBASE = 86 LBASE = 8 LIBBASE = 30 SIMONBASE = scope:w20c_liberal_base"),
 ("	w20c_calm_house_effect = yes\n","	w20c_calm_house_effect = yes\n	w20c_end_liberal_pact_effect = yes\n"))
sub(E/"w20c_election.txt",("		w20c_calm_house_effect = yes\n","		w20c_calm_house_effect = yes\n		w20c_end_liberal_pact_effect = yes\n"))
sub(E/"w20c_statute.txt",("			set_variable = { name = w20c_order_closed value = 1 years = 1 }\n","			set_variable = { name = w20c_order_closed value = 1 years = 1 }\n			w20c_liberal_works_ordered_effect = yes\n"))
sub(M/"common/on_action/03_w20c_business.txt",("		w20c_question_ministers_effect = yes\n","		w20c_question_ministers_effect = yes\n		w20c_liberal_review_effect = yes\n"))
sub("tools/campaign_probe.py",('"request_audience", "question_ministers")','"request_audience", "question_ministers", "announce_liberal")'),
 ("accession|questions)\\.","accession|questions|liberal)\\."),("(?:bulletin|question|","(?:bulletin|liberal|question|"))
sub(E/"w20c_return_benches.txt",("	w20c_parliament_bench_effect = { MEMBER = 1300000240 SEATS = 3 BASE = $LIBBASE$ TALLY = $LIB$ }\n","	# Lloyd George, Simon and Harris. Only Simon resents a deal.\n	w20c_parliament_bench_effect = { MEMBER = 1300000240 SEATS = 1 BASE = $LIBBASE$ TALLY = $LIB$ }\n	w20c_parliament_bench_effect = { MEMBER = 1300000240 SEATS = 1 BASE = $SIMONBASE$ TALLY = $LIB$ }\n	w20c_parliament_bench_effect = { MEMBER = 1300000240 SEATS = 1 BASE = $LIBBASE$ TALLY = $LIB$ }\n"))
sub(M/"events/w20c_audience.txt",("""		triggered_desc = {
			trigger = { w20c_parliament_challenge_trigger = yes }
			desc = w20caudience.1.challenge
		}
""","""		triggered_desc = {
			trigger = {
				w20c_parliament_challenge_trigger = yes
				title:e_britannia = { var:w20c_confidence_pending = 2 }
			}
			desc = w20caudience.1.challenge_liberal
		}
		triggered_desc = {
			trigger = {
				w20c_parliament_challenge_trigger = yes
				NOT = { title:e_britannia = { var:w20c_confidence_pending = 2 } }
			}
			desc = w20caudience.1.challenge
		}
"""))
def pick(key):
    return ("		desc = w20c_parliament.0003."+key+"\n","""		first_valid = {
			triggered_desc = {
				trigger = { title:e_britannia = { var:w20c_confidence_pending = 2 } }
				desc = w20c_parliament.0003."""+key+"""_liberal
			}
			desc = w20c_parliament.0003."""+key+"""
		}
""")
sub(M/"events/w20c_parliament_events.txt",pick("motion"),pick("terms"))
H=Path(__file__).parent
for part,name in (("parliament","w20c_parliament"),("business","w20c_business")):
    p=M/f"localization/english/{name}_l_english.yml"; t=p.read_bytes().decode("utf-8-sig").rstrip("\n")+"\n"
    p.write_bytes(("\ufeff"+t+(H/f"lib_loc_{part}.txt").read_text(encoding="utf8")).encode())
sub("tests/test_election_papers.py",("            routes = self.routes(n)\n            # The House sends","            routes = {key: rule for key, rule in self.routes(n).items() if not key.endswith(\"_liberal\")}\n            # The House sends"))
