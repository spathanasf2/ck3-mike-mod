"""Check Westminster notices against CK3 factions and outbreaks in a disposable 1929 campaign."""
from .campaign_probe import Scenario, arguments
from .voice_probe import OPENING


QUIET = "w20c_bulletin_tax_trigger = no w20c_bulletin_health_trigger = no"
OUTSIDER = f"title:e_france.holder = {{ w20c_bulletin_reader_trigger = no {QUIET} }}"
INFECTED = "has_province_with_epidemic = { intensity = any }"


def readers(tax, health):
    """Baldwin, the Crown and a peer see the same notices. France sees neither."""
    state = f"""w20c_bulletin_reader_trigger = yes
        w20c_bulletin_tax_trigger = {tax} w20c_bulletin_health_trigger = {health}"""
    return f"""is_ai = no {state} title:e_britannia.holder = {{ {state} }}
        character:{OPENING[34]} = {{ {state} }} {OUTSIDER}"""


def scenario():
    test = Scenario("Westminster tax and health notices")
    check = test.expect
    # Keep the faction below its demand threshold. Everything from creation
    # through disbanding runs in one event, with no intervening monthly tick.
    test.step(f"""
        {check("quiet start", readers("no", "no"))}
        title:c_middlesex = {{
            title_create_faction = {{ type = peasant_faction target = title:e_britannia.holder }}
        }}
        title:e_britannia.holder = {{
            random_targeting_faction = {{
                faction_type = peasant_faction
                limit = {{ any_faction_county_member = {{ this = title:c_middlesex }} }}
                save_scope_as = county_protest
                add_faction_discontent = 50
            }}
        }}
        {check("county at fifty", "exists = scope:county_protest scope:county_protest = { faction_discontent = 50 NOT = { exists = faction_war } }")}
        {check("boundary quiet", readers("no", "no"))}
        scope:county_protest ?= {{ add_faction_discontent = 1 }}
        {check("county at fifty one", "exists = scope:county_protest scope:county_protest = { faction_discontent = 51 }")}
        {check("tax warning", readers("yes", "no"))}
        scope:county_protest ?= {{ add_faction_discontent = -1 }}
        {check("warning lifted", readers("no", "no"))}
        scope:county_protest ?= {{ destroy_faction = yes }}

        title:b_paris.title_province = {{ create_epidemic_outbreak = {{ type = dysentery intensity = minor }} }}
    """)
    # Allow each outbreak a daily tick before testing the county state.
    test.step(f"""
        {check("outbreak abroad", f"title:c_ile_de_france = {{ {INFECTED} }}")}
        {check("foreign outbreak ignored", readers("no", "no"))}
        title:b_london.title_province = {{ create_epidemic_outbreak = {{ type = measles intensity = minor }} }}
    """)
    test.step(f"""
        {check("Middlesex affected", f"title:c_middlesex = {{ holder = title:e_britannia.holder {INFECTED} }}")}
        {check("health warning", readers("no", "yes"))}
    """)
    return test


if __name__ == "__main__":
    args = arguments(__doc__)
    raise SystemExit(int(bool(scenario().run(args.game.resolve(), args.without_silk))))
