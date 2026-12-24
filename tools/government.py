"""Westminster front page, linking British offices and business to the game's own views."""
import re

from .script import read
from .westminster import (ROOT, CLOSE, LEAVE_LAWS, RESET, SMALL, SWITCH, both, equals, gui, neg)

CROWN = "GetTitleByKey('e_britannia').GetHolder"
HOME = "GetVariableSystem.Clear('w20c_house_page')"
PAGES = "GetVariableSystem.Clear('w20c_house_families')"
PAPERS = "GetVariableSystem.Set('w20c_house_page','papers')"
RECORDS = "GetVariableSystem.HasValue('w20c_house_page','papers')"
FAMILIES = "GetVariableSystem.HasValue('w20c_house_page','families')"
SILK = gui("silver")
DECREE = "GetDecisionWithKey('w20c_london_relief_decree_decision')"
CABINET = [
    ("w20c_councillor_prime_minister", "Prime Minister", "Chair of the Cabinet"),
    ("councillor_steward", "Chancellor of the Exchequer", "Public finance"),
    ("councillor_chancellor", "Foreign Secretary", "Diplomacy"),
    ("councillor_spymaster", "Home Secretary", "Home affairs"),
    ("councillor_marshal", "First Lord of the Admiralty", "Defence"),
    ("w20c_councillor_health", "Minister of Health", "Public health"),
]


def titles():
    """The native assembly filters define the title for each position on the roll."""
    script = read(ROOT / "src/mod/common/scripted_triggers/w20c_constitution.txt")
    seats = re.findall(r"^\s*has_title\s*=\s*title:(c_nf_\w+)", script, re.MULTILINE)
    if len(seats) != 40 or len(set(seats)) != 40:
        raise ValueError("Westminster must have 40 separate family titles")
    return seats


def portrait(panel, source, x=5, y=1, compact=False):
    # The type's inner button has a fixed size. Shrink both together.
    size = ('size = { 74 78 } blockoverride "portrait_button" { size = { 70 87 } }' if compact else "")
    panel.parts.append(f"""portrait_head_small = {{
        {size} position = {{ {x} {y} }} datacontext = "[{source}]"
        visible = "[Character.IsValid]"
    }}""")


def name(panel, source, key, x, y, width, height=26, font=18):
    panel.text(x, y, width, key, f"#high [{source}.GetFirstNameNoTooltip]#!",
               h=height, font=font, when=source+".IsValid")
    panel.text(x, y, width, "vacancy", "#weak Vacant#!",
               h=height, font=font, when=neg(source+".IsValid"))


LIVE = gui("native_vote")
ACCESS = gui("assembly_access")
SESSION = both(ACCESS, LIVE, "InGameBottomBar.HasOngoingVotingSession")
CLEAR_FILTER = "GetVariableSystem.Clear('w20c_family_vote')"
SUPPLY = "GetVariableSystem.HasValue('w20c_family_vote','supply')"
CONFIDENCE = "GetVariableSystem.HasValue('w20c_family_vote','confidence')"
ROADS = neg("GetVariableSystem.Exists('w20c_family_vote')")


def family_ballots(panel, seat):
    """Reuse the register's pending commitments, never the previous return."""
    from .voices import pending_badge
    for motion in (False, True):
        show = both(neg(LIVE), CONFIDENCE if motion else SUPPLY)
        kind = "confidence" if motion else "supply"
        ready = gui("pending" if motion else "next_grant")
        if int(seat) > 33 and motion:
            caption = "Commons only"
        elif seat == "33":
            caption = "Casting No on a tie"
        else:
            caption = pending_badge(panel,seat,motion)
        panel.text(99,64,174,kind+"_seat_"+seat,caption,when=both(show,ready),h=25,
                   tip="Aye removes the ministry. No keeps it." if motion else
                       "A commitment applies to either grant. The Commons votes first.")
        panel.text(99,64,174,kind+"_closed","No motion" if motion else "Supply closed",
                   when=both(show,neg(ready)),h=25)


def native_position(panel, source, key):
    from .westminster_laws import select
    def vote(name):
        return (f"GetScriptedGui('w20c_house_native_{name}').IsShown("
                f"GuiScope.SetRoot({source}.MakeScope).End)")
    panel.loc("session_yes", "#P For#!")
    panel.loc("session_no", "#N Against#!")
    panel.loc("session_free", "Undecided")
    panel.loc("session_forced", "   •   Bound")
    panel.loc("session_empty", "")
    panel.loc("session_other_"+key, select(vote("no"), "session_no", "session_free"))
    label = (select(vote("aye"), "session_yes", "session_other_"+key)
             + select(vote("bound"), "session_forced", "session_empty"))
    panel.loc("session_unseated", "No Assembly seat")
    panel.loc("session_active_"+key, label)
    panel.text(99, 64, 174, "session_"+key, select(vote("seated"),"session_active_"+key,"session_unseated"), h=25,
               when=both(LIVE,source+".IsValid"),
               tip="Live Assembly vote. Use Interactions to see available ways to influence this member.")


def vote_status(panel, row):
    """Show the pending roads commitment beside the family controlling that seat."""
    from .westminster_laws import MP, WAIT, select
    seat = row["seat"]
    show = both(neg(WAIT),neg(LIVE),ROADS)
    panel.text(99,64,174,"roads_done","Division closed",h=25,when=both(WAIT,neg(LIVE),ROADS))
    if seat == "33":
        panel.text(99, 64, 174, "position_speaker", "Casting No on a tie", h=25, when=show)
        return
    for key, label in (("for", "#P Aye#!"), ("against", "#N No#!"),
                       ("content", "#P Content#!"), ("dissent", "#N Not Content#!"),
                       ("undecided", "Undecided"), ("pledge", "#P Pledged Aye#!")):
        panel.loc("position_"+key, label)
    peer = row["group"] == "Lords"
    value = select(gui("noes_"+seat), "position_dissent" if peer else "position_against",
                   "position_undecided")
    panel.loc("not_yes_"+seat, value)
    value = select(gui("ayes_"+seat), "position_content" if peer else "position_for", "not_yes_"+seat)
    if seat in MP or seat in ("01", "02", "22"):
        panel.loc("voluntary_"+seat, value)
        if seat == "01":
            automatic = both(neg(gui("alternate")), neg(gui("labour")))
        elif seat == "02":
            automatic = gui("alternate")
        elif seat == "22":
            automatic = f"Or({gui('labour')},{gui('bound_22')})"
        else:
            automatic = gui("bound_"+seat)
        value = select(automatic, "position_pledge", "voluntary_"+seat)
    panel.text(99, 64, 174, "position_"+seat, value, h=25, when=show,
               tip="This family's position on the next roads division. Pledges and declarations are binding.")


def family_card(panel, n, row, title, when="", *, incoming=False):
    """Keep the portrait, native vote and Interactions on the same live family head."""
    from .westminster_laws import select
    seat = row["seat"]
    suffix = "_returned" if incoming else ""
    source = f"GetTitleByKey('{title}').GetHolder"
    i = n % 10
    panel.group(451*(i//5), 98*(i%5), 441, 93, when, dark=True)
    portrait(panel, source)
    name(panel, source, f"holder_{n}{suffix}", 99, 0, 332, 24)
    constituency = f"{seat}    {row['constituency']}"
    moved = {"02": "Birmingham Edgbaston", "22": "Seaham"}
    if seat in moved:
        panel.loc("family_first_"+seat, constituency)
        panel.loc("family_next_"+seat, f"{seat}    {moved[seat]}")
        constituency = select(gui("new_house"), "family_next_"+seat, "family_first_"+seat)
    panel.text(99, 23, 330, f"seat_{n}{suffix}", constituency, h=22)
    panel.text(99, 44, 172, f"party_{n}{suffix}", row["group"], h=22)
    # Roads declarations resolve by numbered seat. Native votes follow its current holder.
    vote_status(panel, row)
    family_ballots(panel, seat)
    native_position(panel, source, seat+suffix)
    panel.button(274, 53, 157, "member_menu", "Interactions",
                 f"ToggleFilteredCharacterInteractionMenu({source},'assembly_interaction')",
                 valid=both(source+".IsValid", neg(source+".IsLocalPlayer")),
                 tip="Review appointments, lobby over Roads or use a hook for supply or confidence. Right-click for all interactions.")
    panel.end()


def family_roll(panel, rows):
    from .election import new_members
    from .westminster_laws import select
    incoming = new_members()
    returned = gui("new_house")
    panel.group(0, 60, 940, 574, FAMILIES)
    for n,(tag,title,active) in enumerate((("roads","Roads",ROADS),("supply","Supply",SUPPLY),
                                           ("confidence","Confidence",CONFIDENCE))):
        panel.loc("family_"+tag+"_active","#high "+title+"#!")
        panel.loc("family_"+tag+"_plain",title)
        label = select(active,"family_"+tag+"_active","family_"+tag+"_plain")
        panel.button(25+148*n,0,144,"filter_"+tag,label,
                     CLEAR_FILTER if not n else f"GetVariableSystem.Set('w20c_family_vote','{tag}')",
                     when=neg(LIVE),tip="Show this question beside each family. This view never casts a vote.")
    panel.text(27, 0, 438, "live_header", "#high Families#!    •    Assembly voting now", h=35, font=21, when=LIVE)
    seats = titles()
    for page in range(4):
        start = page * 10
        visible = (f"GetVariableSystem.HasValue('w20c_house_families','{page}')" if page
                   else neg("GetVariableSystem.Exists('w20c_house_families')"))
        panel.button(487 + 99*page, 0, 95, f"page_{page}", f"{start+1}–{start+10}",
                     f"GetVariableSystem.Set('w20c_house_families','{page}')" if page else PAGES, down=visible)
        panel.group(24, 43, 892, 486, visible)
        for i, row in enumerate(rows[start:start+10]):
            n = start+i
            seat = row["seat"]
            if seat in incoming:
                family_card(panel, n, row, seats[n], neg(returned))
                family_card(panel, n, incoming[seat], "c_nf_w20c_return_"+seat, returned, incoming=True)
            else:
                family_card(panel, n, row, seats[n])
        panel.end()
    for key,when,guide in (
            ("assembly", LIVE, "Live Assembly positions   •   Use Interactions to seek support."),
            ("roads", both(neg(LIVE),ROADS), "Roads   •   Use Interactions to lobby an MP or nominate a minister."),
            ("supply", both(neg(LIVE),SUPPLY), "Supply   •   * marks a hook. Commitments apply to either grant. The Commons votes first."),
            ("confidence", both(neg(LIVE),CONFIDENCE), "Confidence   •   * marks a hook. Aye removes the ministry. No keeps it. Only MPs vote.")):
        panel.text(27,532,890,"guide_"+key,guide,when=when,h=35,align="center")
    panel.end()


def overview(panel):
    panel.group(24, 61, 892, 568, neg("GetVariableSystem.Exists('w20c_house_page')"))
    panel.group(0, 0, 440, 97, dark=True)
    portrait(panel, CROWN, 6, 3)
    panel.text(100, 7, 326, "sovereign", "Sovereign   •   United Kingdom", h=24)
    name(panel, CROWN, "king", 100, 31, 325, 32, 22)
    panel.text(100, 63, 328, "crown_role", "Hereditary Crown", h=25)
    panel.end()
    for i, (office, label, role) in enumerate(CABINET):
        holder = f"{CROWN}.GetCouncillor('{office}')"
        if i == 0:
            x, y = 452, 0
        else:
            x, y = 0, 143 + (i-1)*84
        panel.group(x, y, 440, 97 if i == 0 else 80, dark=True)
        portrait(panel, holder, 6 if i == 0 else 11, 3 if i == 0 else 1, compact=i > 0)
        panel.text(100, 7 if i == 0 else 9, 330, f"office_{i}", label, h=24, tip=role)
        name(panel, holder, f"incumbent_{i}", 100, 31 if i == 0 else 35, 333, 32, 22 if i == 0 else 19)
        if i == 0:
            panel.text(100, 63, 330, "head", "Head of His Majesty's Government", h=25)
        panel.end()
    panel.text(4, 101, 436, "ministers", "#high House of Ministers#!", h=39, font=22)
    panel.text(460, 101, 422, "business", "#high Parliamentary business#!", h=39, font=22)
    panel.group(452, 143, 440, 416, dark=True)
    panel.text(15, 6, 410, "roll", "House of Commons   #high 33#!      Lords   #high 7#!", h=34, font=18)
    from . import voices
    base = (SWITCH, RESET, SMALL, LEAVE_LAWS, PAPERS, voices.RESET, voices.CLEAR)
    panel.button(13, 46, 200, "grants", "Supply", *base)
    panel.button(224, 46, 202, "motions", "Confidence", *base,
                 "GetVariableSystem.Set('w20c_house_motion','yes')")
    panel.button(13, 87, 413, "road_business", "Roads   •   Bill and orders", *base,
                 "GetVariableSystem.Clear('w20c_house_last')",
                 "GetVariableSystem.Clear('w20c_house_review')",
                 "GetVariableSystem.Clear('w20c_house_timetable')",
                 "GetVariableSystem.Set('w20c_house_laws','yes')")
    from .westminster_laws import DEBATE, WAIT, select, until
    idle = both(neg(voices.ACTIVE),neg(gui("pending")))
    panel.text(17, 127, 408, "supply_note", "The Commons votes first. Peers review bills.",
               h=30, when=both(neg(DEBATE),neg(WAIT),idle))
    panel.loc("short_motion", "Confidence")
    panel.loc("short_supply", "Supply")
    panel.text(17,127,408,"estimates_notice",select(voices.MOTION,"short_motion","short_supply")+
               "    •    #high "+until("estimates_vote_day")+"#!",h=30, when=voices.ACTIVE)
    panel.text(17,127,408,"confidence_notice","#N Confidence challenged#!   •   See Confidence.",
               h=30,when=both(gui("pending"),neg(voices.ACTIVE)))
    panel.text(17, 127, 408, "roads_date", "Roads division    •    #high "+until("debate_vote_day")+"#!",
               h=30, when=both(DEBATE,idle))
    panel.loc("bill_short","Roads bill")
    panel.loc("repeal_short","Roads repeal")
    panel.loc("yes_short","#P carried#!")
    panel.loc("no_short","#N defeated#!")
    panel.text(17, 127, 408, "roads_return", select(equals("bill_repeal",1),"repeal_short","bill_short")+
               "   •   "+select(equals("bill_passed",1),"yes_short","no_short")+"     See division",
               h=30, when=both(WAIT,idle))
    panel.text(15, 170, 415, "assembly_header", "#high Assembly   •   Laws and decrees#!", h=33, font=20)
    panel.button(13, 213, 413, "assembly_laws", "Public accounts   •   Assembly laws",
                 "GetVariableSystem.Set('w20c_open_laws','yes')", *native("assembly"),
                 when=ACCESS, tip="Open the Assembly and choose Laws. The Prime Minister can propose a change to Treasury oversight.")
    panel.text(15,213,413,"outside_assembly","No seat this term. Families shows the current roll.",h=34,
               when=both(SILK,neg(ACCESS)))
    panel.text(15, 251, 409, "law_help", "Choose Laws in Assembly for Public accounts.", h=27, when=both(ACCESS,neg(LIVE)))
    panel.text(15, 251, 409, "session_now", "#P Voting now#!    See Families for the live roll.", h=27, when=LIVE)
    panel.text(15, 278, 409, "law_help2", "Current law   •   [" + CROWN + ".GetActiveLawInGroupWithFlag('w20c_public_accounts').GetNameNoTooltip]", h=27, when=SILK)
    panel.button(13, 322, 413, "decree", "Decree   •   Fund London Relief",
                 CLOSE, f"ToggleGameViewData('decision_detail',{DECREE})",
                 when=both(SILK,gui("sovereign")), valid=DECREE+".IsShownForPlayer",
                 tip="The Crown seeks approval for 25 gold in relief. Middlesex gains 15 popular opinion.")
    panel.text(15, 322, 408, "decree_reader", "London relief requires the sovereign's decree.",
               h=34, when=both(SILK,neg(gui("sovereign"))))
    panel.text(15, 362, 409, "relief_note", "Middlesex   •   #P +15#! popular opinion for #high 25 gold#!", h=32, when=SILK)
    panel.text(15, 212, 413, "no_silver", "Assembly laws and decrees need Silk & Silver.", h=37, when=neg(SILK))
    panel.end()
    panel.end()


def native(tab):
    return (CLOSE, "OpenGameView('government_republic')",
            f"GetVariableSystem.Set('government_republic_tab','{tab}')")


def draw(panel, rows):
    panel.group(0, 0, 940, 648, neg(RECORDS))
    from . import election
    panel.text(26, 8, 185, "header", "#high Westminster#!", h=45, font=25)
    panel.button(208, 15, 141, "general_election", "Election", election.OPEN, election.RESET,
                 down=election.PAGE,
                 tip="Review the general election and the changing ministry.")
    panel.button(355, 15, 161, "overview", "Overview", HOME,
                 down=neg("GetVariableSystem.Exists('w20c_house_page')"))
    panel.button(522, 15, 169, "assembly", "Assembly", *native("assembly"), when=both(ACCESS,neg(SESSION)),
                 tip="Open the Assembly. Use the Laws tab for Public accounts.")
    panel.button(522,15,169,"current_session","Live vote",CLOSE,"InGameBottomBar.OpenVotingSessionInfo",
                 when=SESSION,tip="Open the current Assembly vote. CK3 shows your options for this question.")
    panel.button(522, 15, 169, "register", "Divisions", RESET, SWITCH, SMALL, LEAVE_LAWS,
                 PAPERS, when=neg(ACCESS))
    panel.button(697, 15, 173, "families", "Families",
                 "GetVariableSystem.Set('w20c_house_page','families')", PAGES, CLEAR_FILTER, down=FAMILIES)
    overview(panel)
    family_roll(panel, rows)
    election.draw(panel, rows)
    panel.end()
