"""The Families tab must show the same forty seats as the current Assembly."""
import unittest

from tools import government, westminster
from tools.election import new_members
from tools.script import blocks, scalar
from tools.westminster import both, gui, neg
from tools.westminster_laws import select


class FamiliesTabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        panel = westminster.Window()
        government.family_roll(panel, westminster.seats())
        cls.labels = panel.labels
        register = westminster.Window()
        register.roster(westminster.seats())
        cls.labels_for_register = register.labels
        root = dict(blocks("\n".join(panel.parts)))["widget"]
        cls.pages = [[card for kind, card in blocks(page) if kind == "widget"]
                     for kind, page in blocks(root) if kind == "widget"]

    def roll(self, returned):
        self.assertEqual(len(self.pages), 4)
        expected = gui("new_house") if returned else neg(gui("new_house"))
        for page in self.pages:
            # A card's own visibility precedes the separate portrait validity check.
            cards = [card for card in page if scalar(card.partition("portrait_head_small")[0],
                                                      "visible") in ("", f"[{expected}]")]
            self.assertEqual(len(cards), 10)
            yield from cards

    def test_each_roll_has_the_correct_live_holder_and_actions(self):
        incoming = new_members()
        self.assertEqual(set(incoming), {"10", "11", "12", "16", "17", "20", "21"})
        self.assertEqual(sum(map(len, self.pages)), 47)
        for returned in (False, True):
            for row, title, card in zip(westminster.seats(), government.titles(), self.roll(returned), strict=True):
                seat = row["seat"]
                changed = returned and seat in incoming
                with self.subTest(returned=returned, seat=seat):
                    if changed:
                        row = incoming[seat]
                        title = "c_nf_w20c_return_" + seat
                    source = f"GetTitleByKey('{title}').GetHolder"
                    self.assertIn(f'datacontext = "[{source}]"', card)
                    self.assertIn(f"ToggleFilteredCharacterInteractionMenu({source},'assembly_interaction')", card)
                    self.assertIn(both(source+".IsValid", neg(source+".IsLocalPlayer")), card)
                    keys = [scalar(body, "text").removeprefix("w20c_house_")
                            for kind, body in blocks(card) if kind == "text_single"]
                    holder, _, place, party, roads_done, position, grant, closed, motion, idle, native = keys
                    self.assertEqual((roads_done,closed,idle),("roads_done","supply_closed","confidence_closed"))
                    self.assertEqual(grant,"supply_seat_"+seat)
                    self.assertEqual(motion,"confidence_seat_"+seat)
                    if int(seat) > 33:
                        self.assertEqual(self.labels[motion],"Commons only")
                    elif seat == "33":
                        self.assertEqual(self.labels[grant],"Casting No on a tie")
                        self.assertEqual(self.labels[motion],self.labels[grant])
                    else:
                        for caption,which in ((grant,"supply"),(motion,"confidence")):
                            self.assertEqual(self.labels[caption],self.labels_for_register["promised_"+
                                             ("motion_" if which == "confidence" else "vote_")+seat])
                    self.assertIn(government.CONFIDENCE,card)
                    self.assertIn(government.SUPPLY,card)
                    self.assertIn(government.ROADS,card)
                    self.assertIn(source+".GetFirstNameNoTooltip", self.labels[holder])
                    self.assertEqual(self.labels[party], row["group"])
                    if seat not in ("02", "22"):
                        self.assertEqual(self.labels[place], f"{seat}    {row['constituency']}")
                    self.assertEqual(position, "position_speaker" if seat == "33" else "position_"+seat)
                    key = seat + ("_returned" if changed else "")
                    self.assertEqual(native, "session_"+key)
                    active = "session_active_"+key
                    self.assertIn("w20c_house_session_other_"+key, self.labels[active])
                    self.assertIn("w20c_house_session_unseated",self.labels[native])
                    self.assertIn(f"w20c_house_native_seated').IsShown(GuiScope.SetRoot({source}.MakeScope)", self.labels[native])
                    for vote in ("aye", "bound", "no"):
                        caption = self.labels["session_other_"+key if vote == "no" else active]
                        self.assertIn(f"w20c_house_native_{vote}').IsShown(GuiScope.SetRoot({source}.MakeScope)", caption)

    def test_constituencies_change_with_the_house(self):
        for seat, first, second in (("02", "Birmingham Ladywood", "Birmingham Edgbaston"),
                                    ("22", "Aberavon", "Seaham")):
            self.assertEqual(self.labels[f"seat_{int(seat)-1}"],
                             select(gui("new_house"), "family_next_"+seat, "family_first_"+seat))
            self.assertEqual(self.labels["family_first_"+seat], f"{seat}    {first}")
            self.assertEqual(self.labels["family_next_"+seat], f"{seat}    {second}")
        for seat in ("17", "20"):
            self.assertEqual(self.labels[f"seat_{int(seat)-1}_returned"], f"{seat}    Oldham")

    def test_roads_uses_current_declarations_and_the_serving_premier(self):
        for seat in new_members():
            self.assertIn(gui("ayes_"+seat), self.labels["position_"+seat])
            self.assertIn(gui("noes_"+seat), self.labels["not_yes_"+seat])
        automatic = {
            "01": both(neg(gui("alternate")), neg(gui("labour"))),
            "02": gui("alternate"),
            "22": f"Or({gui('labour')},{gui('bound_22')})",
        }
        for seat, guard in automatic.items():
            self.assertEqual(self.labels["position_"+seat], select(guard, "position_pledge", "voluntary_"+seat))
            self.assertIn(gui("ayes_"+seat), self.labels["voluntary_"+seat])
            self.assertIn(gui("noes_"+seat), self.labels["not_yes_"+seat])

    def test_only_members_and_crown_can_open_native_session_from_westminster(self):
        shell = westminster.Window()
        government.draw(shell,westminster.seats())
        root = dict(blocks("\n".join(shell.parts)))["widget"]
        top = {scalar(body,"text"):body for key,body in blocks(root) if key == "button_standard"}
        session = top["w20c_house_current_session"]
        self.assertIn(government.SESSION,session)
        self.assertIn("InGameBottomBar.OpenVotingSessionInfo",session)
        self.assertIn(government.ACCESS,government.SESSION)
        self.assertIn(government.LIVE,government.SESSION)
        self.assertIn(both(government.ACCESS,neg(government.SESSION)),top["w20c_house_assembly"])
        self.assertIn(neg(government.ACCESS),top["w20c_house_register"])
        self.assertIn(government.CLEAR_FILTER,top["w20c_house_families"])
