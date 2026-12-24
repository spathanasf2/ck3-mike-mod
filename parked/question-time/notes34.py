"""Version bump and notes for 0.1.34. Run after apply_qt.py."""
import re
from pathlib import Path
OLD,NEW="0.1.33","0.1.34"
def edit(path,f):
    p=Path(path); b=p.read_bytes(); bom=b.startswith(b"\xef\xbb\xbf"); s=b.decode("utf-8-sig"); crlf="\r\n" in s
    t=f(s.replace("\r\n","\n")); assert t!=s,path
    p.write_bytes((("\ufeff" if bom else "")+(t.replace("\n","\r\n") if crlf else t)).encode())
def one(s,a,c):
    assert s.count(a)==1,(s.count(a),a); return s.replace(a,c)
edit("src/mod/descriptor.mod",lambda s:s.replace(OLD,NEW))
edit("README.md",lambda s:one(one(s,"For **0.1.33**","For **0.1.34**"),
 'python -m tools.estimates_probe --game "$game" --case sitting\n',
 'python -m tools.questions_probe --game "$game" --case rules\npython -m tools.questions_probe --game "$game" --case handover\npython -m tools.questions_probe --game "$game" --case answering\npython -m tools.estimates_probe --game "$game" --case sitting\n'))
edit("human/BritishPlaytest.txt",lambda s:s.replace("playtest • 0.1.33","playtest • 0.1.34").replace("Choose 0.1.33 -","Choose 0.1.34 -").replace("other 0.1.33 shortcuts","other 0.1.34 shortcuts"))
edit("human/Parliament.txt",lambda s:one(s,"MINISTER • 0.1.33","MINISTER • 0.1.34"))
edit("human/PlayerGuide.txt",lambda s:s.replace(OLD,NEW))
edit("human/README.md",lambda s:one(s.replace(OLD,NEW),"Try [supply and confidence](SupplyDebate.txt) as a member.","Ask a minister [a question in the House](QuestionTime.txt).\nTry [supply and confidence](SupplyDebate.txt) as a member."))
edit("data/release_docs.txt",lambda s:one(s,"GovernmentBusiness.txt\n","GovernmentBusiness.txt\nQuestionTime.txt\n"))
edit("human/WarMaster.txt",lambda s:one(one(s,"Document version 0.1.33","Document version 0.1.34"),"0.1.33 The government runs","0.1.34 Members question ministers, and the Commons has a mood.\n0.1.33 The government runs").replace("Question Time for members is planned next.","Question Time arrived in 0.1.34. Are its odds fair?"))
edit("human/Changelog.txt",lambda s:one(s,"0.1.33 — 24 December 2026\n","""0.1.34 — 24 December 2026

Question Time, for the 1929 start
- A member or peer outside the Cabinet can put one question to a minister
  every 30 days. Use Question on the Westminster Overview, or the minister's
  Interactions menu. CK3 shows the odds. Withdrawing is free.
- The Commons has a mood: calm, uneasy, restless or hostile. Each step costs
  the Government 4 points of support from undecided MPs on supply and
  confidence. It clears after six months or with a new ministry.
- A question about certain papers can win a hook on the minister.
- An opposition member can question a player who holds a Cabinet office.
  See QuestionTime.txt.

0.1.33 — 24 December 2026
"""))
def morning(s):
    i=s.index("0.1.33   •"); 
    return s[:i]+"""0.1.34   •   Question Time.

What changed since 0.1.33

• Members and peers can question a minister every 30 days.
• The House has a mood, shown on the Overview. It moves supply and
  confidence votes.
• Players in the Cabinet have to answer questions themselves.

START HERE   •   Fresh 1929 game, no earlier saves needed

Choose 0.1.34 - Parliament in releases\\Compare and open Ramsay MacDonald.
Open Westminster, then press Question beside a minister. Ask about policy
in January, February and March, then watch the spring supply vote.

1   Is it clear what each question does before you choose?
2   Do the odds feel fair for a good speaker and for a poor one?
3   Does the mood ever decide a vote? Tell us about one that it did.
4   Play Baldwin or Churchill. Is one question a quarter enough?

See QuestionTime.txt for the rules. The 0.1.33 list below still needs
eyes on the screen.

@@RESULTS@@

Earlier checkpoint
"""+s[i:]
edit("human/MorningReview.txt",morning)
edit("human/PlaytestResults.txt",lambda s:one(s,"THE WARS OF THE 20TH CENTURY  |  0.1.33  |","THE WARS OF THE 20TH CENTURY  |  0.1.34  |  24 December 2026\n@@RESULTS@@\n\nPrevious checkpoint\nTHE WARS OF THE 20TH CENTURY  |  0.1.33  |"))
