"""The historical 1929 poll, office transfer and dated membership register."""
import csv

from .westminster import ROOT, both, gui, neg

OPEN = "GetVariableSystem.Set('w20c_house_page','election')"
PAGE = "GetVariableSystem.HasValue('w20c_house_page','election')"
REVIEW = "GetVariableSystem.Exists('w20c_election_review')"
RESET = "GetVariableSystem.Clear('w20c_election_review')"
NEW = gui("new_house")
LABOUR = gui("labour")
POLL = gui("poll_returned")
CUTOFF = gui("formation_day")
ROTATED = ("10", "11", "12", "16", "17", "20", "21")


def new_members():
    with (ROOT / "data/westminster_return_1929.csv").open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    if (tuple(row["seat"] for row in rows) != ROTATED or
            any(row["group"] != "Labour" or row["character_id"] != "13000292"+row["seat"] for row in rows)):
        raise ValueError("Check the seven returned families against the Assembly roll")
    return {row["seat"]: row for row in rows}


def fixed(seat):
    return {"01": both(neg(gui("alternate")),neg(LABOUR)), "02": gui("alternate"), "22": LABOUR}[seat]


def register(roads):
    """Use the roll at the time of each vote, including before the election."""
    from .westminster import MOTION
    from .voices import RECORD
    if roads:
        return gui("bill_new_house")
    old_supply = both(RECORD, neg(gui("vote_new_house")))
    old_motion = both(gui("motion"), neg(gui("motion_new_house")))
    return both(NEW, neg(both(MOTION,old_motion)), neg(both(neg(MOTION),old_supply)))


def draw(panel, rows):
    panel.group(24, 62, 892, 565, PAGE)
    panel.group(0, 0, 892, 95, dark=True)
    panel.text(15, 4, 850, "poll_title", "#high The general election#!     •     30 May 1929", h=32, font=22)
    panel.text(15, 36, 856, "poll_preview", "Historical route   •   Preview the result before deciding whether to follow it.", h=27, when=neg(POLL))
    panel.text(15, 36, 856, "poll_result", "Historical result   •   Labour 287     Conservatives 260     Liberals 59     Others 9     •     No majority", h=27, when=POLL)
    panel.text(15, 63, 855, "poll_seats", "Voting MPs    Labour 8 → 15     Conservatives 21 → 14     Liberals 3     •     Speaker and seven peers remain.", h=27, font=15)
    panel.end()
    panel.text(10,100,350,"going","#high Leaving the sample#!",h=31,font=18)
    panel.text(325,100,305,"arriving","#high Entering the sample#!",h=31,font=18)
    panel.text(585,100,291,"district","#high New constituency#!",h=31,font=18)
    for n,(seat, incoming) in enumerate(new_members().items()):
        outgoing = rows[int(seat)-1]
        panel.group(0,132+n*32,892,32,dark=(n%2==0))
        panel.text(10,0,263,"left_"+seat,seat+"    "+outgoing["name"],h=32,
                   tip=outgoing["constituency"]+"   •   The family remains playable.")
        panel.text(285,0,38,"turnover","→",h=32)
        panel.text(325,0,255,"arrives_"+seat,incoming["name"],h=32)
        panel.text(585,0,297,"wins_"+seat,incoming["constituency"],h=32)
        panel.end()
    panel.text(10,357,868,"poll_scope","This sample represents the shift in party strength. Leaving it does not always mean losing an election.",h=28,font=15)
    panel.group(0,390,892,171,dark=True)
    panel.text(14,4,854,"formation_title","#high 5 June    •    A Labour minority government#!",h=34,font=20)
    panel.text(14,38,864,"formation_terms","MacDonald succeeds the Conservative premier. The Crown stays with the sovereign. You keep your character.",h=26,font=15)
    panel.text(14,65,864,"formation_terms2","New ministers replace the Cabinet. Pledges expire. Existing laws, records, works and deadlines stand.",h=26,font=15)
    panel.text(14,94,850,"formed","The elected House is in session. Labour holds office and needs two outside votes for a majority.",
               h=53,when=LABOUR)
    panel.text(14,94,850,"restored","A Conservative ministry now answers to the elected House. The January roster stays in the past.",
               h=53,when=both(NEW,neg(LABOUR)))
    early = gui("schedule_election","IsValid")
    form = gui("form","IsValid")
    cancel = gui("cancel_election","IsValid")
    available = f"Or({early},{form})"
    panel.button(14,100,236,"election_review","Review transfer","GetVariableSystem.Set('w20c_election_review','yes')",
                 when=both(available,neg(REVIEW)))
    panel.text(265,95,602,"formation_optional","Optional historical route. Leave it alone to keep the present House.",
               h=42,when=both(available,neg(REVIEW)))
    for tag, label, gate in (("schedule_election","Schedule for 5 June",early),("form","Form government",form)):
        panel.button(14,100,236,tag+"_now",label,gui(tag,"Execute"),RESET,
                     when=both(gate,REVIEW),valid=gate)
    panel.button(258,100,107,"poll_back","Back",RESET,when=both(available,REVIEW))
    panel.text(379,95,496,"poll_confirm","Seven seats change. The transfer is permanent.",
               h=42,when=both(available,REVIEW))
    panel.button(14,100,236,"poll_cancel","Cancel schedule",gui("cancel_election","Execute"),RESET,
                 when=both(cancel,neg(CUTOFF)),valid=cancel)
    panel.text(266,94,600,"poll_booked","Scheduled. If other business is in the way on 5 June, the House tries again each day.",
               h=48,when=both(cancel,neg(CUTOFF)))
    blocked = both(neg(NEW),neg(available),neg(both(cancel,neg(CUTOFF))))
    panel.text(14,94,864,"poll_blocked","A vote, a confidence dispute, a regency or an absent minister can hold this up. The six are MacDonald, Snowden, Henderson, Clynes, Alexander and Greenwood.",
               h=50,font=15,when=both(blocked,gui("election_player")))
    panel.text(14,94,862,"poll_reader","Formation is available in 1929 to the executive or, under AI leadership, a parliamentary family.",
               h=48,font=15,when=both(blocked,neg(gui("election_player"))))
    failed = both(cancel,CUTOFF,neg(form))
    panel.text(14,141,658,"poll_date","The ministry can change from 5 June until the end of 1929.",h=24,font=15,when=neg(NEW))
    panel.button(664,134,211,"poll_late_cancel","Clear schedule",gui("cancel_election","Execute"),RESET,
                 when=failed,valid=cancel)
    panel.end()
    panel.end()
