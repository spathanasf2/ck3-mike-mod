"""Player controls for negotiating a local hiring condition on the Roads bill."""
from .westminster import both, gui, neg

PENDING = gui("hiring_pending")
ACCEPTED = gui("hiring_accepted")
REJECTED = gui("hiring_rejected")
DUE = gui("hiring_due")
ACTIVE = gui("hiring_active")
IMPACT = {"03":40, "22":48, "23":68, "25":71, "26":7}


def negotiation(panel):
    """One row of controls and an explanation, within the existing bill window."""
    from .westminster_laws import ACT, CANCEL, DEBATE, select, until
    offer = gui("hiring_offer", "IsValid")
    answer = gui("hiring_accept", "IsValid")
    panel.group(24, 520, 892, 61)
    panel.loc("request_proposal", "Hear MacDonald")
    panel.loc("my_proposal", "Offer local hiring")
    panel.loc("own_clause", "Propose local jobs")
    panel.loc("offer_caption",select(gui("labour"),"own_clause","my_proposal"))
    panel.button(6, 3, 204, "offer_clause", select(gui("hiring_macdonald"),"offer_caption","request_proposal"),
                 gui("hiring_offer","Execute"),CANCEL,when=offer,valid=offer,
                 tip="Bring forward a local hiring clause. No votes are pledged by making an offer.")
    panel.text(224,0,660,"proposal_trade","Local hiring   •   First order costs 5 more gold for +10 popular opinion.",h=40,when=offer)
    panel.button(6,3,151,"accept_clause","Accept clause",gui("hiring_accept","Execute"),CANCEL,
                 when=answer,valid=answer,tip="Accept the higher first cost. Up to five MPs reconsider unless already committed.")
    panel.button(162,3,130,"reject_clause","Reject",gui("hiring_reject","Execute"),CANCEL,
                 when=answer,valid=gui("hiring_reject","IsValid"),tip="Keep the 20-gold order. The offer cannot be reopened on this bill.")
    panel.text(306,0,578,"awaiting_reply","Arrows show likely shifts. First order costs 25 gold for +10 opinion.",h=40,when=answer)
    panel.text(10,0,860,"offer_lodged","MacDonald has proposed local hiring. The Prime Minister can now accept or reject it.",
               when=both(PENDING,neg(answer)),h=40)
    panel.text(10,0,860,"agreed","Local hiring agreed   •   Only uncommitted votes can shift. Prior pledges stand.",
               when=ACCEPTED,h=40)
    panel.text(10,0,860,"rejected","Local hiring rejected   •   Orders still cost 20 gold. Voting chances are unchanged.",
               when=REJECTED,h=40)
    idle = both(neg(offer),neg(ACCEPTED),neg(PENDING),neg(REJECTED))
    panel.text(10,0,868,"base_odds","Starting chances reflect each MP’s priorities. Silk & Silver adds opinion and preparation.",
               when=both(idle,neg(ACT)),h=40)
    panel.text(10,0,868,"repeal_cost","Repeal ends authority for new spending. Existing work continues to expiry.",
               when=both(idle,ACT),h=40)
    first_week = both(gui("debate_first_week"), neg(ACT))
    panel.text(10,37,871,"terms","A change of ministry ends unvoted offers and pledges. Lobbying costs are never refunded.",
               h=23,font=15,when=neg(DEBATE))
    panel.text(10,37,871,"reply_day","An AI premier answers a pending offer on "+until("debate_reply_day")+
               ". A player can answer until the vote.",h=23,font=15,when=first_week)
    panel.text(10,37,871,"final_week","The scheduled division will use your last commitments. A change of ministry cancels the debate.",
               h=23,font=15,when=both(DEBATE,neg(first_week)))
    panel.end()
