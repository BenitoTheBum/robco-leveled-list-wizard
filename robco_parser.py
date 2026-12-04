"""Binary Fallout 4 plugin parser with multi-master resolution, DAMA/AMMO, and LVLO parent graph."""

import os
import re
import struct
import zlib
from typing import Dict, Iterator, List, Tuple


def find_already_patched_plugins(mods_dir: str, active_mods: set = None) -> set:
    """Return lowercase plugin names already referenced in active RobCo leveledList INIs."""
    patched = set()
    if not os.path.isdir(mods_dir):
        return patched
    pattern = re.compile(r"addToLLs=([^|~:\r\n]+\.(?:esm|esp|esl))\|", re.IGNORECASE)
    folders = active_mods if active_mods is not None else os.listdir(mods_dir)
    for mod_folder in folders:
        ll_dir = os.path.join(mods_dir, mod_folder, "F4SE", "Plugins", "RobCo_Patcher", "leveledList")
        if not os.path.isdir(ll_dir):
            continue
        for fname in os.listdir(ll_dir):
            if not fname.lower().endswith(".ini"):
                continue
            try:
                with open(os.path.join(ll_dir, fname), "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        s = line.strip()
                        if not s or s.startswith(";"):
                            continue
                        for m in pattern.finditer(s):
                            patched.add(m.group(1).lower())
            except Exception:
                continue
    return patched


def iter_subrecords(body: bytes) -> Iterator[Tuple[bytes, bytes]]:
    """Yield (subrecord_type, payload) handling XXXX oversized subrecords."""
    pos, length = 0, len(body)
    big_len = None
    while pos + 6 <= length:
        stype = body[pos:pos + 4]
        slen = struct.unpack("<H", body[pos + 4:pos + 6])[0]
        pos += 6
        if stype == b"XXXX" and slen == 4 and pos + 4 <= length:
            big_len = struct.unpack("<I", body[pos:pos + 4])[0]
            pos += 4
            continue
        actual_len = big_len if big_len is not None else slen
        big_len = None
        if pos + actual_len > length:
            break
        yield stype, body[pos:pos + actual_len]
        pos += actual_len


def resolve_form_id(raw_fid: int, masters: List[str], plugin_name: str, is_esl: bool) -> str:
    """Resolve a 32-bit FormID into 'Master.esm|0x00123456' using local master table."""
    if not raw_fid:
        return ""
    m_idx = raw_fid >> 24
    mast_count = len(masters)
    owner = masters[m_idx] if m_idx < mast_count else plugin_name
    owner_is_esl = owner.lower().endswith(".esl") or (m_idx >= mast_count and is_esl)
    masked = (raw_fid & 0x00000FFF) if owner_is_esl else (raw_fid & 0x00FFFFFF)
    return f"{owner}|0x{masked:06X}"


def iter_plugin_records(data: bytes) -> Iterator[Tuple[str, int, int, bytes]]:
    """Walk all non-GRUP records in a TES4 plugin, decompressing zlib bodies on demand."""
    if len(data) < 24 or data[0:4] != b"TES4":
        return
    tes4_size = struct.unpack("<I", data[4:8])[0]

    def _walk(offset: int, end: int):
        while offset + 24 <= end:
            rtype = data[offset:offset + 4]
            rsize = struct.unpack("<I", data[offset + 4:offset + 8])[0]
            if rtype == b"GRUP":
                g_end = min(offset + rsize, end)
                yield from _walk(offset + 24, g_end)
                offset = g_end
                continue
            rflags, fid = struct.unpack("<II", data[offset + 8:offset + 16])
            b_start = offset + 24
            b_end = min(b_start + rsize, end)
            offset = b_end
            tag = rtype.decode("ascii", errors="ignore")
            body = data[b_start:b_end]
            if (rflags & 0x00040000) and len(body) >= 4 and tag in ("KYWD", "NPC_", "LVLI", "LVLN", "WEAP", "ARMO", "ARMA", "QUST", "OMOD"):
                try:
                    body = zlib.decompress(body[4:])
                except Exception:
                    body = b""
            yield tag, rflags, fid, body

    yield from _walk(24 + tes4_size, len(data))

_ENERGY_KYWD_LOW = {
    0x0004A0A8,  # WeaponTypeLaser
    0x0004A0A9,  # WeaponTypePlasma
    0x0004A0AA,  # WeaponTypeAlienBlaster
    0x0004A0AB,  # WeaponTypeGammaGun
    0x0004A0AC,  # WeaponTypeCryolator
}
_ENERGY_DAMA_LOW = {0x00060A81, 0x00060A82, 0x00060A85}  # dtEnergy, dtRadiationExposure, dtElectrical
_FIRE_DAMA_LOW = {0x00060A83}  # dtFire


_MASTER_AMMO_EDIDS: Dict[str, str] = {}
_SCANNED_AMMO_MASTERS: set = set()


def _index_master_ammos(filepath: str, masters: List[str]) -> None:
    base_dir = os.path.dirname(filepath)
    mods_root = os.path.dirname(base_dir)
    for m in masters:
        low = m.lower()
        if low in _SCANNED_AMMO_MASTERS:
            continue
        _SCANNED_AMMO_MASTERS.add(low)
        m_path = os.path.join(base_dir, m)
        if not os.path.isfile(m_path) and os.path.isdir(mods_root):
            for sub in os.listdir(mods_root):
                cand = os.path.join(mods_root, sub, m)
                if os.path.isfile(cand):
                    m_path = cand
                    break
        if not os.path.isfile(m_path):
            continue
        try:
            with open(m_path, "rb") as f:
                m_data = f.read()
            m_is_esl = low.endswith(".esl") or (len(m_data) >= 12 and bool(struct.unpack("<I", m_data[8:12])[0] & 0x00000200))
            for tag, _, fid, body in iter_plugin_records(m_data):
                if tag == "AMMO":
                    masked = (fid & 0x00000FFF) if m_is_esl else (fid & 0x00FFFFFF)
                    for st, ch in iter_subrecords(body):
                        if st == b"EDID":
                            _MASTER_AMMO_EDIDS[f"{low}|0x{masked:06x}"] = ch.rstrip(b"\x00").decode("utf-8", "ignore").lower()
                            break
        except Exception:
            pass

_PARSE_CACHE: Dict[Tuple[str, float, int], dict] = {}


def parse_plugin(filepath: str) -> dict:
    """Parse a Fallout 4 .esp/.esl/.esm file with full multi-master & damage-type awareness."""
    try:
        st = os.stat(filepath)
        cache_key = (filepath, st.st_mtime, st.st_size)
        if cache_key in _PARSE_CACHE:
            return _PARSE_CACHE[cache_key]
    except OSError:
        cache_key = None
    plugin_name = os.path.basename(filepath)
    empty = {
        "edits_vanilla_npcs": False, "plugin_name": plugin_name, "is_esl": False,
        "has_script_injector": False, "has_unpatched_records": False,
        "vanilla_ll_overrides": [], "lvlo_levels": [], "root_lvli": [],
        "masters": [], "weap_families": [], "armo_list": [], "npc_list": [],
        "omod_list": [], "lvli_list": [], "item_parent_lls": {},
        "is_attachment_addon": False, "new_wrld_count": 0, "new_cell_count": 0,
        "total_cell_edits": 0, "placed_actor_count": 0,
    }
    if not os.path.isfile(filepath):
        return empty

    with open(filepath, "rb") as f:
        data = f.read()
    if len(data) < 24 or data[0:4] != b"TES4":
        return empty

    tes4_size, tes4_flags = struct.unpack("<II", data[4:12])
    is_esl = bool(tes4_flags & 0x00000200) or filepath.lower().endswith(".esl")
    masters = [
        ch.rstrip(b"\x00").decode("utf-8", errors="ignore")
        for st, ch in iter_subrecords(data[24:24 + tes4_size]) if st == b"MAST"
    ]
    mast_count = len(masters)
    _index_master_ammos(filepath, masters)

    raw_weap, raw_arma, raw_armo, raw_npc, raw_lvli = {}, {}, {}, {}, {}
    kywd_map: Dict[str, str] = {}
    omod_recs, item_parent_lls = [], {}
    vanilla_ll_overrides, lvlo_levels = set(), set()
    has_script_injector = edits_vanilla_npcs = False
    new_wrld_count = new_cell_count = total_cell_edits = placed_actor_count = 0

    def mask_fid(fid: int) -> str:
        masked = (fid & 0x00000FFF) if is_esl else (fid & 0x00FFFFFF)
        return f"0x{masked:06X}"

    for tag, rflags, form_id, body in iter_plugin_records(data):
        if tag == "CELL":
            total_cell_edits += 1
        elif tag == "ACHR":
            placed_actor_count += 1
        if tag == "KYWD":
            full_k = resolve_form_id(form_id, masters, plugin_name, is_esl).lower()
            for st, ch in iter_subrecords(body):
                if st == b"EDID":
                    kywd_map[full_k] = ch.rstrip(b"\x00").decode("utf-8", "ignore").lower()
                    break
            continue

        is_override = (form_id >> 24) < mast_count
        if is_override:
            if tag == "NPC_" and (form_id >> 24) == 0:
                edits_vanilla_npcs = True
            if tag in ("LVLI", "LVLN"):
                parent_full = resolve_form_id(form_id, masters, plugin_name, is_esl)
                if (form_id >> 24) == 0:
                    vanilla_ll_overrides.add(f"Fallout4.esm|0x{form_id & 0x00FFFFFF:08X}")
                for st, ch in iter_subrecords(body):
                    if st == b"LVLO" and len(ch) >= 8:
                        lvl, ref_fid = struct.unpack("<HxxI", ch[0:8])
                        if (ref_fid >> 24) >= mast_count:
                            if lvl > 0:
                                lvlo_levels.add(lvl)
                            item_parent_lls.setdefault(mask_fid(ref_fid), []).append(parent_full)
            continue

        if tag == "WRLD":
            new_wrld_count += 1; continue
        if tag == "CELL":
            new_cell_count += 1; continue
        if tag not in ("WEAP", "ARMO", "ARMA", "NPC_", "LVLI", "LVLN", "QUST", "OMOD"):
            continue
        edid = full = mesh_path = ammo_fid = attach_pt = ""
        obte = stat_val = armo_slots = mag_cap = 0
        weap_weight = 0.0
        has_eitm = has_stock_slot = is_energy = is_fire = False
        kw_signals, kw_edids, appr_fids, mnam_fids, lvlo_refs, arma_refs = [], [], [], [], [], []
        armor_weight_tier = ""

        for stype, chunk in iter_subrecords(body):
            if stype == b"EDID":
                edid = chunk.rstrip(b"\x00").decode("utf-8", "ignore")
            elif stype == b"FULL" and len(chunk) > 1:
                full = chunk.rstrip(b"\x00").decode("utf-8", "ignore")
            elif stype in (b"MOD2", b"MOD3") and not mesh_path and len(chunk) > 1:
                mesh_path = chunk.rstrip(b"\x00").decode("utf-8", "ignore")
            elif stype == b"OBTE" and len(chunk) >= 4:
                obte = struct.unpack("<I", chunk[0:4])[0]
            elif stype == b"EITM":
                has_eitm = True
            elif stype == b"AMMO" and tag == "WEAP" and len(chunk) >= 4:
                af = struct.unpack("<I", chunk[0:4])[0]
                ammo_fid = resolve_form_id(af, masters, plugin_name, is_esl)
            elif stype == b"DATA" and tag == "WEAP" and len(chunk) >= 8:
                _, weap_weight = struct.unpack("<If", chunk[0:8])
                if len(chunk) >= 14:
                    stat_val = struct.unpack("<H", chunk[12:14])[0]
            elif stype == b"APPR" and tag in ("WEAP", "ARMO"):
                for off in range(0, len(chunk) - 3, 4):
                    af = struct.unpack("<I", chunk[off:off + 4])[0]
                    if af:
                        appr_fids.append(resolve_form_id(af, masters, plugin_name, is_esl))
                        if (af >> 24) == 0 and (af & 0x00FFFFFF) == 0x0005E5B5:
                            has_stock_slot = True
            elif stype == b"DAMA" and tag == "WEAP":
                for off in range(0, len(chunk) - 7, 8):
                    df = struct.unpack("<I", chunk[off:off + 4])[0]
                    if (df >> 24) == 0:
                        low_d = df & 0x00FFFFFF
                        if low_d in _ENERGY_DAMA_LOW:
                            is_energy = True
                        if low_d in _FIRE_DAMA_LOW:
                            is_fire = True
            elif stype == b"DNAM":
                if tag == "WEAP" and len(chunk) >= 72:
                    d_ammo = struct.unpack("<I", chunk[0:4])[0]
                    if d_ammo and not ammo_fid:
                        ammo_fid = resolve_form_id(d_ammo, masters, plugin_name, is_esl)
                    anim_type = chunk[64]
                    w_flags = struct.unpack("<I", chunk[68:72])[0]
                    mag_cap = struct.unpack("<H", chunk[60:62])[0]
                    if anim_type in (0, 1, 2): kw_signals.append(("melee", 2))
                    elif anim_type == 3: kw_signals.append(("pistol", 2))
                    elif anim_type == 5: kw_signals.append(("heavy", 2))
                    elif anim_type == 4:
                        kw_signals.append(("auto_rifle" if (w_flags & 0x00008000) else "rifle", 2))
                elif tag == "ARMO" and len(chunk) >= 4:
                    stat_val = struct.unpack("<I", chunk[0:4])[0]
            elif stype == b"BOD2" and tag in ("ARMO", "ARMA") and len(chunk) >= 4:
                armo_slots = struct.unpack("<I", chunk[0:4])[0]
            elif stype == b"MODL" and tag == "ARMO" and len(chunk) >= 4:
                arma_refs.append(mask_fid(struct.unpack("<I", chunk[0:4])[0]))
            elif stype == b"KWDA" and tag in ("WEAP", "ARMO"):
                for off in range(0, len(chunk) - 3, 4):
                    kf = struct.unpack("<I", chunk[off:off + 4])[0]
                    full_k = resolve_form_id(kf, masters, plugin_name, is_esl).lower()
                    low_k = kf & 0x00FFFFFF
                    if (kf >> 24) == 0:
                        if low_k in _ENERGY_KYWD_LOW: is_energy = True
                        elif low_k == 0x00022645: kw_signals.append(("shotgun", 6))
                        elif low_k == 0x0004A0A3: kw_signals.append(("heavy", 5))
                        elif low_k == 0x0004A0A5: kw_signals.append(("sniper", 5))
                        elif low_k == 0x0004A0A2: kw_signals.append(("auto_rifle", 4))
                        elif low_k in (0x0004A0A1, 0x0004A0A4): kw_signals.append(("rifle", 3))
                        elif low_k == 0x0004A0A0: kw_signals.append(("pistol", 4))
                        elif low_k in (0x0005240E, 0x0004A0A6, 0x0004A0A7): kw_signals.append(("melee", 6))
                        elif low_k == 0x0004D8A1: armor_weight_tier = "Power"
                        elif low_k == 0x000424EF: armor_weight_tier = "Light"
                        elif low_k == 0x000424F0: armor_weight_tier = "Medium"
                        elif low_k == 0x000424F1: armor_weight_tier = "Heavy"
                    ked = kywd_map.get(full_k, "")
                    if ked:
                        kw_edids.append(ked)
                        if any(x in ked for x in ("laser", "plasma", "energy", "gauss", "tesla", "alien", "gamma", "cryo")):
                            is_energy = True
                        if any(x in ked for x in ("fire", "flamer", "incinerator", "napalm")):
                            is_fire = True
                        if "shotgun" in ked: kw_signals.append(("shotgun", 5))
                        elif any(x in ked for x in ("submachine", "smg")): kw_signals.append(("smg", 5))
                        elif any(x in ked for x in ("heavy", "minigun", "gatling", "launcher")): kw_signals.append(("heavy", 4))
                        elif "sniper" in ked: kw_signals.append(("sniper", 4))
                        elif any(x in ked for x in ("rifle", "carbine", "auto")): kw_signals.append(("auto_rifle", 3))
                        elif any(x in ked for x in ("pistol", "revolver", "handgun")): kw_signals.append(("pistol", 4))
                        elif "melee" in ked: kw_signals.append(("melee", 4))
            elif stype == b"LVLO" and len(chunk) >= 8:
                lvl, ref_fid = struct.unpack("<HxxI", chunk[0:8])
                if lvl > 0: lvlo_levels.add(lvl)
                if (ref_fid >> 24) >= mast_count: lvlo_refs.append(mask_fid(ref_fid))
            elif tag == "OMOD" and stype == b"DATA" and len(chunk) >= 20:
                ap_raw = struct.unpack("<I", chunk[16:20])[0]
                if ap_raw: attach_pt = resolve_form_id(ap_raw, masters, plugin_name, is_esl)
            elif tag == "OMOD" and stype == b"MNAM":
                for off in range(0, len(chunk) - 3, 4):
                    kf = struct.unpack("<I", chunk[off:off + 4])[0]
                    if kf: mnam_fids.append(resolve_form_id(kf, masters, plugin_name, is_esl))
        if tag == "QUST":
            low = edid.lower()
            if "inject" in low or "leveledlist" in low or low.startswith("ll_"):
                has_script_injector = True
            continue

        is_non_playable = bool(rflags & 0x00000004)
        fid_hex = mask_fid(form_id)

        if tag == "WEAP" and not is_non_playable and not any(d in full.lower() for d in ("simple epic", "flamer epic", "간단 에픽")):
            raw_weap[fid_hex] = {
                "type": "WEAP", "category": "WEAP", "form_id": fid_hex, "edid": edid,
                "name": full or edid or fid_hex, "templates": obte,
                "is_unique": has_eitm or ("unique" in f"{edid} {full}".lower()),
                "stat": stat_val, "weight": weap_weight, "mag_cap": mag_cap,
                "has_stock_slot": has_stock_slot, "kw_signals": kw_signals,
                "kw_edids": kw_edids, "appr_fids": appr_fids, "ammo_fid": ammo_fid,
                "mesh_path": mesh_path, "is_energy": is_energy, "is_fire": is_fire,
                "weap_class": "",
            }
        elif tag == "ARMA":
            raw_arma[fid_hex] = {"slots": armo_slots, "mesh": mesh_path}
        elif tag == "ARMO" and not is_non_playable and (full or edid):
            disp_name = full if (full and full.strip().lower() not in {"default", "standard", "standard epic", "light epic", "medium epic", "heavy epic", "bos epic", "brotherhood", "???"}) else (edid or full)
            raw_armo[fid_hex] = {
                "type": "ARMO", "category": "ARMO", "form_id": fid_hex, "edid": edid,
                "name": disp_name, "armo_slots": armo_slots, "arma_refs": arma_refs,
                "mesh_path": mesh_path, "templates": obte, "appr_fids": appr_fids,
                "kw_edids": kw_edids, "weight_tier": armor_weight_tier,
                "is_unique": has_eitm or ("unique" in f"{edid} {full}".lower()),
                "stat": stat_val,
            }
        elif tag == "NPC_" and (full or edid) and not edid.lower().startswith(("mq", "dlc", "audiotemplate", "voice", "corpse", "dead", "dummy", "test")) and "%%error" not in f"{edid} {full}".lower():
            low_n = f"{edid} {full}".lower()
            is_helper = edid.lower().startswith("template") or any(k in low_n for k in ("maggot", "larva", "token", "hazard", "debug", "marker"))
            raw_npc[fid_hex] = {
                "type": "NPC_", "category": "NPC_", "form_id": fid_hex,
                "edid": edid, "name": full or edid, "is_unique": is_helper, "stat": 10,
            }
        elif tag in ("LVLI", "LVLN"):
            raw_lvli[fid_hex] = {"type": tag, "form_id": fid_hex, "edid": edid, "refs": lvlo_refs}
            for r in lvlo_refs:
                item_parent_lls.setdefault(r, []).append(f"{plugin_name}|{fid_hex}")
        elif tag == "OMOD":
            omod_recs.append({
                "type": "OMOD", "form_id": fid_hex, "edid": edid,
                "name": full or edid or fid_hex, "attach_point": attach_pt, "mnam": mnam_fids,
            })

    _PISTOL_AMMOS = {"Fallout4.esm|0x0001F276", "Fallout4.esm|0x0001F66A", "Fallout4.esm|0x0004CE87", "Fallout4.esm|0x0009221C"}
    _SHELL_AMMOS = {"Fallout4.esm|0x0001F673"}

    for w in raw_weap.values():
        sc = {"melee": 0, "pistol": 0, "smg": 0, "shotgun": 0, "rifle": 0, "auto_rifle": 0, "sniper": 0, "heavy": 0}
        for s, pts in w.get("kw_signals", []):
            sc[s] = sc.get(s, 0) + pts
        w_appr = set(w.get("appr_fids", []))
        scoped_omods = [o for o in omod_recs if not w_appr or not o.get("mnam") or (set(o["mnam"]) & w_appr)]
        om_txt = " ".join(f"{o.get('edid', '')} {o.get('name', '')}" for o in scoped_omods).lower()
        has_auto_om = any(k in om_txt for k in ("auto receiver", "automatic receiver", "receiver_auto", "auto_receiver", "fullauto", "full_auto", "full auto"))
        if w.get("has_stock_slot"): sc["rifle"] += 2
        if has_auto_om: sc["auto_rifle"] += 2
        if any(k in om_txt for k in ("sniper", "anti-materiel", "marksman barrel")): sc["sniper"] += 2
        if w.get("ammo_fid") in _SHELL_AMMOS: sc["shotgun"] += 6
        if (sc["auto_rifle"] > 0 or has_auto_om) and (w.get("ammo_fid") in _PISTOL_AMMOS or sc["pistol"] > 0):
            sc["smg"] += 5
        if w.get("mag_cap", 0) >= 50: sc["heavy"] += 2; sc["auto_rifle"] += 1
        wt = w.get("weight", 0.0)
        if wt >= 18.0: sc["heavy"] += 2
        elif wt >= 6.0: sc["rifle"] += 1
        elif 0.0 < wt < 4.5: sc["pistol"] += 1
        af_low = w.get('ammo_fid', '').lower()
        af_edid = _MASTER_AMMO_EDIDS.get(af_low, '')
        if any(k in af_edid for k in ('12g', '20g', '410', 'buckshot', 'slug', 'shell')): sc['shotgun'] += 7
        if any(k in af_edid for k in ('9mm', '22lr', '32acp', '357', '40sw', '45acp', '57x28', '762x25', 'makarov', 'parabellum', 'pistol', 'revolver')):
            sc['pistol'] += 4
            if sc['auto_rifle'] > 0 or has_auto_om: sc['smg'] += 5
        if any(k in af_edid for k in ('50bmg', '338', '408', 'winmag', 'anti', 'sniper')): sc['sniper'] += 5
        if any(k in af_edid for k in ('40mm', '25mm', '20mm', 'rocket', 'cannon', 'fuel', 'napalm', '5mm')): sc['heavy'] += 5
        if any(k in af_edid for k in ('fusion', 'plasma', '2mm', 'gamma', 'cryo', 'alien', 'ec_')): w['is_energy'] = True
        if any(k in af_edid for k in ('fuel', 'flamer', 'napalm')): w['is_fire'] = True
        blob_w = f"{w['edid']} {w['name']} {w['mesh_path']} {plugin_name}".lower()
        if any(k in blob_w for k in ("shotgun", "scattergun", "saiga", "aa12", "jackhammer", "streetsweeper", "sawedoff", "coachgun")): sc["shotgun"] += 6
        if any(k in blob_w for k in ("smg", "submachine", "grease", "mp40", "mp9", "ppsh", "ump", "tomacuzi", "kiparis", "suomi", "spitfire")): sc["smg"] += 6
        if any(k in blob_w for k in ("pistol", "revolver", "handgun", "1911", "luger", "sidearm", "mauser", "c96", "that gun", "dom pedro", "lolife")): sc["pistol"] += 5
        if any(k in blob_w for k in ("sniper", "anti-materiel", "antimateriel", "wa2000", "dks", "rangemaster", "amr")): sc["sniper"] += 5
        if any(k in blob_w for k in ("minigun", "gatling", "missile", "launcher", "autocannon", "machinegun", "m60", "mg3", "bren", "microgun", "bfg", "stinger", "20mm", "50cal", "50 cal")): sc["heavy"] += 5
        if any(k in blob_w for k in ("melee", "unarmed", "sword", "knife", "axe", "sledge", "fist", "gauntlet", "sabre", "drill", "blade")): sc["melee"] += 6
        if any(k in blob_w for k in ("gauss", "tesla", "pulse", "laser", "plasma", "alien", "gamma", "cryo")):
            w["is_energy"] = True
        if any(k in blob_w for k in ("flamer", "incinerator", "napalm", "pyro")):
            w["is_fire"] = True
        best, val = max(sc.items(), key=lambda kv: kv)
        w["weap_class"] = best if val > 0 else "rifle"
    referenced_lvlis = {r for lv in raw_lvli.values() for r in lv["refs"] if r in raw_lvli}
    omod_fids = {o["form_id"] for o in omod_recs}

    def classify_lvli(fid: str, seen=None):
        seen = seen or set()
        if fid in seen or fid not in raw_lvli: return None
        if raw_lvli[fid].get("type") == "LVLN": return "NPC_"
        seen.add(fid)
        votes = {"WEAP": 0, "ARMO": 0, "NPC_": 0, "OMOD_LIST": 0}
        for r in raw_lvli[fid]["refs"]:
            if r in raw_weap: votes["WEAP"] += 1
            elif r in raw_armo: votes["ARMO"] += 1
            elif r in raw_npc: votes["NPC_"] += 1
            elif r in omod_fids: votes["OMOD_LIST"] += 1
            else:
                sub = classify_lvli(r, set(seen))
                if sub in votes: votes[sub] += 1
        best_cat, best_cnt = max(votes.items(), key=lambda kv: kv[1])
        return best_cat if best_cnt > 0 else None

    root_lvli = []
    for fid, lv in raw_lvli.items():
        if fid in referenced_lvlis: continue
        cat = classify_lvli(fid)
        if cat in ("WEAP", "ARMO", "NPC_"):
            ed_low = (lv["edid"] or "").lower()
            is_sec = ed_low.startswith("template") or any(k in ed_low for k in ("maggot", "larva", "token", "hazard", "dummy", "test", "fx_", "unique", "_lld_"))
            children = [
                raw_weap[r]["name"] if r in raw_weap else (
                    raw_armo[r]["name"] if r in raw_armo else (raw_npc[r]["name"] if r in raw_npc else (raw_lvli[r]["edid"] or r if r in raw_lvli else r))
                ) for r in lv["refs"]
            ]
            def _leaf_w(lf, seen=None):
                seen = seen or set()
                if lf in seen or lf not in raw_lvli: return []
                seen.add(lf)
                out = []
                for ref in raw_lvli[lf]["refs"]:
                    if ref in raw_weap: out.append(raw_weap[ref])
                    elif ref in raw_lvli: out.extend(_leaf_w(ref, set(seen)))
                return out
            child_weaps = _leaf_w(fid)
            child_armos = [raw_armo[r] for r in lv["refs"] if r in raw_armo]
            w_cls = next((w["weap_class"] for w in child_weaps if w.get("weap_class")), "")
            is_en = any(w.get("is_energy") for w in child_weaps)
            is_fi = any(w.get("is_fire") for w in child_weaps)
            a_arch = next((a["armor_arch"] for a in child_armos if a.get("armor_arch")), "Modular Armor")
            am_fid = next((w["ammo_fid"] for w in child_weaps if w.get("ammo_fid")), "")
            root_lvli.append({
                "ammo_fid": am_fid if cat == "WEAP" else "", "weap_class": w_cls if cat == "WEAP" else "", "is_energy": is_en, "is_fire": is_fi,
                "armor_arch": a_arch if cat == "ARMO" else "", "type": lv.get("type", "LVLI"),
                "category": cat, "form_id": fid, "edid": lv["edid"],
                "name": f"{lv['edid'] or fid} [Root LVLI - {len(lv['refs'])} entries]",
                "entry_count": len(lv["refs"]), "child_names": children, "is_unique": is_sec, "stat": 20,
            })

    families = {}
    for w in raw_weap.values():
        families.setdefault(w["name"].strip().lower(), []).append(w)

    weap_families = []
    for members in families.values():
        members.sort(key=lambda x: (x["is_unique"], len(x["edid"])))
        rep = members[0]
        tmpl_note = f" [{rep['templates']} Templates]" if rep["templates"] > 1 else ""
        var_note = f" ({len(members)} variants)" if len(members) > 1 else ""
        weap_families.append({
            "type": "WEAP_FAMILY", "category": "WEAP", "form_id": rep["form_id"],
            "members": members, "edid": rep["edid"], "name": f"{rep['name']}{var_note}{tmpl_note}",
            "is_unique": all(m["is_unique"] for m in members), "stat": rep["stat"],
            "weap_class": rep.get("weap_class", ""), "is_energy": rep.get("is_energy", False),
            "is_fire": rep.get("is_fire", False), "ammo_fid": rep.get("ammo_fid", ""),
            "mesh_path": rep.get("mesh_path", ""),
        })

    for a in raw_armo.values():
        sl = a.get("armo_slots", 0)
        for ar in a.get("arma_refs", []):
            arma_info = raw_arma.get(ar, {})
            if sl == 0: sl |= arma_info.get("slots", 0)
            if not a.get("mesh_path") and arma_info.get("mesh"):
                a["mesh_path"] = arma_info["mesh"]
        a["armo_slots"] = sl
        has_body, has_over = bool(sl & 0x00000008), bool(sl & 0x0000F800)
        has_head, has_hand = bool(sl & 0x001F0007), bool(sl & 0x00200030)
        if a.get("weight_tier") == "Power": a["armor_arch"] = "Power Armor"
        elif has_body and has_over: a["armor_arch"] = "Monolithic Outfit"
        elif has_body: a["armor_arch"] = "Underarmor"
        elif has_over: a["armor_arch"] = "Modular Armor"
        elif has_head: a["armor_arch"] = "Headgear"
        elif has_hand: a["armor_arch"] = "Gloves/Hands"
        else: a["armor_arch"] = "Accessory"

    armo_list = [a for a in raw_armo.values() if a["name"].strip().lower() != "???"]
    npc_list = list(raw_npc.values())
    lvli_list = [{"form_id": fid, "edid": lv["edid"], "category": classify_lvli(fid)} for fid, lv in raw_lvli.items()]
    _fw = {"fallout4.esm", "dlcrobot.esm", "dlcworkshop01.esm", "dlccoast.esm", "dlcworkshop02.esm", "dlcworkshop03.esm", "dlcnukaworld.esm", "munitions - an ammo expansion.esl", "munitions additional ammo redux.esl", "tacticalreload.esm", "metroweaponframework.esl"}
    low_plug = plugin_name.lower()
    is_compat = any(k in low_plug for k in ("3dscopes", "sts", "see-through-scopes", "munitions", "tacticalreload", "patch")) or bool(re.search(r"(?:^|[._\-\s])tr(?:[._\-\s]|$)", low_plug))
    custom_masters = [m for m in masters if m.lower() not in _fw and not m.lower().startswith("cc")]
    is_attachment_addon = bool(custom_masters and not is_compat and len(omod_recs) >= 3 and len(weap_families) <= 4 and len(armo_list) <= 4 and not raw_npc)
    has_records = bool(root_lvli or weap_families or armo_list or npc_list or is_attachment_addon or vanilla_ll_overrides)

    res = {
        "plugin_name": plugin_name, "is_esl": is_esl, "masters": masters,
        "has_script_injector": has_script_injector, "edits_vanilla_npcs": edits_vanilla_npcs,
        "has_unpatched_records": has_records, "vanilla_ll_overrides": sorted(vanilla_ll_overrides),
        "lvlo_levels": sorted(lvlo_levels), "root_lvli": root_lvli, "weap_families": weap_families,
        "armo_list": armo_list, "npc_list": npc_list, "omod_list": omod_recs, "lvli_list": lvli_list,
        "item_parent_lls": item_parent_lls, "is_attachment_addon": is_attachment_addon,
        "new_wrld_count": new_wrld_count, "new_cell_count": new_cell_count,
        "total_cell_edits": total_cell_edits, "placed_actor_count": placed_actor_count,
    }
    if cache_key is not None:
        _PARSE_CACHE[cache_key] = res
    return res

def extract_direct_ll_translations(filepath: str) -> list:
    """Extract modded LVLO entries from master LVLI/LVLN overrides for 1:1 RobCo INI translation."""
    if not os.path.isfile(filepath):
        return []
    with open(filepath, "rb") as f:
        data = f.read()
    if len(data) < 24 or data[0:4] != b"TES4":
        return []

    tes4_size, tes4_flags = struct.unpack("<II", data[4:12])
    is_esl = bool(tes4_flags & 0x00000200) or filepath.lower().endswith(".esl")
    masters = [
        ch.rstrip(b"\x00").decode("utf-8", errors="ignore")
        for st, ch in iter_subrecords(data[24:24 + tes4_size]) if st == b"MAST"
    ]
    mast_count = len(masters)
    plugin_name = os.path.basename(filepath)
    results = []

    for tag, _, form_id, body in iter_plugin_records(data):
        if tag not in ("LVLI", "LVLN") or (form_id >> 24) >= mast_count:
            continue
        target_fid = resolve_form_id(form_id, masters, plugin_name, is_esl)
        chance_none = 0
        for stype, chunk in iter_subrecords(body):
            if stype == b"LVLD" and len(chunk) >= 1:
                chance_none = chunk[0]
            elif stype == b"LVLO" and len(chunk) >= 8:
                lvl, ref_fid = struct.unpack("<HxxI", chunk[0:8])
                cnt = struct.unpack("<H", chunk[8:10])[0] if len(chunk) >= 10 else 1
                src_fid = resolve_form_id(ref_fid, masters, plugin_name, is_esl)
                if src_fid:
                    results.append((target_fid, src_fid, max(1, lvl), max(1, cnt), chance_none))
    return results


def extract_vmad_ll_injections(plugin_path: str) -> list:
    """Extract (target_fid, item_fid, level, count, chance_none) from QUST VMAD script properties."""
    if not os.path.isfile(plugin_path):
        return []
    with open(plugin_path, "rb") as f:
        data = f.read()
    if len(data) < 24 or data[0:4] != b"TES4":
        return []

    tes4_size, tes4_flags = struct.unpack("<II", data[4:12])
    is_esl = bool(tes4_flags & 0x00000200) or plugin_path.lower().endswith(".esl")
    masters = [
        ch.rstrip(b"\x00").decode("utf-8", errors="ignore")
        for st, ch in iter_subrecords(data[24:24 + tes4_size]) if st == b"MAST"
    ]
    mast_count = len(masters)
    plugin_name = os.path.basename(plugin_path)

    mod_fids = set()
    vmad_blobs = []
    for tag, _, fid, body in iter_plugin_records(data):
        if (fid >> 24) >= mast_count and tag in ("LVLI", "LVLN", "WEAP", "ARMO", "NPC_", "ALCH", "MISC", "BOOK", "AMMO"):
            mod_fids.add(fid)
        if tag == "QUST":
            for stype, chunk in iter_subrecords(body):
                if stype == b"VMAD":
                    vmad_blobs.append(chunk)

    pairs, seen = [], set()
    for blob in vmad_blobs:
        found_fids = []
        pos = 0
        while pos + 6 <= len(blob):
            if blob[pos:pos + 2] == b"\xff\xff":
                cand = struct.unpack_from("<I", blob, pos + 2)[0]
                is_target_ll = ((cand >> 24) < mast_count and (cand & 0x00FFFFFF) >= 0x00000800)
                if is_target_ll or cand in mod_fids:
                    found_fids.append((cand, is_target_ll, cand in mod_fids))
                    pos += 6
                    continue
            pos += 1
        for k in range(len(found_fids) - 1):
            (f1, t1, _), (f2, _, m2) = found_fids[k], found_fids[k + 1]
            if t1 and m2 and f1 != f2:
                t_s = resolve_form_id(f1, masters, plugin_name, is_esl)
                i_s = resolve_form_id(f2, masters, plugin_name, is_esl)
                if t_s and i_s and (t_s, i_s) not in seen:
                    seen.add((t_s, i_s))
                    pairs.append((t_s, i_s, 1, 1, 0))
    return pairs






