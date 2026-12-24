"""Build the standalone 1929 display from the same forty numbered seats as the ballot."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROSTER = ROOT / "data/westminster_1929.csv"
TITLE = "GetTitleByKey('e_britannia').MakeScope"
SCOPE = "GuiScope.SetRoot(GetPlayer.MakeScope).End"
OPEN = "GetVariableSystem.Exists('w20c_house_open')"
MOTION = "GetVariableSystem.Exists('w20c_house_motion')"
LARGE = "GetVariableSystem.Exists('w20c_house_large')"
PICKED = "GetVariableSystem.Exists('w20c_house_proposal')"
CLOSE = "GetVariableSystem.Clear('w20c_house_open')"
RESET = "GetVariableSystem.Clear('w20c_house_proposal')"
SWITCH = "GetVariableSystem.Clear('w20c_house_motion')"
LAWS = "GetVariableSystem.Exists('w20c_house_laws')"
LEAVE_LAWS = "GetVariableSystem.Clear('w20c_house_laws')"
SMALL = "GetVariableSystem.Clear('w20c_house_large')"
# CK3 puts Raise All Armies, Disband All and the map-mode title at the foot
# of the screen. Step above them while any of those is showing.
CROWDED = ("Or(Not(IsMapMode('realms')),Or(And(GetPlayer.IsAtWar,"
           "Not(GetPlayer.HasRaisedRegiments)),PlayerShouldDisbandAll))")


def seats(path=ROSTER):
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    groups = ["Conservative"] * 21 + ["Labour"] * 8 + ["Liberal"] * 3 + ["Speaker"] + ["Lords"] * 7
    if [r["group"] for r in rows] != groups or len({r["name"] for r in rows}) != 40:
        raise ValueError("Expected 32 distinct MPs, the Speaker and seven peers in voting order")
    for n, row in enumerate(rows, 1):
        if row["seat"] != f"{n:02}" or not row["name"] or not row["constituency"]:
            raise ValueError(f"Missing or misnumbered Westminster seat {n}")
        if any(c in row["name"] + row["constituency"] for c in '"[]#\n\\'):
            raise ValueError(f"Unsafe localization for seat {n}")
    for n, person in {1: "1300000373", 2: "1300000339", 3: "1300000394",
                      22: "1300000358", 30: "1300000240"}.items():
        if rows[n - 1]["character_id"] != person:
            raise ValueError(f"Recheck the parliament effect for seat {n}")
    return rows


def gui(name, method="IsShown"):
    return f"GetScriptedGui('w20c_house_{name}').{method}({SCOPE})"


def both(*items):
    if len(items) == 1:
        return items[0]
    return f"And({items[0]},{both(*items[1:])})"


def neg(item):
    return f"Not({item})"


def value(key):
    return f"{TITLE}.Var('w20c_{key}').GetValue"


def equals(key, num):
    return f"EqualTo_CFixedPoint({value(key)},'(CFixedPoint){num}')"


def choose(test, yes, no):
    return f"SelectLocalization({test},'w20c_house_{yes}','w20c_house_{no}')"


def show(condition):
    return f'visible = "[{condition}]"' if condition else ""


def area(x, y, w, h):
    return f"position = {{ {x} {y} }} size = {{ {w} {h} }}"


class Window:
    def __init__(self):
        self.labels = {}
        self.parts = []

    def loc(self, key, text):
        if self.labels.setdefault(key, text) != text:
            raise ValueError(f"Inconsistent Westminster label {key}")
        return "w20c_house_" + key

    def group(self, x, y, w, h, condition="", dark=False):
        bg = "background = { using = Background_Area_Dark }" if dark else ""
        self.parts.append(f"widget = {{ {area(x,y,w,h)} {show(condition)} {bg}")

    def end(self):
        self.parts.append("}")

    def text(self, x, y, w, key, text, *, h=22, font=16, align="left", when="", tip=""):
        label = self.loc(key, text)
        hover = f'tooltip = "{self.loc(key + "_tt", tip)}"' if tip else "alwaystransparent = yes"
        self.parts.append(f'''text_single = {{
            {area(x,y,w,h)} autoresize = no align = {align}|nobaseline fontsize = {font}
            text = "{label}" {show(when)} {hover}
        }}''')

    def button(self, x, y, w, key, label, *actions, when="", tip="", valid="", down=""):
        onclick = "\n".join(f'onclick = "[{action}]"' for action in actions)
        hover = f'tooltip = "{self.loc(key + "_tt", tip)}"' if tip else ""
        enabled = f'enabled = "[{valid}]"' if valid else ""
        active = f'down = "[{down}]"' if down else ""
        self.parts.append(f'''button_standard = {{
            {area(x,y,w,34)} text = "{self.loc(key,label)}" {show(when)} {hover} {enabled} {active}
            {onclick}
        }}''')

    def start(self):
        from . import government
        access = both("GetPlayer.IsValid", "Not(IsObserver)", "IsDefaultGUIMode",
                      "Not(IsPauseMenuShown)", "Not(IsGameViewOpen('lobby_helper_window'))",
                      "Not(IsGameViewOpen('succession_event'))", "Not(IsGameViewOpen('barbershop'))",
                      gui("access"))
        self.parts.append(f'''widget = {{
            name = "w20c_house_launcher"
            layer = hud_layer
            parentanchor = bottom|hcenter
            size = {{ 166 34 }} position = {{ 0 -12 }} allow_outside = yes
            {show(both(access, neg(OPEN)))}
        ''')
        from . import voices
        for y, clear in ((0, neg(CROWDED)), (-168, CROWDED)):
            self.button(0, y, 166, "entry", "Westminster", voices.RESET, voices.CLEAR, RESET, SWITCH, SMALL, LEAVE_LAWS, government.HOME,
                    "CloseGameView('government_republic')",
                    "GetVariableSystem.Toggle('w20c_house_open')",
                    when=clear,
                    tip="Meet the House of Ministers, inspect the parliamentary families and review business in both Houses.")
        self.end()
        self.parts.append(f'''window = {{
            name = "w20c_house_window"
            layer = windows_layer
            parentanchor = center
            size = {{ 940 648 }} movable = yes
            using = Window_Background_Subwindow
            {show(both(OPEN, access))}
        ''')
        self.group(0,0,940,648,government.RECORDS)
        self.button(23, 15, 173, "home", "Government", government.HOME)
        self.text(208, 16, 305, "ministry", "Prime Minister   #high [" +
                  choose(gui("acting"), "acting", "leader") + "]#!", h=30, font=18)
        self.loc("acting", "Acting minister")
        self.loc("leader", "[" + choose(gui("labour"), "mac", "con_pm") + "]")
        self.loc("mac", "Ramsay MacDonald")
        self.loc("con_pm", "[" + choose(gui("alternate"), "nev", "stan") + "]")
        self.loc("nev", "Neville Chamberlain")
        self.loc("stan", "Stanley Baldwin")
        self.button(508, 15, 105, "tab_supply", "Supply", SWITCH, RESET, LEAVE_LAWS, voices.RESET, voices.CLEAR,
                    down=both(neg(MOTION), neg(LAWS)))
        self.button(619, 15, 142, "tab_confidence", "Confidence", voices.RESET,
                    "GetVariableSystem.Set('w20c_house_motion','yes')", RESET, LEAVE_LAWS,
                    down=both(MOTION, neg(LAWS)))
        self.button(767, 15, 103, "tab_laws", "Roads", SWITCH, RESET,
                    "GetVariableSystem.Clear('w20c_house_last')",
                    "GetVariableSystem.Clear('w20c_house_review')",
                    "GetVariableSystem.Clear('w20c_house_timetable')",
                    "GetVariableSystem.Set('w20c_house_laws','yes')",
                    down=LAWS, tip="Examine the Road Improvement Bill, seek pledges and issue orders.")
        self.group(0,0,940,648,neg(LAWS))
        self.group(23, 57, 894, 48, dark=True)
        self.summary()
        self.end()

    def summary(self):
        self.group(0, 0, 894, 48, neg(MOTION))
        from . import voices
        voices.supply_toggle(self)
        preview = both(PICKED, gui("open"))
        self.text(12,0,673,"next_supply_live","#high Next supply#!     Commitments cover either grant. The Commons needs 17 Ayes.",
                  h=48,font=16,when=voices.LIVE)
        self.text(12, 0, 870, "draft",
                  "#high Supply#!    [" + choose(LARGE,"large","small") +
                  "]      •      The Commons needs 17 Ayes",
                  h=48, font=19, when=preview)
        self.loc("small","25 gold")
        self.loc("large","75 gold")
        self.text(12, 0, 870, "unread",
                  "#high Supply#!     No division yet     •     The Commons needs 17 Ayes",
                  h=48, font=18, when=both(neg(preview), neg(gui("supply"))))
        self.text(12, 0, 687, "bill",
                  "#high Supply   [" + value("supply_grant") + "|0] gold#!     [" +
                  choose(equals("supply_passed", 1),"won","lost") +
                  "]       Commons    #P [" + value("ayes") + "|0] Ayes#!    #N [" +
                  value("noes") + "|0] Noes#!        Lords    [" + choose(gui("lords"),"peers","stopped") + "]",
                  h=48, font=16, when=voices.RECORD)
        self.loc("won", "#P Granted#!")
        self.loc("lost", "#N Refused#!")
        self.loc("peers", "#P [" + value("contents") + "|0]#!  /  #N [" + value("not_contents") + "|0]#!")
        self.loc("stopped", "No vote")
        self.end()
        self.group(0, 0, 894, 48, MOTION)
        self.text(12, 0, 870, "pending", "#high No confidence#!     17 Ayes remove the ministry    •    A tie keeps it",
                  h=48, font=18, when=gui("pending"))
        self.text(12, 0, 870, "motion",
                  "#high No confidence#!      #P [" + value("confidence_ayes") + "|0] Ayes#!      #N [" +
                  value("confidence_noes") + "|0] Noes#!       [" +
                  choose(equals("confidence_result",2),"removed","survived") + "]",
                  h=48, font=18, when=gui("motion"))
        self.loc("removed","The ministry fell")
        self.loc("survived","The ministry survived")
        self.text(12, 0, 870, "no_motion",
                  "#high Confidence#!     [" + choose(gui("resigned"),"resigned","none") + "]",
                  h=48, font=18, when=both(neg(gui("pending")), neg(gui("motion"))))
        self.loc("none","No division recorded. A Commons defeat on supply opens a challenge.")
        self.loc("resigned","The premier resigned without a division.")
        self.end()

    def roster(self, rows, status=None):
        self.loc("aye", "#P Aye#!")
        self.loc("no", "#N No#!")
        self.loc("content", "#P Content#!")
        self.loc("not_content", "#N Not content#!")
        self.loc("silent", "—")
        self.loc("undecided", "Undecided")
        self.loc("waiting", "Awaiting MPs")
        self.loc("casting", "Tie only")
        self.loc("fixed_yes", "#P Aye#!")
        self.loc("fixed_no", "#N No#!")
        from . import election
        elected = election.register(status is not None)
        arrivals = election.new_members()
        self.text(30,108,428,"gov_bench","#high Commons   /   Conservative   ·   21#!",font=18,h=28,when=neg(elected))
        self.text(480,108,426,"opp_bench","#high Commons   /   Labour   ·   8      Liberal   ·   3#!",font=18,h=28,when=neg(elected))
        self.text(30,108,428,"new_bench","#high Elected Commons   /   Conservatives 14#!",font=17,h=28,when=elected)
        self.text(480,108,426,"new_bench_two","#high Labour 15      Liberals 3      Speaker 1#!",font=17,h=28,when=elected)
        self.text(480,390,426,"lords_bench","#high House of Lords   /   7 peers#!",font=18,h=26)
        for seat in rows:
            n = int(seat["seat"])
            idx = seat["seat"]
            x = 24 if n <= 21 else 474
            y = 136 + 21 * (n - 1 if n <= 21 else n - 22) if n <= 33 else 417 + 21 * (n - 34)
            self.group(x,y,442,21,dark=n % 2 == (1 if n <= 21 else 0))
            party = {"Conservative":"Con", "Labour":"Lab", "Liberal":"Lib",
                     "Speaker":"Chair", "Lords":"Lord"}[seat["group"]]
            changed = idx in arrivals or idx in ("02", "22")
            self.text(7,0,45,"party_"+party,party,h=21,font=14,when=neg(elected) if idx in arrivals else "")
            self.text(54,0,256,"name_"+idx,"#high "+seat["name"]+"#!",h=21,font=16,
                      tip=f'{seat["group"]}   •   {seat["constituency"]}',when=neg(elected) if changed else "")
            if changed:
                if idx in arrivals:
                    self.text(7,0,45,"party_Lab","Lab",h=21,font=14,when=elected)
                row = arrivals.get(idx,seat)
                place = {"02":"Birmingham Edgbaston", "22":"Seaham"}.get(idx,row["constituency"])
                self.text(54,0,256,"elected_name_"+idx,"#high "+row["name"]+"#!",h=21,font=16,
                          tip=row["group"]+"   •   "+place,when=elected)
            (status or self.status)(idx, n)
            self.end()

    def status(self, idx, n):
        def badge(key, label, when):
            hint = "An asterisk marks a vote secured with a hook. Both kinds of commitment are binding."
            self.text(311,0,121,key,label,when=when,align="right",h=21,font=15,
                      tip=hint if key.startswith("promised_") else "")
        for motion in (False, True):
            if motion and n > 33:
                badge("peers_out","No vote",MOTION)
                continue
            tab = MOTION if motion else neg(MOTION)
            from . import voices
            ballot = gui("motion") if motion else voices.RECORD
            key = ("motion_" if motion else "vote_") + idx
            yea, nay = ("content","not_content") if n > 33 else ("aye","no")
            self.loc(key+"_other", "["+choose(equals(key,2),nay,"silent")+"]")
            badge(key,"["+choose(equals(key,1),yea,key+"_other")+"]",both(tab,ballot))
            ready = both(tab,gui("pending")) if motion else both(tab,neg(ballot))
            if n == 33:
                badge("casting","Tie only",ready)
            else:
                badge("promised_"+key,voices.pending_badge(self,idx,motion),ready)

    def footer(self):
        self.group(24,583,892,50,dark=True)
        self.button(693,8,190,"cabinet","Ministry details",CLOSE,gui("session","Execute"),
                    tip="Open the ministry's papers, including resignation and any outstanding proceedings.")
        self.group(0,0,689,50,neg(MOTION))
        self.group(0,0,689,50,gui("open"))
        self.group(0,0,689,50,neg(PICKED))
        for x, label, action, key in ((9,"25 gold",SMALL,"ordinary"),(165,"75 gold","GetVariableSystem.Set('w20c_house_large','yes')","expanded")):
            self.button(x,8,150,key,label,action,"GetVariableSystem.Set('w20c_house_proposal','yes')",
                        tip="Review a proposal before calling the vote.")
        self.text(330,0,356,"pick","Choose a bill to review before voting.",h=50)
        self.end()
        self.group(0,0,689,50,PICKED)
        self.button(9,8,184,"ordinary_call","Call division",gui("ordinary","Execute"),RESET,
                    when=neg(LARGE),valid=gui("ordinary","IsValid"))
        self.button(9,8,184,"extra_call","Call division",gui("expanded","Execute"),RESET,
                    when=LARGE,valid=gui("expanded","IsValid"))
        self.button(199,8,114,"cancel","Cancel",RESET)
        self.text(328,0,360,"risk","Defeat costs the Crown #N 25 prestige#!.",h=50)
        self.end()
        self.end()
        from . import voices
        voices.member(self,"supply")
        self.button(9,8,282,"see_pending","Review no confidence","GetVariableSystem.Set('w20c_house_motion','yes')",RESET,
                    when=gui("challenge"))
        self.text(14,0,663,"timer","Next supply vote   #high [GetCurrentDateWithDiff( GetVarTimeRemaining( "+
                  TITLE+", 'w20c_supply_closed' ) )]#!",h=50,when=gui("cooldown"))
        self.end()
        self.group(0,0,689,50,MOTION)
        self.button(9,8,200,"call_motion","Call division",gui("divide","Execute"),
                    when=gui("challenge"),valid=gui("divide","IsValid"),
                    tip="Resolve the no-confidence motion now. A tie keeps the ministry in office.")
        self.text(225,0,455,"motion_hint","Aye removes the ministry. A tie keeps it.",h=50,when=gui("challenge"))
        self.text(14,0,664,"record","Commons only   •   The Speaker breaks ties with a No.",h=50,
                  when=both(neg(gui("challenge")),neg(gui("reader"))))
        voices.member(self,"confidence")
        self.end()
        self.end()
        self.end()


def generate(path=ROSTER):
    from . import government, westminster_laws
    rows = seats(path)
    panel = Window()
    panel.start()
    panel.roster(rows)
    panel.footer()  # closes the supply and confidence view
    westminster_laws.draw(panel, rows)
    panel.end()  # register
    government.draw(panel, rows)
    panel.parts.append(f'button_close = {{ position = {{ 886 14 }} size = {{ 32 32 }} shortcut = "close_window" tooltip = "CLOSE_TOOLTIP" onclick = "[{CLOSE}]" }}')
    panel.end()  # Westminster window
    # CK3 returns its Assembly to Decrees each time that window opens. Wait for
    # that, then turn to Laws if Westminster asked for it.
    panel.parts.append("""widget = {
        name = "w20c_house_bridge"
        size = { 0 0 } alwaystransparent = yes
        state = {
            name = open_laws
            trigger_when = "[And(GetVariableSystem.Exists('w20c_open_laws'),IsGameViewOpen('government_republic'))]"
            delay = 0.1
            on_finish = "[GetVariableSystem.Set('government_republic_assembly','laws')]"
            on_finish = "[GetVariableSystem.Clear('w20c_open_laws')]"
        }
    }""")
    output = "\n".join(panel.parts) + "\n"
    if output.count("{") != output.count("}"):
        raise ValueError("Unbalanced Westminster panel")
    yield "gui/w20c_westminster.gui", output.encode("utf-8-sig")
    yield "common/scripted_guis/w20c_laws.txt", westminster_laws.bindings(rows).encode("utf-8-sig")
    lines = ["l_english:"] + [f' w20c_house_{key}:0 "{caption}"' for key,caption in panel.labels.items()]
    yield "localization/english/w20c_house_l_english.yml", ("\n".join(lines) + "\n").encode("utf-8-sig")
