"""Name each state and its ruler as English speakers did on each date.

CK3 cannot tell 1901 from 1929 when it names a title. A quiet realm law can.
data/map/forms.csv gives every state its name and form. A row without a realm
word is a name that stands alone, like the Ottoman Empire. The law changes
nothing else.
"""
import re
from collections import defaultdict

LAWS = "common/laws/04_w20c_state_forms.txt"
GROUP = "common/law_groups/04_w20c_state_forms.txt"
WORDS = "common/flavorization/w20c_state_forms.txt"
EFFECT = "common/scripted_effects/w20c_state_forms.txt"
ENGLISH = "localization/english/w20c_state_forms_l_english.yml"
TIER = {"h": "hegemony", "e": "empire", "k": "kingdom", "d": "duchy", "c": "county"}


def state_key(r):
    """The quiet law that carries one style, such as Kingdom, King, Queen."""
    from .realms import slug
    return "w20c_form_" + slug("_".join(filter(None, (r["realm"], r["ruler"], r["ruler_f"]))))


def generate(rows, slug):
    """Return the runtime files. rows come from forms.csv."""
    # The governors of Persia and Ethiopia were princes.
    royal = {r["title"] for r in rows if r.get("owner") in ("IRN", "ETH")}
    forms, titles, start, alone = {}, defaultdict(set), defaultdict(list), defaultdict(list)
    for r in rows:
        words = (r["realm"], r["ruler"], r["ruler_f"])
        key = "w20c_form_" + slug("_".join(filter(None, words)))
        if forms.setdefault(key, words) != words:
            raise ValueError(f"two wordings for {key}")
        titles[key].add(r["title"])
        start[int(r["year"])].append((r["title"], key))
        if not r["realm"]:
            alone[int(r["year"])].append(r["title"])
    group = ("# Names only. No flag, so the laws stay out of the My Realm window.\n"
             "w20c_state_form = {\n\tdefault = w20c_form_ordinary\n}\n")
    laws = "".join(f"{k} = {{\n\tlaw_group_type = w20c_state_form\n\tindex = {i}\n\tcan_have = {{ always = yes }}\n"
                   f"\tcan_pass = {{ always = no }}\n\tshould_start_with = {{ always = {'yes' if not i else 'no'} }}\n}}\n\n"
                   for i, k in enumerate(["w20c_form_ordinary", *sorted(forms)]))
    script, words = [], {}
    for key in sorted(forms):
        realm, ruler, lady = forms[key]
        for rank, tier in TIER.items():
            here = sorted(t for t in titles[key] if t[0] == rank)
            if not here:
                continue
            common = (f"\ttier = {tier}\n\tpriority = 600\n\trealm_laws = {{ {key} }}\n\ttitles = {{ {' '.join(here)} }}\n"
                      "\tflavourization_rules = {\n\t\ttop_liege = no\n\t\tignore_top_liege_government = yes\n\t}\n}\n")
            name = f"{key}_{tier}"
            script += [f"{name}_ruler = {{\n\ttype = character\n\tgender = male\n\tspecial = holder\n" + common,
                       f"{name}_lady = {{\n\ttype = character\n\tgender = female\n\tspecial = holder\n"
                       + (common.replace("\t\ttop_liege", "\t\tonly_holder = yes\n\t\ttop_liege") if lady == ruler else common)]
            words.update({f"{name}_ruler": ruler, f"{name}_lady": lady})
            if lady == ruler:       # a president's wife is not a president
                script.append(f"{name}_wife = {{\n\ttype = character\n\tgender = female\n\tspecial = holder\n"
                              + common.replace("priority = 600", "priority = 599"))
                # nor are his children princes
                plain = [t for t in here if t not in royal]
                for child, gender, word in (("son", "male", "Mr"), ("daughter", "female", "Miss")) if plain else ():
                    script.append(f"{name}_{child} = {{\n\ttype = character\n\tgender = {gender}\n\tspecial = ruler_child\n"
                                  + common.replace(" ".join(here), " ".join(plain)))
                    words[f"{name}_{child}"] = word
                words[f"{name}_wife"] = "Lady" if re.search("Governor|Commissioner|Viceroy|Lieutenant|Resident|Agent", ruler) else "Madame"
            if realm:
                script.append(f"{name}_realm = {{\n\ttype = title\n" + common)
                words[f"{name}_realm"] = realm
    effect = ["# Set at the start of a game, and kept by whoever inherits the state.\nw20c_state_forms_effect = {\n"]
    for year, entries in sorted(start.items()):
        effect.append(f"\tif = {{\n\t\tlimit = {{ game_start_date = {year}.1.1 }}\n")
        effect += [f"\t\ttitle:{t}.holder ?= {{ if = {{ limit = {{ NOT = {{ has_realm_law = {k} }} }} "
                   f"add_realm_law_skip_effects = {k} }} }}\n" for t, k in entries]
        effect += [f"\t\ttitle:{t} = {{ set_definitive_form = {'yes' if t in alone[year] else 'no'} }}\n" for t, _ in entries
                   if t in alone[year] or t[0] != "c"]
        effect.append("\t}\n")
    effect.append("\t# States are named after their land, never after the ruling family.\n"
                  "\tevery_ruler = {\n\t\tevery_held_title = {\n\t\t\tlimit = { tier >= tier_duchy }\n"
                  "\t\t\tset_can_be_named_after_dynasty = no\n\t\t}\n\t}\n}\n")
    yml = "l_english:\n" + "".join(f' {k}:0 "{v}"\n' for k, v in sorted(words.items()))
    return {GROUP: group, LAWS: laws, WORDS: "\n".join(script), EFFECT: "".join(effect), ENGLISH: yml}
