"""Four-stage classification engine & overhaul protection for RobCo Leveled List Wizard."""

import os
import re
from typing import Dict, List, Set, Tuple

try:
    from .robco_data import (
        WEAPON_LISTS, ARMOR_LISTS, CREATURE_LISTS, _FID_TO_LABEL,
        _WEAPON_FIDS, _ARMOR_FIDS, _TIERS,
        ADDON_MIRRORS, ADDON_KW_RULES, ADDON_EX_RULES,
    )
except ImportError:
    from robco_data import (
        WEAPON_LISTS, ARMOR_LISTS, CREATURE_LISTS, _FID_TO_LABEL,
        _WEAPON_FIDS, _ARMOR_FIDS, _TIERS,
        ADDON_MIRRORS, ADDON_KW_RULES, ADDON_EX_RULES,
    )

BUILTIN_PROTECTED_OVERHAULS = {
    "wearetheminutemen.esp", "militarizedminutemen.esp", "supermutantredux.esp",
    "raideroverhaul.esp", "fcom.esp", "mutantmenagerie.esm",
    "farharbor.esm", "nukaworld.esm", "robot.esm",
    "dlcrobot.esm", "dlccoast.esm", "dlcnukaworld.esm",
}


def is_protected_overhaul(plugin_name: str, parsed: dict = None) -> bool:
    """Return True if a plugin is a faction/NPC overhaul whose hierarchy should not be stripped."""
    low = plugin_name.strip().lower()
    if low in BUILTIN_PROTECTED_OVERHAULS:
        return True
    if any(sk in low for sk in ("reinforcement", "encounter", "patrols", "spawner")):
        return True
    faction_kws = ("watm", "fcom", "faction", "raider", "gunner", "supermutant", "brotherhood", "institute", "minutemen", "synth", "ghoul", "creature")
    overhaul_kws = ("overhaul", "redux", "hierarchy", "expanded")
    if any(fk in low for fk in faction_kws) and any(ok in low for ok in overhaul_kws):
        return True
    if any(ok in low for ok in ("overhaul", "redux")) and parsed and len(parsed.get("npc_list", [])) >= 10:
        return True
    if parsed and parsed.get("edits_vanilla_npcs"):
        if not (parsed.get("weap_families") or parsed.get("armo_list")):
            return True
    return False


# ---------------------------------------------------------------------------
# Stage 1: Author Graph Parent-List Lookup
# ---------------------------------------------------------------------------
_PARENT_LL_TO_FACTION: Dict[str, str] = {}
for _lbl, _fid in WEAPON_LISTS + ARMOR_LISTS + CREATURE_LISTS:
    _grp = _lbl.split(" -> ", 1)[0].lower()
    if "raider" in _grp: _PARENT_LL_TO_FACTION[_fid.lower()] = "Raider"
    elif "forged" in _grp: _PARENT_LL_TO_FACTION[_fid.lower()] = "Forged"
    elif "gunner" in _grp: _PARENT_LL_TO_FACTION[_fid.lower()] = "Gunner"
    elif "brotherhood" in _grp: _PARENT_LL_TO_FACTION[_fid.lower()] = "BoS"
    elif "minutemen" in _grp: _PARENT_LL_TO_FACTION[_fid.lower()] = "Minutemen"
    elif "railroad" in _grp: _PARENT_LL_TO_FACTION[_fid.lower()] = "Railroad"
    elif "institute" in _grp: _PARENT_LL_TO_FACTION[_fid.lower()] = "Institute"
    elif "triggermen" in _grp: _PARENT_LL_TO_FACTION[_fid.lower()] = "Triggerman"
    elif "super mutant" in _grp: _PARENT_LL_TO_FACTION[_fid.lower()] = "SuperMutant"
    elif "children of atom" in _grp: _PARENT_LL_TO_FACTION[_fid.lower()] = "ChildrenOfAtom"
    elif "rust devil" in _grp: _PARENT_LL_TO_FACTION[_fid.lower()] = "RustDevil"
    elif "trapper" in _grp: _PARENT_LL_TO_FACTION[_fid.lower()] = "Trapper"
    elif "operators" in _grp: _PARENT_LL_TO_FACTION[_fid.lower()] = "Operators"
    elif "disciples" in _grp: _PARENT_LL_TO_FACTION[_fid.lower()] = "Disciples"
    elif "pack" in _grp: _PARENT_LL_TO_FACTION[_fid.lower()] = "Pack"


def _stage1_author_graph(fid: str, item_parent_lls: dict) -> str:
    """Check if the mod author explicitly placed this item into a faction vanilla/DLC list."""
    parents = item_parent_lls.get(fid, [])
    for p_fid in parents:
        fac = _PARENT_LL_TO_FACTION.get(p_fid.lower())
        if fac:
            return fac
    return ""


# ---------------------------------------------------------------------------
# Stage 2: Armor Slot & Set Normalizer
# ---------------------------------------------------------------------------
def group_armor_sets(armo_records: List[dict]) -> List[dict]:
    """Group ARMO records into deduplicated sets by mesh subfolder/EDID prefix, keeping matching accessories."""
    groups: Dict[str, List[dict]] = {}
    for rec in armo_records:
        mesh = (rec.get("mesh_path") or "").replace("/", "\\").lower()
        folder = os.path.dirname(mesh) if "\\" in mesh else ""
        if not folder:
            ed = re.sub(r"_(torso|chest|arm|leg|helmet|hood|hat|glove|gauntlet|mask|pack|bag|l|r|left|right|\d+)$", "", (rec.get("edid") or "").lower())
            folder = ed or rec.get("form_id", "")
        groups.setdefault(folder, []).append(rec)

    bundled_sets = []
    for key, members in groups.items():
        primary = [m for m in members if m.get("armor_arch") in ("Monolithic Outfit", "Underarmor", "Modular Armor", "Power Armor")]
        accessories = [m for m in members if m.get("armor_arch") in ("Headgear", "Gloves/Hands", "Accessory")]
        if not primary:
            for acc in accessories:
                bundled_sets.append(acc)
            continue

        deduped = []
        used_slots = 0
        for p in sorted(primary, key=lambda x: (-x.get("stat", 0), x.get("edid", ""))):
            sl = p.get("armo_slots", 0)
            if sl and (used_slots & sl):
                bundled_sets.append(p)
            else:
                deduped.append(p)
                used_slots |= sl
        for acc in accessories:
            sl = acc.get("armo_slots", 0)
            if not sl or not (used_slots & sl):
                deduped.append(acc)
                used_slots |= sl

        if len(deduped) == 1:
            bundled_sets.append(deduped[0])
        else:
            rep = deduped[0]
            bundled_sets.append({
                "type": "ARMO_SET", "category": "ARMO", "form_id": rep["form_id"],
                "edid": f"Set_{rep['edid']}", "name": f"{rep['name']} [Complete Set - {len(deduped)} pcs]",
                "members": deduped, "armor_arch": rep.get("armor_arch", "Modular Armor"),
                "armo_slots": used_slots, "mesh_path": rep.get("mesh_path", ""),
                "kw_edids": rep.get("kw_edids", []), "stat": max(m.get("stat", 0) for m in deduped),
                "is_unique": all(m.get("is_unique") for m in deduped),
                "use_all": True,
            })
    return bundled_sets

# ---------------------------------------------------------------------------
# Stage 3: Word-Boundary & Asset Scorer
# ---------------------------------------------------------------------------
_FACTION_TOKENS: Dict[str, Tuple[str, ...]] = {
    "BoS": ("brotherhood", "bos", "paladin", "knight", "scribe", "lancer", "sentinel", "elder", "initiate", "prydwen", "maxson", "t60", "t-60", "vertibird"),
    "Enclave": ("enclave", "x-01", "x01", "x-02", "x02", "hellfire", "tesla", "apa", "advanced power armor", "raven rock"),
    "Gunner": ("gunner", "gunners", "mercenary", "pmc", "tactical", "specops", "operator", "conscript", "brigadier"),
    "Raider": ("raider", "raiders", "scrap", "pipe", "rust", "scav", "scavver", "junk", "makeshift", "wasteland", "cage armor", "spike armor", "drifter", "sack hood"),
    "Forged": ("forged", "ironworks", "slag", "pyro", "flamer", "incinerator", "napalm"),
    "Minutemen": ("minutemen", "minuteman", "militia", "musket", "colonial", "preston", "garvey", "flare", "artillery"),
    "Railroad": ("railroad", "desdemona", "tinker", "deacon", "covert", "deliverer", "railway", "armored coat", "switchboard"),
    "Institute": ("institute", "synth", "courser", "kellogg", "cit", "directorate", "bioscience", "srb"),
    "SuperMutant": ("supermutant", "super mutant", "behemoth", "overlord", "primus", "brute", "suicider", "skirmisher", "mutant", "strong", "virgil", "super sledge"),
    "Triggerman": ("triggerman", "triggermen", "mobster", "mafia", "gangster", "tommy", "submachine", "fedora"),
    "ChildrenOfAtom": ("children of atom", "childrenofatom", "atom", "radium", "gamma", "zealot", "inquisitor", "confessor", "crusader"),
    "RustDevil": ("rust devil", "rustdevil", "automaton", "mechanist"),
    "Trapper": ("trapper", "lobster", "harbor", "coastal", "fisherman"),
    "Operators": ("operators", "mags", "william"),
    "Disciples": ("disciples", "nisha", "savoy"),
    "Pack": ("pack", "mason", "colorful"),
    "AtomCats": ("atom cats", "atomcats", "zeller", "rowdy"),
}

_TOKEN_REGEX: Dict[str, re.Pattern] = {
    fac: re.compile(r"(?<![a-z0-9])(?:" + "|".join(re.escape(t) for t in toks) + r")(?![a-z0-9])", re.IGNORECASE)
    for fac, toks in _FACTION_TOKENS.items()
}


def _stage3_score_faction(rec: dict, plugin_name: str, mod_folder: str) -> Tuple[str, int]:
    """Return (best_faction, confidence_score) using strict word boundaries & source authority."""
    scores: Dict[str, int] = {}
    def _split_camel(s: str) -> str:
        s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", s)
        s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", s)
        return s.replace("_", " ").replace("-", " ")
    edid_txt = _split_camel(f"{rec.get('edid', '')} {' '.join(rec.get('kw_edids', []))}")
    full_txt = rec.get("name", "")
    mesh_txt = (rec.get("mesh_path") or "").replace("\\", " ").replace("/", " ").replace("_", " ")
    pkg_txt = f"{plugin_name} {mod_folder}".replace("_", " ").replace("-", " ")

    for fac, rx in _TOKEN_REGEX.items():
        pts = 0
        if edid_txt and rx.search(edid_txt): pts += 5
        if full_txt and rx.search(full_txt): pts += 4
        if mesh_txt and rx.search(mesh_txt): pts += 3
        if pkg_txt and rx.search(pkg_txt): pts += 1
        if pts > 0:
            scores[fac] = pts

    if not scores:
        return "Gen", 0
    best_fac, best_pts = max(scores.items(), key=lambda kv: kv[1])
    if best_pts < 3:
        return "Gen", best_pts
    return best_fac, best_pts


# ---------------------------------------------------------------------------
# Stage 4: Pool Matrix & Conditional DLC Guardrail Router
# ---------------------------------------------------------------------------
_WEAP_CLS_TO_POOL: Dict[str, str] = {
    "pistol": "Pistol", "smg": "SMG", "shotgun": "Shotgun",
    "rifle": "Rifle", "auto_rifle": "AutoRifle", "sniper": "Sniper",
    "heavy": "Heavy", "melee": "Melee",
}

_AVAILABLE_POOLS: Set[str] = {
    "Gen_Ball_Pistol", "Gen_Ball_SMG", "Gen_Ball_Shotgun", "Gen_Ball_Rifle",
    "Gen_Ball_AutoRifle", "Gen_Ball_Sniper", "Gen_Ball_Heavy", "Gen_Ball_Melee",
    "Gen_Ener_Pistol", "Gen_Ener_SMG", "Gen_Ener_Shotgun", "Gen_Ener_Rifle",
    "Gen_Ener_AutoRifle", "Gen_Ener_Sniper", "Gen_Ener_Heavy", "Forged_Fire",
    "Raider_Ball_Pistol", "Raider_Ball_SMG", "Raider_Ball_Shotgun", "Raider_Ball_Rifle",
    "Raider_Ball_AutoRifle", "Raider_Ball_Sniper", "Raider_Ball_Heavy", "Raider_Ball_Melee",
    "Raider_Ener_Pistol", "Raider_Ener_Rifle",
    "BoS_Ball_Pistol", "BoS_Ball_Rifle", "BoS_Ball_AutoRifle", "BoS_Ball_Heavy",
    "BoS_Ener_Pistol", "BoS_Ener_Rifle", "BoS_Ener_AutoRifle", "BoS_Ener_Heavy",
    "Gunner_Ball_Pistol", "Gunner_Ball_SMG", "Gunner_Ball_Shotgun", "Gunner_Ball_Rifle",
    "Gunner_Ball_AutoRifle", "Gunner_Ball_Sniper", "Gunner_Ball_Heavy",
    "Gunner_Ener_Rifle", "Gunner_Ener_AutoRifle",
    "Institute_Ener_Pistol", "Institute_Ener_Rifle", "Institute_Ener_AutoRifle", "Institute_Ener_Heavy",
    "Minutemen_Ball_Rifle", "Minutemen_Ball_AutoRifle",
    "Railroad_Ball_Pistol", "Railroad_Ball_SMG", "Railroad_Ball_Rifle",
    "Railroad_Ener_Pistol", "Railroad_Ener_Rifle",
    "SuperMutant_Ball_Pistol", "SuperMutant_Ball_SMG", "SuperMutant_Ball_Shotgun",
    "SuperMutant_Ball_Rifle", "SuperMutant_Ball_AutoRifle", "SuperMutant_Ball_Heavy", "SuperMutant_Ball_Melee",
    "SuperMutant_Ener_Rifle", "SuperMutant_Ener_AutoRifle", "SuperMutant_Ener_Heavy",
    "Triggerman_Ball_Pistol", "Triggerman_Ball_SMG",
}

_ARMO_FAC_POOL: Dict[str, str] = {
    "Raider": "Raider_ARMO_Outfit", "Gunner": "Gunner_ARMO_Outfit",
    "BoS": "BoS_ARMO_Soldier", "Minutemen": "Minutemen_ARMO_Outfit",
    "Railroad": "Railroad_ARMO_Outfit", "Institute": "Institute_ARMO_Synth",
    "Forged": "Forged_ARMO_Outfit", "Operators": "Operators_ARMO_Outfit",
    "Disciples": "Disciples_ARMO_Outfit", "Pack": "Pack_ARMO_Outfit",
    "Trapper": "Trapper_ARMO_Body",
}


def route_record_to_pools(rec: dict, plugin_name: str = "", mod_folder: str = "", item_parent_lls: dict = None, allow_sm_all_weapons: bool = False) -> List[str]:
    """Run the 4-stage pipeline to return target 'POOL::...' keys for a WEAP, ARMO, or NPC_ record."""
    cat = rec.get("category", "WEAP")
    fid = rec.get("form_id", "")
    blob = f"{rec.get('edid', '')} {rec.get('name', '')} {' '.join(rec.get('kw_edids', []))}".lower()

    for ex in ADDON_EX_RULES:
        if any(k.lower() in f'{blob} {plugin_name}'.lower() for k in ex.get("keywords", [])):
            return []

    fac = _stage1_author_graph(fid, item_parent_lls or {})
    if not fac:
        fac, _ = _stage3_score_faction(rec, plugin_name, mod_folder)

    # Custom JSON keyword overrides
    for rule in ADDON_KW_RULES:
        if rule.get("category", cat) == cat and any(k.lower() in f'{blob} {plugin_name}'.lower() for k in rule.get("keywords", [])):
            return [t for t in rule.get("targets", []) if t.startswith("POOL::")]

    if cat == "WEAP":
        if rec.get("is_fire") or any(k in f'{blob} {plugin_name}'.lower() for k in ("flamer", "incinerator", "napalm")):
            return ["POOL::Forged_Fire"]
        dmg = "Ener" if rec.get("is_energy") else "Ball"
        wc = rec.get("weap_class") or ""
        if wc in ("", "rifle"):
            if any(k in f'{blob} {plugin_name}'.lower() for k in ("shotgun", "scattergun", "saiga", "aa12", "jackhammer", "streetsweeper", "sawedoff")): wc = "shotgun"
            elif any(k in f'{blob} {plugin_name}'.lower() for k in ("smg", "submachine", "grease", "mp40", "mp9", "ppsh", "ump", "tomacuzi", "kiparis", "suomi")): wc = "smg"
            elif any(k in f'{blob} {plugin_name}'.lower() for k in ("pistol", "revolver", "handgun", "1911", "luger", "sidearm", "mauser", "c96")): wc = "pistol"
            elif any(k in f'{blob} {plugin_name}'.lower() for k in ("sniper", "anti-materiel", "antimateriel", "wa2000", "dks")): wc = "sniper"
            elif any(k in f'{blob} {plugin_name}'.lower() for k in ("minigun", "gatling", "missile", "launcher", "autocannon", "machinegun", "m60", "mg3", "bren", "microgun", "bfg")): wc = "heavy"
            elif any(k in f'{blob} {plugin_name}'.lower() for k in ("melee", "unarmed", "sword", "knife", "axe", "sledge", "fist", "gauntlet", "sabre", "drill")): wc = "melee"
            else: wc = "rifle"
        arch = _WEAP_CLS_TO_POOL.get(wc, "Rifle")
        if arch == "Melee":
            dmg = "Ball"
        if fac == "SuperMutant" and not allow_sm_all_weapons:
            is_1h = any(k in f'{blob} {plugin_name}'.lower() for k in ("1h", "onehand", "knife", "switchblade", "baton", "machete", "sword", "dagger", "knuckle", "fist"))
            if dmg == "Ener" or arch in ("Pistol", "SMG", "Shotgun") or (arch == "Melee" and is_1h):
                fac = "Gen"
        if fac == "Enclave":
            fac = "Gunner" if dmg == "Ball" else "BoS"
        elif fac in ("RustDevil", "Trapper", "Operators", "Disciples", "Pack", "Forged"):
            fac = "Raider"
        elif fac in ("ChildrenOfAtom", "AtomCats"):
            fac = "Gen"
        cand = f"{fac}_{dmg}_{arch}"
        if cand in _AVAILABLE_POOLS:
            return [f"POOL::{cand}"]
        gen_cand = f"Gen_{dmg}_{arch}"
        if gen_cand in _AVAILABLE_POOLS:
            return [f"POOL::{gen_cand}"]
        return ["POOL::Gen_Ball_Rifle"]

    if cat == "ARMO":
        arch = rec.get("armor_arch", "Modular Armor")
        if arch == "Power Armor":
            if fac == "BoS": return ["POOL::BoS_ARMO_PowerArmor"]
            if fac == "Raider": return ["POOL::Raider_ARMO_PowerArmor"]
            if fac == "Gunner": return ["POOL::Gunner_ARMO_PowerArmor"]
            return ["POOL::Gen_ARMO_PowerArmor"]
        if fac == "BoS":
            if any(k in f'{blob} {plugin_name}'.lower() for k in ("scribe", "field", "science")): return ["POOL::BoS_ARMO_Scribe"]
            if any(k in f'{blob} {plugin_name}'.lower() for k in ("pilot", "lancer", "flight", "bomber")): return ["POOL::BoS_ARMO_Pilot"]
            return ["POOL::BoS_ARMO_Soldier"]
        if fac == "Institute":
            if any(k in f'{blob} {plugin_name}'.lower() for k in ("lab", "coat", "scientist", "doctor", "division")): return ["POOL::Institute_ARMO_Lab"]
            return ["POOL::Institute_ARMO_Synth"]
        if fac == "Raider" and any(k in f'{blob} {plugin_name}'.lower() for k in ("boss", "heavy", "warden", "cage", "spike")):
            return ["POOL::Raider_ARMO_Boss"]
        if fac == "Gunner" and any(k in f'{blob} {plugin_name}'.lower() for k in ("boss", "officer", "commander", "major", "captain")):
            return ["POOL::Gunner_ARMO_Boss"]
        if fac in _ARMO_FAC_POOL:
            return [f"POOL::{_ARMO_FAC_POOL[fac]}"]
        if fac == "SuperMutant":
            return ["POOL::Gen_ARMO_Wasteland"]
        if fac == "Enclave":
            return ["POOL::Gen_ARMO_Tactical"]
        if arch == "Monolithic Outfit" and rec.get("stat", 0) <= 5 and not any(k in f'{blob} {plugin_name}'.lower() for k in ("armor", "tactical", "combat", "plate", "kevlar", "vest", "rig")):
            return ["POOL::Gen_ARMO_Civilian"]
        if rec.get("stat", 0) >= 25 or any(k in f'{blob} {plugin_name}'.lower() for k in ("tactical", "combat", "kevlar", "plate", "swat", "specops", "pmc", "marine", "riot")):
            return ["POOL::Gen_ARMO_Tactical"]
        return ["POOL::Gen_ARMO_Wasteland"]

    # NPC_ fallback with rank & sub-role routing
    is_boss = any(k in f'{blob} {plugin_name}'.lower() for k in ("boss", "commander", "veteran", "paladin", "overlord", "primus", "reaver", "courser"))
    if fac == "BoS":
        if any(k in f'{blob} {plugin_name}'.lower() for k in ("powerarmor", "power armor", "t60", "t-60", "paladin")): return ["Fallout4.esm|0x0020D3E1"]
        if "scribe" in blob: return ["Fallout4.esm|0x00076A04"]
        if any(k in f'{blob} {plugin_name}'.lower() for k in ("pilot", "lancer")): return ["Fallout4.esm|0x0012BC91"]
        return ["Fallout4.esm|0x00076A03"]
    if fac == "Raider":
        if "dog" in blob: return ["Fallout4.esm|0x001CF295"]
        return ["Fallout4.esm|0x0007CE08" if is_boss else "Fallout4.esm|0x00022E48"]
    if fac == "Gunner":
        if "assaultron" in blob: return ["Fallout4.esm|0x0022CDFA"]
        if "sentry" in blob: return ["Fallout4.esm|0x0022CDFC"]
        return ["Fallout4.esm|0x000FD3A9" if is_boss else "Fallout4.esm|0x000FD39A"]
    if fac == "Institute":
        if "courser" in blob: return ["Fallout4.esm|0x001628EF"]
        if any(k in f'{blob} {plugin_name}'.lower() for k in ("scientist", "doctor", "lab")): return ["Fallout4.esm|0x00167FB4"]
        return ["Fallout4.esm|0x001FDE6D" if is_boss else "Fallout4.esm|0x000E6B42"]
    if fac == "SuperMutant":
        if "behemoth" in blob: return ["Fallout4.esm|0x0012B97D"]
        if "hound" in blob: return ["Fallout4.esm|0x0011E4BF"]
        if any(k in f'{blob} {plugin_name}'.lower() for k in ("melee", "suicider", "brute")): return ["Fallout4.esm|0x000EDCDE"]
        return ["Fallout4.esm|0x001FDE6C" if is_boss else "Fallout4.esm|0x001478BC"]
    if fac == "Triggerman":
        return ["Fallout4.esm|0x00249694" if is_boss else "Fallout4.esm|0x00083AD5"]
    if fac == "Minutemen": return ["Fallout4.esm|0x001BF0C2"]
    if fac == "Railroad": return ["Fallout4.esm|0x0018330D"]
    if fac == "ChildrenOfAtom": return ["Fallout4.esm|0x0002FB87"]
    if "radscorpion" in f"{blob} {plugin_name}".lower(): return ["Fallout4.esm|0x00020B87"]
    if "glowing" in blob: return ["Fallout4.esm|0x000D39EE"]
    if any(k in f'{blob} {plugin_name}'.lower() for k in ("ghoul", "feral")): return ["Fallout4.esm|0x001FDE64" if is_boss else "Fallout4.esm|0x000758AE"]
    return ["Fallout4.esm|0x00022E48"]


def classify_record(rec: dict, is_quest_or_world: bool = False, plugin_name: str = "", mod_folder: str = "", item_parent_lls: dict = None, allow_sm_all_weapons: bool = False) -> tuple:
    """Return (checked, target_fids, tier_dict, reason) using the 4-stage Pool Matrix router."""
    if is_quest_or_world:
        return False, [], _TIERS["mid"], "Quest/World mod (manual)"
    if rec.get("is_unique"):
        return False, [], _TIERS["late"], "Unique / boss item"
    pools = route_record_to_pools(rec, plugin_name, mod_folder, item_parent_lls, allow_sm_all_weapons=allow_sm_all_weapons)
    if not pools:
        return False, [], _TIERS["mid"], "Excluded by rule"
    expanded = []
    for p in pools:
        expanded.append(p)
        for m in ADDON_MIRRORS.get(p, []):
            if m not in expanded:
                expanded.append(m)
    stat = rec.get("stat", 0)
    tier = _TIERS["late"] if stat >= 45 else (_TIERS["mid"] if stat >= 20 else _TIERS["early"])
    lbl = _FID_TO_LABEL.get(expanded[0], expanded[0])
    return True, expanded, tier, f"Pool -> {lbl}"





