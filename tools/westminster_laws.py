"""The Laws tab and its restricted CK3 actions. The vote lives on the Crown."""
from . import hiring
from .westminster import LAWS, TITLE, both, choose, equals, gui, neg, value

# Simulated voting motives and starting chances. Tests check these values against
# the bill effect. A pledge overrides the draw for this seat only.
MP = {
    "03": (55, 78, "Treasury restraint"),
    "22": (18, 21, "Party opposition"),
    "23": (43, 14, "Job creation"),
    "24": (25, 35, "Local control"),
    "25": (46, 12, "Work relief"),
    "26": (12, 45, "Cost control"),
    "27": (48, 15, "Road investment"),
    "30": (50, 20, "Public works"),
}
LAST = "GetVariableSystem.Exists('w20c_house_last')"
REVIEW = "GetVariableSystem.Exists('w20c_house_review')"
CANCEL = "GetVariableSystem.Clear('w20c_house_review')"
BACK = "GetVariableSystem.Clear('w20c_house_last')"
DEBATE = gui("debate_active")
SCHEDULE = gui("debate_start","IsValid")
CONFIRM = both(SCHEDULE,"GetVariableSystem.Exists('w20c_house_timetable')")
DISMISS = "GetVariableSystem.Clear('w20c_house_timetable')"
ACT = gui("act")
WAIT = gui("bill_wait")
HISTORY = both(LAST, gui("bill_record"))
RESULTS = f"Or({WAIT},{HISTORY})"


def bindings(rows):
    """Emit script guards from the same seat and character IDs as the buttons."""
    scripts = []

    def shown(key, trigger):
        scripts.append(f"""w20c_house_{key} = {{
    scope = character
    is_shown = {{ {trigger} }}
}}""")

    def crown(key, condition):
        shown(key, "title:e_britannia = { " + condition + " }")

    def action(key, trigger, effect):
        guard = f"is_ai = no game_start_date = 1929.1.1 {trigger}"
        scripts.append(f"""w20c_house_{key} = {{
    scope = character
    is_valid = {{ {guard} }}
    effect = {{
        if = {{
            limit = {{ {guard} }}
            {effect}
        }}
    }}
}}""")

    crown("act", "has_variable = w20c_roads_act")
    crown("works", "has_variable = w20c_order_closed")
    crown("bill_wait", "has_variable = w20c_bill_closed")
    fields = [f"{n:02}" for n in range(1, 41)] + ["ayes", "noes", "contents", "not_contents", "passed", "repeal"]
    crown("bill_record", " ".join("has_variable = w20c_bill_" + key for key in fields))
    crown("bill_peers", "has_variable = w20c_bill_34 var:w20c_bill_34 > 0")
    crown("promises", "has_variable = w20c_pledge_count")
    crown("spent", "has_variable = w20c_paid_count")
    shown("premier", "w20c_parliament_premier_trigger = yes")
    shown("bill_ready", "w20c_bill_open_trigger = yes")
    action("bill_call", "w20c_can_call_bill_trigger = yes", "w20c_bill_vote_effect = yes")
    action("order", "w20c_order_open_trigger = yes", "w20c_roads_order_effect = yes")
    for row in rows:
        seat = row["seat"]
        if seat not in MP:
            continue
        person = row["character_id"]
        if not person.isdecimal():
            raise ValueError(f"Missing Westminster MP for seat {seat}")
        params = f"{{ MEMBER = {person} SEAT = {seat} }}"
        crown("bound_" + seat, "has_variable = w20c_pledge_" + seat)
        for verb in ("lobby", "whip"):
            action(verb + "_" + seat, f"w20c_can_{verb}_trigger = {params}",
                   f"w20c_{verb}_effect = {params}")
    from .government import titles
    for i, title in enumerate(titles(), 1):
        if i == 33:
            continue  # The Speaker cannot declare a vote.
        for vote in ("ayes", "noes"):
            from .election import ROTATED
            test = f"w20c_declared_vote_trigger = {{ LIST = w20c_declared_{vote} FAMILY = title:{title} }}"
            if f"{i:02}" in ROTATED:
                incoming = test.replace(title, f"c_nf_w20c_return_{i:02}")
                test = ("trigger_if = { limit = { has_variable = w20c_new_house } "+incoming+
                        " } trigger_else = { "+test+" }")
            crown(f"{vote}_{i:02}", test)
            for kind in ("supply","confidence"):
                if kind == "confidence" and i > 33:
                    continue
                if vote == "ayes":
                    crown(f"{kind}_{i:02}_bound", test.replace("LIST = w20c_declared_ayes", f"LIST = w20c_{kind}_pressure"))
                side = "yes" if vote == "ayes" else "no"
                crown(f"{kind}_{i:02}_{side}", test.replace("LIST = w20c_declared_", f"LIST = w20c_{kind}_voice_"))
    crown("supply_again", "has_variable = w20c_supply_grant NOR = { has_variable = w20c_supply_closed has_variable = w20c_confidence_pending }")
    return "\n".join(scripts) + "\n"


def select(condition, yes, no):
    return "[" + choose(condition, yes, no) + "]"


def count(key):
    return "[" + value(key) + "|0]"


def until(key):
    return "[GetCurrentDateWithDiff( GetVarTimeRemaining( " + TITLE + ", 'w20c_" + key + "' ) )]"


def order(panel, x, y):
    active = both(ACT, neg(gui("works")))
    panel.loc("standard_order", "Order works · 20 gold")
    panel.loc("local_order", "Local order · 25 gold")
    panel.button(x, y, 245, "order_pay", select(hiring.DUE, "local_order", "standard_order"), gui("order", "Execute"),
                 when=both(active,gui("premier")), valid=gui("order","IsValid"),
                 tip="Spend Crown gold on one year of Middlesex works. Local hiring adds 5 gold and 10 popular opinion on the first order.")
    panel.text(x, y, 245, "order_reader", "Orders require the premier", when=both(active,neg(gui("premier"))),
               h=34, align="center")
    panel.text(x-38, y, 290, "funded", "#P Funded#! until " + until("order_closed"),
               when=gui("works"), h=34, align="right")


def lobby(panel, row, y):
    idx = row["seat"]
    enact, repeal, reason = MP[idx]
    pledged = gui("bound_" + idx)
    declared = gui("declared_" + idx)
    undecided = both(neg(pledged),neg(declared))
    if idx == "22":
        undecided = both(undecided,neg(gui("labour")))
    free = both(undecided,gui("bill_ready"))
    panel.group(24, y, 892, 41, dark=(y-190) % 82 == 0)
    if idx == "22":
        panel.text(274,0,593,"minister_aye","#P Government Aye#!   •   The Prime Minister sponsors the bill.",
                   h=41,when=gui("labour"))
    panel.text(12,0,49,"bench_"+idx,row["group"][:3],h=41,font=15)
    panel.text(65,0,204,"member_"+idx,"#high "+row["name"]+"#!",h=41,font=17,
               tip=row["group"]+"   •   "+("Aberavon, then Seaham" if idx == "22" else row["constituency"]))
    panel.loc("enact_"+idx, str(enact)+"%")
    panel.loc("repeal_"+idx, str(repeal)+"%")
    chance = "enact_"+idx
    if idx in hiring.IMPACT:
        result = hiring.IMPACT[idx]
        color = "#P" if result > enact else "#N"
        panel.loc("changed_"+idx, f"{color} {result}%#!")
        panel.loc("preview_"+idx, f"{enact} → {color} {result}%#!")
        panel.loc("unsettled_"+idx,select(hiring.PENDING,"preview_"+idx,"enact_"+idx))
        chance = "proposal_"+idx
        panel.loc(chance,select(hiring.ACCEPTED,"changed_"+idx,"unsettled_"+idx))
    panel.text(274,0,253,"lean_"+idx,
               select(ACT,"repeal_"+idx,chance)+"    "+reason,
               h=41, when=undecided, tip="Base Aye chance before opinion and preparation. An arrow previews the local hiring proposal. A pledge guarantees an Aye.")
    panel.text(274,0,253,"secured_"+idx,"#P Pledged Aye#!   "+
               select(equals("pledge_"+idx,2),"hooked","persuaded"), h=41,when=pledged)
    panel.button(534,3,207,"lobby_btn","Lobby · 10 prestige",gui("lobby_"+idx,"Execute"),
                 when=free,valid=gui("lobby_"+idx,"IsValid"),
                 tip="Spend 10 of your prestige now to guarantee this Aye. Three paid pledges per bill. Requires a serving MP.")
    panel.button(748,3,132,"whip_btn","Use hook",gui("whip_"+idx,"Execute"),
                 when=free,valid=gui("whip_"+idx,"IsValid"),
                 tip="Guarantee an Aye with your usable hook on this MP. CK3 consumes a weak hook or puts a strong hook on cooldown.")
    panel.loc("declared_yes", "#P Declared Aye#!")
    panel.loc("declared_no", "#N Declared No#!")
    panel.text(274,0,555,"declared_"+idx,select(gui("ayes_"+idx),"declared_yes","declared_no") +
               "    •    This vote is locked.",h=41,when=declared)
    panel.text(538,0,330,"secure","#P Guaranteed for this division#!",h=41,when=pledged)
    panel.end()


def business(panel, rows):
    panel.group(24,57,892,69,dark=True)
    panel.loc("enact_title","Road Improvement Bill")
    panel.loc("repeal_title","Road Improvement Act    •    Repeal proposed")
    panel.text(12,2,565,"bill_title","#high "+select(ACT,"repeal_title","enact_title")+"#!",h=33,font=21)
    panel.loc("enact_info","Authorises 20-gold road orders in Middlesex. Each adds 20% to prosperity growth for one year.")
    panel.loc("repeal_info","Repeal stops new orders. Existing Middlesex works keep their 20% prosperity growth bonus.")
    panel.loc("amended_info","First order costs 25 gold for one year of +10 popular opinion and +20% prosperity growth.")
    panel.loc("first_price",select(hiring.ACCEPTED,"amended_info","enact_info"))
    panel.text(12,35,866,"law_info",select(ACT,"repeal_info","first_price"),h=30,font=16)
    order(panel,634,2)
    panel.end()

    panel.loc("zero","0")
    panel.loc("promised_count",count("pledge_count"))
    panel.loc("paid_total",count("paid_count"))
    panel.text(35,127,609,"target","PM + #P "+select(gui("promises"),"promised_count","zero")+
               " pledged#!    •    "+select(gui("spent"),"paid_total","zero")+
               " / 3 lobbied     •     Needs #high 17 Ayes#! and #high 4 Contents#!",
               h=34,font=16,when=neg(CONFIRM))
    panel.button(657,127,249,"schedule","14-day debate","GetVariableSystem.Set('w20c_house_timetable','yes')",
                 CANCEL,when=both(SCHEDULE,neg(CONFIRM)),
                 tip="Review the timetable. A scheduled division gives members two weeks to decide.")
    panel.text(35,127,530,"confirm_schedule","Vote automatically in 14 days? No early division or withdrawal.",
               h=34,when=CONFIRM)
    panel.button(574,127,206,"schedule_now","Start debate",gui("debate_start","Execute"),DISMISS,CANCEL,
                 when=CONFIRM,valid=SCHEDULE,tip="Book the vote. A confidence challenge or change of ministry cancels it.")
    panel.button(786,127,120,"schedule_back","Back",DISMISS,when=CONFIRM)
    panel.text(646,127,258,"scheduled","#high Vote#!   "+until("debate_vote_day"),
               h=34,align="right",when=DEBATE)
    panel.text(36,160,252,"members_hdr","#high Member of Parliament#!",h=29)
    panel.text(298,160,245,"chances_hdr","#high Aye base   /   Reason#!",h=29)
    panel.text(562,160,348,"pledge_hdr","#high Secure an Aye#!",h=29)
    panel.loc("hooked","Hook used")
    panel.loc("persuaded","Lobbied")
    for i, idx in enumerate(MP):
        lobby(panel, rows[int(idx)-1], 190 + i*41)
    hiring.negotiation(panel)
    panel.group(24,583,892,50,dark=True)
    ready = both(gui("bill_ready"),neg(DEBATE),neg(CONFIRM))
    panel.text(12,0,660,"pm_wait","Debate in progress. Pledges and negotiations remain open.",
               h=50,when=both(gui("premier"),DEBATE))
    panel.button(10,8,210,"review_law","Review division","GetVariableSystem.Set('w20c_house_review','yes')",
                 when=both(ready,neg(REVIEW)))
    panel.text(237,0,440,"law_term","One vote a year. Supply is separate.",h=50,when=both(ready,neg(REVIEW)))
    panel.button(10,8,186,"call_law","Call division",gui("bill_call","Execute"),CANCEL,
                 valid=gui("bill_call","IsValid"),when=both(ready,REVIEW))
    panel.button(202,8,112,"withdraw","Back",CANCEL,when=both(ready,REVIEW))
    panel.text(330,0,338,"law_check",select(ACT,"confirm_repeal","confirm_act"),h=50,when=both(ready,REVIEW))
    panel.loc("confirm_repeal","Vote to repeal the Act?")
    panel.loc("confirm_act","Vote to authorise road orders?")
    free, aye, no = (gui("member_" + key) for key in ("free","supports","opposes"))
    panel.loc("commons_yes", "Aye")
    panel.loc("commons_no", "No")
    panel.loc("peer_yes", "Content")
    panel.loc("peer_no", "Not Content")
    for i, (vote, label, committed) in enumerate((("aye","yes",aye),("no","no",no))):
        caption = select(gui("member_peer"), "peer_"+label, "commons_"+label)
        panel.button(10+150*i,8,144,"my_"+vote,caption,gui("member_"+vote,"Execute"),
                     when=free,valid=gui("member_"+vote,"IsValid"),
                     tip="Bind your seat for the next roads division. The commitment ends if the ministry changes.")
        panel.text(12,0,640,"voted_"+vote,"Your vote   •   #high "+caption+"#!    Locked for this division.",when=committed,h=50)
    panel.text(320,0,344,"bind","Commit your seat for this division.",when=free,h=50)
    panel.text(12,0,650,"law_reader","Only the Prime Minister can call an immediate division.",
               when=both(neg(gui("premier")),neg(gui("pending")),neg(free),neg(aye),neg(no)),h=50)
    panel.text(12,0,650,"law_dispute","Settle the challenge on the Confidence tab before proceeding.",
               when=both(gui("pending"),neg(aye),neg(no)),h=50)
    panel.button(681,8,201,"previous_law","Last division","GetVariableSystem.Set('w20c_house_last','yes')",
                 CANCEL,DISMISS,when=gui("bill_record"))
    panel.end()


def record(panel, rows):
    panel.group(24,57,892,48,dark=True)
    panel.loc("adopted","#P Passed#!")
    panel.loc("blocked","#N Failed#!")
    panel.loc("base_bill","Road Improvement Bill")
    panel.loc("local_bill","Roads   •   Local hiring")
    panel.loc("roads_bill",select(gui("hiring_last"),"local_bill","base_bill"))
    panel.loc("repeal_vote","Roads repeal")
    panel.loc("lords_totals","#P "+count("bill_contents")+"#! / #N "+count("bill_not_contents")+"#!")
    panel.text(12,0,870,"last_law","#high "+select(equals("bill_repeal",1),"repeal_vote","roads_bill")+
               "#!     "+select(equals("bill_passed",1),"adopted","blocked")+
               "      Commons    #P "+count("bill_ayes")+" Ayes#!    #N "+count("bill_noes")+
               " Noes#!       Lords    "+select(gui("bill_peers"),"lords_totals","stopped"),h=48,font=18)
    panel.end()

    def status(idx, n):
        yes, no = ("content","not_content") if n > 33 else ("aye","no")
        key = "bill_" + idx
        panel.loc(key+"_nay",select(equals(key,2),no,"silent"))
        panel.text(311,0,121,key,select(equals(key,1),yes,key+"_nay"),align="right",h=21,font=15)

    panel.roster(rows, status)
    panel.group(24,583,892,50,dark=True)
    panel.loc("act_on","#P Act in force#!   •   Middlesex orders grant +20% prosperity growth for one year.")
    panel.loc("act_off","No Act in force   •   New road orders are unavailable.")
    panel.loc("local_due","First order   •   25 gold buys +10 popular opinion and +20% growth.")
    panel.loc("local_active","#P Local works#!   •   +10 opinion and +20% growth in Middlesex.")
    panel.loc("local_repealed","Act repealed   •   Local works continue until expiry.")
    panel.loc("base_result",select(ACT,"act_on","act_off"))
    panel.loc("active_result",select(ACT,"local_active","local_repealed"))
    panel.loc("order_result",select(hiring.ACTIVE,"active_result","base_result"))
    panel.text(12,0,600,"status_law",select(hiring.DUE,"local_due","order_result"),h=25,font=16)
    panel.text(12,24,585,"next_bill","Next bill   #high "+until("bill_closed")+"#!",h=24,when=WAIT)
    panel.button(638,8,238,"back_law","Back to bill",BACK,when=neg(WAIT))
    panel.group(0,0,892,50,WAIT)
    order(panel,636,8)
    panel.end()
    panel.end()


def draw(panel, rows):
    panel.group(0,0,940,648,LAWS)
    panel.group(0,0,940,648,neg(RESULTS))
    business(panel, rows)
    panel.end()
    panel.group(0,0,940,648,RESULTS)
    record(panel, rows)
    panel.end()
    panel.end()
