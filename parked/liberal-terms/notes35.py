"""Version bump and notes for 0.1.35. Run after apply_lib.py."""
import re
from pathlib import Path
OLD,NEW="0.1.34","0.1.35"
def edit(path,f):
    p=Path(path); b=p.read_bytes(); bom=b.startswith(b"\xef\xbb\xbf"); s=b.decode("utf-8-sig"); crlf="\r\n" in s
    t=f(s.replace("\r\n","\n")); assert t!=s,path
    p.write_bytes((("\ufeff" if bom else "")+(t.replace("\n","\r\n") if crlf else t)).encode())
def one(s,a,c):
    assert s.count(a)==1,(s.count(a),a); return s.replace(a,c)
edit("src/mod/descriptor.mod",lambda s:s.replace(OLD,NEW))
edit("README.md",lambda s:one(one(s,"For **0.1.34**","For **0.1.35**"),
 'python -m tools.estimates_probe --game "$game" --case sitting\n',
 'python -m tools.liberal_probe --game "$game" --case terms\npython -m tools.liberal_probe --game "$game" --case broken\npython -m tools.liberal_probe --game "$game" --case kept\npython -m tools.estimates_probe --game "$game" --case sitting\n'))
edit("human/BritishPlaytest.txt",lambda s:s.replace("playtest • 0.1.34","playtest • 0.1.35").replace("Choose 0.1.34 -","Choose 0.1.35 -").replace("other 0.1.34 shortcuts","other 0.1.35 shortcuts"))
edit("human/Parliament.txt",lambda s:one(s,"MINISTER • 0.1.34","MINISTER • 0.1.35"))
edit("human/PlayerGuide.txt",lambda s:s.replace(OLD,NEW))
edit("human/README.md",lambda s:one(s.replace(OLD,NEW),"Try [supply and confidence](SupplyDebate.txt) as a member.","Bargain with Lloyd George after June in [Liberal terms](LiberalTerms.txt).\nTry [supply and confidence](SupplyDebate.txt) as a member."))
edit("data/release_docs.txt",lambda s:one(s,"QuestionTime.txt\n","QuestionTime.txt\nLiberalTerms.txt\n"))
edit("human/WarMaster.txt",lambda s:one(one(s,"Document version 0.1.34","Document version 0.1.35"),"0.1.34 Members question","0.1.35 A minority premier can bargain with the Liberals.\n0.1.34 Members question").replace("Explore Liberal support for a minority government.","Liberal support for a minority government arrived in 0.1.35. Is the price right?"))
edit("human/Changelog.txt",lambda s:one(s,"0.1.34 — 24 December 2026\n","""0.1.35 — 24 December 2026

Liberal terms, for the House elected in May 1929
- A Prime Minister can ask Lloyd George for support through Interactions.
  The price is public works in Middlesex within a year, or 40 prestige for
  an inquiry into electoral reform.
- In return Lloyd George and Percy Harris vote with the ministry on supply
  and confidence for a year. John Simon becomes harder to win.
- If the works are never ordered, the Liberals move a vote of no confidence.
- A player as Lloyd George can make the offer. Computer leaders may settle
  by themselves. See LiberalTerms.txt.

0.1.34 — 24 December 2026
"""))
def morning(s):
    i=s.index("0.1.34   •")
    return s[:i]+"""0.1.35   •   Liberal terms.

What changed since 0.1.34

• After the June handover, the Prime Minister can bargain with Lloyd George
  for a year of Liberal votes.
• A broken promise brings a motion of no confidence.
• Lloyd George can name the price himself when you play him.

START HERE   •   Fresh 1929 game, no earlier saves needed

Choose 0.1.35 - Parliament in releases\\Compare and open Ramsay MacDonald.
Schedule the June election at Westminster. After the handover, open
Families, find Lloyd George and choose Interactions.

1   Can you find the offer without being told where it is?
2   Do CK3's reasons for his answer make sense?
3   Break the promise once. Does the motion a year later feel fair?
4   Play Lloyd George. Is the power to choose worth having?

See LiberalTerms.txt for the rules. The lists below still need eyes on
the screen.

@@RESULTS@@

Earlier checkpoint
"""+s[i:]
edit("human/MorningReview.txt",morning)
edit("human/PlaytestResults.txt",lambda s:one(s,"THE WARS OF THE 20TH CENTURY  |  0.1.34  |","THE WARS OF THE 20TH CENTURY  |  0.1.35  |  24 December 2026\n@@RESULTS@@\n\nPrevious checkpoint\nTHE WARS OF THE 20TH CENTURY  |  0.1.34  |"))
