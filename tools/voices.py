"""Controls and seat markers for members on the Supply and Confidence pages."""
from .westminster import gui, neg, both, choose, TITLE, PICKED

LAST = "GetVariableSystem.Exists('w20c_supply_archive')"
LIVE = both(gui("supply_again"),neg(LAST),gui("reader"))
RECORD = both(gui("supply"),neg(both(PICKED,gui("open"))),neg(LIVE))
ACTIVE = gui("estimates_active")
MOTION = gui("estimates_confidence")
CLEAR = "GetVariableSystem.Clear('w20c_supply_archive')"
RESET = "GetVariableSystem.Clear('w20c_review_sitting')"
REVIEW = "GetVariableSystem.Exists('w20c_review_sitting')"


def choice(test, yes, no):
    return "["+choose(test,yes,no)+"]"


def until(key):
    return "[GetCurrentDateWithDiff( GetVarTimeRemaining( "+TITLE+", 'w20c_"+key+"' ) )]"


def supply_toggle(panel):
    panel.button(703,7,180,"previous_supply","Last division",
                 "GetVariableSystem.Set('w20c_supply_archive','yes')",RESET,when=LIVE)
    panel.button(703,7,180,"show_next","Next supply",CLEAR,when=both(gui("supply_again"),gui("reader"),LAST))


def pending_badge(panel, idx, motion):
    from .election import fixed
    target = ("confidence" if motion else "supply")+"_"+idx
    peer = int(idx) > 33
    yes, no = ("content","not_content") if peer else ("aye","no")
    panel.loc(target+"_opposed",choice(gui(target+"_no"), no,"waiting" if peer else "undecided"))
    label = choice(gui(target+"_yes"),yes,target+"_opposed")
    for key, caption in (("aye","Aye"), ("no","No"), ("content","Content"), ("not_content","Not Content")):
        panel.loc(key+"_hook",caption+"*")
    panel.loc(target+"_unforced", label)
    panel.loc(target+"_forced", choice(gui(target+"_yes"),yes+"_hook",no+"_hook"))
    label = choice(gui(target+"_bound"),target+"_forced",target+"_unforced")
    if idx in ("01","02","22"):
        panel.loc(target+"_voice",label)
        label = choice(fixed(idx),"fixed_no" if motion else "fixed_yes",target+"_voice")
    return label


def member(panel, division):
    """Within the 689-pixel member footer. Show a single vote and one timetable."""
    motion = division == "confidence"
    panel.group(0,0,689,50,gui("reader"))
    request = "request_"+division
    can_request = gui(request,"IsValid")
    confirm = both(can_request,REVIEW)
    free = gui(division+"_free")
    yes = gui(division+"_yes")
    no = gui(division+"_no")
    active = MOTION if motion else both(ACTIVE,neg(MOTION))
    # Hold the ballot controls while reviewing a request. Old votes are read-only.
    archived = gui("motion") if motion else RECORD
    normal = both(neg(confirm),neg(archived))
    if motion:
        panel.text(9,0,654,"confidence_past","The Commons has decided. These votes are final.",when=archived,h=50)
    else:
        panel.text(9,0,654,"supply_past","These votes are final. Choose Next supply to see current pledges.",
                   when=both(archived,gui("supply_again")),h=50)
        panel.text(9,0,654,"supply_challenge","The Commons refused supply. Open Confidence to review the challenge.",
                   when=both(archived,gui("pending")),h=50)
        panel.text(9,0,654,"supply_reopens","Next supply vote   #high "+until("supply_closed")+"#!",
                   when=both(archived,neg(gui("pending")),neg(gui("supply_again"))),h=50)
    if not motion:
        # A sitting can be requested on a fresh ledger only.
        normal = both(normal,neg(gui("pending")))
        panel.text(9,0,654,"review_pending","Supply refused. See Confidence for the challenge.",
                   h=50,when=both(gui("pending"),neg(archived)))
    panel.group(0,0,689,50,normal)
    if motion:
        captions = ("Aye · Remove","No · Keep")
        tip = "Bind your seat on the motion. An Aye removes the government. A No supports it."
    else:
        panel.loc("supply_member_yes","Aye")
        panel.loc("supply_member_no","No")
        captions = (choice(gui("member_peer"),"peer_yes","supply_member_yes"),
                    choice(gui("member_peer"),"peer_no","supply_member_no"))
        tip = "Bind this family for the next grant of 25 or 75 gold. A change of ministry clears the pledge."
    for i,side in enumerate(("yes","no")):
        action = division+"_"+side
        panel.button(8+i*155,8,149,"declare_"+action,captions[i],gui(action,"Execute"),CLEAR,
                     when=free,valid=gui(action,"IsValid"),tip=tip)
        panel.text(9,0,313,"bound_"+action,"Locked    #high "+captions[i]+"#!",h=50,
                   when=(yes,no)[i])
    panel.text(10,0,309,division+"_unavailable","No personal vote",h=50,
               when=both(neg(yes),neg(no),neg(free)))
    panel.button(325,8,350,division+"_ask","Request confidence vote · 7 days" if motion else "Request 25 gold · 7 days",
                 "GetVariableSystem.Set('w20c_review_sitting','yes')",when=can_request,
                 tip="Ask the computer-led government to put this question to Parliament in seven days.")
    panel.text(326,0,352,"scheduled_"+division,"Division   #high "+until("estimates_vote_day")+"#!",h=50,when=active)
    note = "A Commons tie keeps the ministry." if motion else "A pledge covers either grant size."
    panel.text(326,0,352,division+"_voice_note",note,h=50,
               when=both(neg(can_request),neg(active)))
    panel.end()
    panel.group(0,0,689,50,both(confirm,neg(archived)))
    panel.button(9,8,187,division+"_book","Book division",gui(request,"Execute"),RESET,CLEAR,valid=can_request)
    panel.button(202,8,103,"sitting_back","Back",RESET)
    panel.text(316,0,369,division+"_review","Vote to remove the ministry in 7 days?" if motion
               else "Vote on 25 Crown gold in 7 days?",h=50)
    panel.end()
    panel.end()
