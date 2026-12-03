"""Override Shield builder and faction/NPC overhaul detector."""

import os
import struct
from typing import List, Set, Tuple

try:
    from .robco_classifier import is_protected_overhaul
    from .robco_parser import iter_plugin_records, iter_subrecords, parse_plugin
    from .robco_utils import OUTPUT_MOD_NAME
except ImportError:
    from robco_classifier import is_protected_overhaul
    from robco_parser import iter_plugin_records, iter_subrecords, parse_plugin
    from robco_utils import OUTPUT_MOD_NAME


def collect_overhaul_lists(organizer, exclude_plugin: str = "") -> Tuple[List[Tuple[str, str]], List[Tuple[str, str]]]:
    """Return (extra_weap_lists, extra_armo_lists) from active protected overhaul plugins."""
    extra_weap: List[Tuple[str, str]] = []
    extra_armo: List[Tuple[str, str]] = []
    if not organizer:
        return extra_weap, extra_armo
    plist = organizer.pluginList()
    for fname in plist.pluginNames():
        if not bool(plist.state(fname) & 2):
            continue
        low = fname.lower()
        if low in {"fallout4.esm", "dlcrobot.esm", "dlcworkshop01.esm", "dlccoast.esm", "dlcworkshop02.esm", "dlcworkshop03.esm", "dlcnukaworld.esm"}:
            continue
        if exclude_plugin and low == exclude_plugin.lower():
            continue
        p_path = organizer.resolvePath(fname)
        if not p_path or not os.path.isfile(p_path):
            continue
        parsed = parse_plugin(p_path)
        if not is_protected_overhaul(fname, parsed):
            continue
        stem = os.path.splitext(fname)[0]
        for lv in parsed.get("root_lvli", []):
            lbl = f"[{stem}] {lv['edid'] or lv['form_id']}"
            fid = f"{fname}|{lv['form_id']}"
            if lv.get("category") == "WEAP":
                extra_weap.append((lbl, fid))
            elif lv.get("category") == "ARMO":
                extra_armo.append((lbl, fid))
    return extra_weap, extra_armo


def build_override_shield(organizer, shield_path: str, whitelist: Set[str]) -> Tuple[bool, int, List[str]]:
    """Build RobCo_OverrideShield.esp restoring vanilla Fallout4.esm LVLI/LVLN records overridden by non-whitelisted mods."""
    fo4_path = organizer.resolvePath("Fallout4.esm") if organizer else ""
    if not fo4_path or not os.path.isfile(fo4_path):
        return False, 0, []

    plist = organizer.pluginList()
    overridden_low_fids: Set[int] = set()
    sources: Set[str] = set()

    for fname in plist.pluginNames():
        if not bool(plist.state(fname) & 2):
            continue
        low = fname.lower()
        if low in {"fallout4.esm", "dlcrobot.esm", "dlcworkshop01.esm", "dlccoast.esm", "dlcworkshop02.esm", "dlcworkshop03.esm", "dlcnukaworld.esm", "robco_overrideshield.esp", "robco_autosublists.esp", "robco_attachmenttemplates.esp"}:
            continue
        if low in whitelist:
            continue
        p_path = organizer.resolvePath(fname)
        if not p_path or not os.path.isfile(p_path):
            continue
        parsed = parse_plugin(p_path)
        if is_protected_overhaul(fname, parsed):
            continue
        v_overs = parsed.get("vanilla_ll_overrides", [])
        if v_overs:
            sources.add(fname)
            for vf in v_overs:
                overridden_low_fids.add(int(vf.split("|", 1)[1], 16) & 0x00FFFFFF)

    if not overridden_low_fids:
        if os.path.isfile(shield_path):
            try:
                os.remove(shield_path)
            except Exception:
                pass
        return True, 0, []

    with open(fo4_path, "rb") as f:
        fo4_data = f.read()

    shield_recs: List[bytes] = []
    for tag, _, fid, body in iter_plugin_records(fo4_data):
        if tag in ("LVLI", "LVLN") and (fid & 0x00FFFFFF) in overridden_low_fids:
            rec_hdr = tag.encode("ascii") + struct.pack("<IIII", len(body), 0, fid & 0x00FFFFFF, 0) + b"\x00\x00\x00\x00"
            shield_recs.append(rec_hdr + body)

    os.makedirs(os.path.dirname(shield_path), exist_ok=True)
    hedr = b"HEDR" + struct.pack("<HfII", 12, 1.0, len(shield_recs), 0x00000800)
    cnam = b"CNAM" + struct.pack("<H", 26) + b"RobCo Leveled List Wizard\x00"
    mast = b"MAST" + struct.pack("<H", 13) + b"Fallout4.esm\x00" + b"DATA" + struct.pack("<HQ", 8, 0)
    t_body = hedr + cnam + mast
    tes4 = b"TES4" + struct.pack("<IIII", len(t_body), 0x00000200, 0, 0) + b"\x00\x00\x00\x00" + t_body

    with open(shield_path, "wb") as f:
        f.write(tes4 + b"".join(shield_recs))

    return True, len(shield_recs), sorted(sources)
