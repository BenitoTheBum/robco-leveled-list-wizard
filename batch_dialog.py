"""Batch preview dialog for the RobCo Leveled List Wizard."""

import csv
import os

import mobase

try:
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import (
        QAbstractItemView, QCheckBox, QDialog, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QListWidget, QMenu,
        QLineEdit, QMessageBox, QPushButton, QScrollArea, QSpinBox,
        QTabWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
    )
    _PYQT6 = True
except ImportError:
    from PyQt5.QtCore import Qt
    from PyQt5.QtWidgets import (
        QAbstractItemView, QCheckBox, QDialog, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QListWidget, QMenu,
        QLineEdit, QMessageBox, QPushButton, QScrollArea, QSpinBox,
        QTabWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
    )
    _PYQT6 = False


def _stretch_mode():
    try:
        return QHeaderView.ResizeMode.Stretch
    except AttributeError:
        return QHeaderView.Stretch


from .robco_utils import (
    QtChecked, QtUnchecked, QtUserRole,
    OUTPUT_MOD_NAME, IGNORE_FILE,
    exec_dialog as _exec_dialog, load_json_set, save_json_set,
    load_blacklist as _load_blacklist, save_blacklist as _save_blacklist, load_user_overrides,
)
from .robco_parser import find_already_patched_plugins, parse_plugin, extract_direct_ll_translations, extract_vmad_ll_injections
from .robco_data import POOL_DESCRIPTIONS
from .robco_engine import (
    ARMOR_LISTS, CREATURE_LISTS, WEAPON_LISTS,
    count_all_ll_entries, suggest_targets_heuristic, write_robco_ini,
)
from .robco_shield import is_protected_overhaul

_WEAP_FIDS = {fid for _, fid in WEAPON_LISTS}
_ARMO_FIDS = {fid for _, fid in ARMOR_LISTS}
_NPC_FIDS = {fid for _, fid in CREATURE_LISTS}
_FID_TO_LABEL = {fid: lbl for lbl, fid in WEAPON_LISTS + ARMOR_LISTS + CREATURE_LISTS}
_WEAP_POOLS = [(f"Pool -> {v.split(' -> ')[0]}", k) for k, v in POOL_DESCRIPTIONS.items() if "_ARMO_" not in k]
_ARMO_POOLS = [(f"Pool -> {v.split(' -> ')[0]}", k) for k, v in POOL_DESCRIPTIONS.items() if "_ARMO_" in k]


class QuickEditRowDialog(QDialog):
    def __init__(self, mod_name: str, fname: str, sug: dict, counts: dict,
                 extra_weap: list, extra_armo: list, label_map: dict,
                 parsed: dict = None, mods_dir: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Quick Edit — {mod_name} ({fname})")
        self.resize(1100, 650)
        self._cb_category, self._ov_checkboxes = {}, {}
        self._label_map, self._parsed = label_map, (parsed or {})

        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        layout.addWidget(tabs)
        selected = set(sug.get("targets", []))

        from .target_picker import VanillaTargetPicker
        self.v_picker = VanillaTargetPicker(self)
        self.v_picker.populate(selected, counts)
        tabs.addTab(self.v_picker, "1. Vanilla & Virtual Pool Target Lists")

        tab_ov = QWidget(); ov_lay = QVBoxLayout(tab_ov)
        self.ov_search = QLineEdit()
        self.ov_search.setPlaceholderText("Filter overhaul lists by plugin or EditorID...")
        self.ov_search.textChanged.connect(lambda t: [cb.setVisible(not t.strip() or t.strip().lower() in cb.text().lower()) for cb in self._ov_checkboxes.values()])
        ov_lay.addWidget(self.ov_search)

        ov_scroll = QScrollArea(); ov_scroll.setWidgetResizable(True)
        ov_cont = QWidget(); ov_cols = QHBoxLayout(ov_cont)
        if not extra_weap and not extra_armo:
            ov_cols.addWidget(QLabel("No active overhaul mods with custom weapon/armor leveled lists detected."))
        else:
            for cat_k, hdr_t, items_l in [("WEAP", "OVERHAUL WEAPON LISTS", extra_weap), ("ARMO", "OVERHAUL ARMOR LISTS", extra_armo)]:
                col_b = QVBoxLayout()
                lbl = QLabel(f"=== {hdr_t} ==="); lbl.setStyleSheet("color: #39ff14; font-weight: bold;")
                col_b.addWidget(lbl)
                for label, fid in items_l:
                    cnt = counts.get(fid.lower(), counts.get(fid, 0))
                    cb = QCheckBox(f"{label} [{cnt}/255]"); cb.setChecked(fid in selected)
                    self._cb_category[fid] = cat_k; self._ov_checkboxes[fid] = cb
                    col_b.addWidget(cb)
                col_b.addStretch(); ov_cols.addLayout(col_b)
        ov_scroll.setWidget(ov_cont); ov_lay.addWidget(ov_scroll)
        tabs.addTab(tab_ov, f"2. Overhaul Target Lists ({len(extra_weap) + len(extra_armo)})")

        tab_it = QWidget(); it_lay = QVBoxLayout(tab_it)
        self._item_table = QTableWidget(0, 2)
        self._item_table.setHorizontalHeaderLabels(["Record [Category] Name (FormID)", "Assigned Target Lists / Pools"])
        self._item_table.horizontalHeader().setSectionResizeMode(0, _stretch_mode())
        self._item_table.horizontalHeader().setSectionResizeMode(1, _stretch_mode())
        saved_ifacs = dict(sug.get("item_factions", {}))
        per_sug = dict(sug.get("per_item_targets", {}))
        self._item_targets = {}
        from .wizard_pages import ItemMultiTargetDialog
        cat_opts = {"WEAP": _WEAP_POOLS + WEAPON_LISTS + extra_weap, "ARMO": _ARMO_POOLS + ARMOR_LISTS + extra_armo, "NPC_": CREATURE_LISTS}
        all_recs = [(ck, rec) for ck, lk in (("WEAP", "weap_families"), ("ARMO", "armo_list"), ("NPC_", "npc_list")) for rec in ([x for x in self._parsed.get("root_lvli", []) if x.get("category") == ck] or self._parsed.get(lk, []))]
        for cat_k, rec in all_recs:
            r_idx = self._item_table.rowCount(); self._item_table.insertRow(r_idx)
            fid = rec.get("form_id", "")
            lbl_txt = f"[{cat_k}] {rec.get('name') or rec.get('edid') or fid} ({fid})"
            self._item_table.setItem(r_idx, 0, QTableWidgetItem(lbl_txt))
            raw_v = saved_ifacs.get(fid)
            self._item_targets[fid] = [x for x in raw_v if ("|" in str(x) or str(x).startswith("POOL::"))] if isinstance(raw_v, list) else list(per_sug.get(fid, []))
            cw = QWidget(); cl = QHBoxLayout(cw); cl.setContentsMargins(2, 1, 2, 1)
            lt = QLabel(); bt = QPushButton(); bt.setMaximumWidth(95)
            cl.addWidget(lt, 1); cl.addWidget(bt, 0); self._item_table.setCellWidget(r_idx, 1, cw)
            def _upd(f=fid, l_w=lt, b_w=bt):
                sel = self._item_targets.get(f, [])
                names = [str(self._label_map.get(x, x)) for x in sel]
                l_w.setText("Auto (Pool Matrix)" if not names else (names[0] if len(names) == 1 else f"[{len(names)} targets] " + ", ".join(names)))
                b_w.setText(f"Edit ({len(sel)})..." if sel else "Select...")
            _upd()
            def _pick(_=False, f=fid, t=lbl_txt, opts=cat_opts[cat_k], u=_upd):
                d = ItemMultiTargetDialog(t, opts, self._item_targets.get(f, []), counts, parent=self)
                if _exec_dialog(d): self._item_targets[f] = d.get_selected(); u()
            bt.clicked.connect(_pick)
        it_lay.addWidget(self._item_table)
        tabs.addTab(tab_it, f"3. Per-Item Target Lists ({len(all_recs)})")

        tier_grid = QGridLayout()
        self.spin_level = QSpinBox(); self.spin_level.setRange(1, 100); self.spin_level.setValue(int(sug.get("level", 1)))
        self.spin_chance = QSpinBox(); self.spin_chance.setRange(0, 99); self.spin_chance.setValue(int(sug.get("chance", 0)))
        self.spin_weight = QSpinBox(); self.spin_weight.setRange(1, 10); self.spin_weight.setValue(int(sug.get("weight", 1)))
        tier_grid.addWidget(QLabel("Min Level:"), 0, 0); tier_grid.addWidget(self.spin_level, 0, 1)
        tier_grid.addWidget(QLabel("ChanceNone:"), 0, 2); tier_grid.addWidget(self.spin_chance, 0, 3)
        tier_grid.addWidget(QLabel("Spawn Weight:"), 0, 4); tier_grid.addWidget(self.spin_weight, 0, 5)
        layout.addLayout(tier_grid)

        btns = QHBoxLayout()
        btn_ok = QPushButton("Apply to Row"); btn_cancel = QPushButton("Cancel")
        btn_ok.clicked.connect(self.accept); btn_cancel.clicked.connect(self.reject)
        btns.addStretch(); btns.addWidget(btn_ok); btns.addWidget(btn_cancel)
        layout.addLayout(btns)

    def get_updated_sug(self, old_sug: dict) -> dict:
        v_sel = self.v_picker.get_selected_by_category()
        new_targets, target_cats = [], {}
        for cat_k in ("WEAP", "ARMO", "NPC_"):
            for fid in v_sel.get(cat_k, []):
                new_targets.append(fid); target_cats[fid] = cat_k
        for fid, cb in self._ov_checkboxes.items():
            if cb.isChecked():
                new_targets.append(fid); target_cats[fid] = self._cb_category.get(fid, "WEAP")
        lvl = self.spin_level.value()
        updated = dict(old_sug)
        updated.update({
            "targets": new_targets, "target_cats": target_cats,
            "level": lvl, "chance": self.spin_chance.value(), "weight": self.spin_weight.value(),
            "tier": "early" if lvl < 15 else ("mid" if lvl < 30 else "late"),
            "item_factions": {f: list(v) for f, v in self._item_targets.items() if v},
            "per_item_targets": dict(self._item_targets),
        })
        return updated


class BatchPreviewDialog(QDialog):
    def __init__(self, organizer, parent=None, include_script_injected: bool = False):
        super().__init__(parent)
        self.organizer = organizer
        self._skipped_mods, self._counts, self._extra_weap, self._extra_armo = [], {}, [], []
        self._label_map = dict(_FID_TO_LABEL)
        self._label_map.update({k: f"Pool -> {v.split(' -> ')[0]}" for k, v in POOL_DESCRIPTIONS.items()})
        self.setWindowTitle("Auto-Batch Preview — Unpatched Active Mods (Double-click a row to edit)")
        self.resize(1220, 650)

        layout = QVBoxLayout(self)
        top_row = QHBoxLayout()
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Filter batch list by mod name, plugin, or target pool/faction...")
        self.search_box.textChanged.connect(self._filter_table)
        top_row.addWidget(self.search_box)

        self.chk_script_inj = QCheckBox("Include Script-Injected Mods")
        self.chk_script_inj.setChecked(bool(include_script_injected))
        self.chk_script_inj.toggled.connect(lambda _: (self.table.setRowCount(0), self._scan_mods(), self._filter_table(self.search_box.text())))
        top_row.addWidget(self.chk_script_inj)
        layout.addLayout(top_row)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Apply", "Mod Name", "Plugin", "Items to Inject", "Suggested Targets", "Tier / Weight"])
        self.table.setWordWrap(True)
        try:
            self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
            self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        except AttributeError:
            self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
            self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
            self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.cellDoubleClicked.connect(self._on_edit_row)
        self.table.customContextMenuRequested.connect(self._on_table_context_menu)
        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(1, _stretch_mode()); hdr.setSectionResizeMode(3, _stretch_mode()); hdr.setSectionResizeMode(4, _stretch_mode())
        layout.addWidget(self.table)

        btn_row = QHBoxLayout()
        btn_sel_menu = QPushButton("Selection & Blacklist")
        menu_sel = QMenu(btn_sel_menu)
        menu_sel.addAction("Check All", lambda: self._set_all_checks(True))
        menu_sel.addAction("Uncheck All", lambda: self._set_all_checks(False))
        menu_sel.addSeparator()
        menu_sel.addAction("Blacklist Selected Plugin(s)", lambda: self._blacklist_selected_rows(False))
        menu_sel.addAction("Ignore Entire Mod(s)", lambda: self._blacklist_selected_rows(True))
        btn_sel_menu.setMenu(menu_sel)

        btn_purge = QPushButton("Purge Wizard Output...")
        btn_edit_row = QPushButton("Edit Selected Row...")
        btn_apply = QPushButton("Generate Selected INIs")
        btn_cancel = QPushButton("Cancel")

        btn_purge.clicked.connect(self._purge_wizard_output)
        btn_edit_row.clicked.connect(lambda: self._on_edit_row(self.table.currentRow(), 0) if self.table.currentRow() >= 0 else None)
        btn_apply.clicked.connect(self._apply_batch)
        btn_cancel.clicked.connect(self.reject)

        btn_row.addWidget(btn_sel_menu); btn_row.addWidget(btn_purge); btn_row.addStretch()
        btn_row.addWidget(btn_edit_row); btn_row.addWidget(btn_apply); btn_row.addWidget(btn_cancel)
        layout.addLayout(btn_row)
        self._scan_mods()

    def _set_all_checks(self, checked: bool):
        for r in range(self.table.rowCount()):
            if not self.table.isRowHidden(r):
                cb = self._get_row_checkbox(r)
                if cb: cb.setChecked(checked)

    def _filter_table(self, text: str):
        q = text.strip().lower()
        for r in range(self.table.rowCount()):
            txt = " ".join((self.table.item(r, c).text() if self.table.item(r, c) else "") for c in (1, 2, 3, 4)).lower()
            self.table.setRowHidden(r, bool(q) and q not in txt)

    def _get_row_checkbox(self, row: int):
        w = self.table.cellWidget(row, 0)
        return w.findChild(QCheckBox) if w else None

    def _get_injectable_records(self, parsed: dict) -> dict:
        from .robco_classifier import group_armor_sets
        rw = [x for x in parsed.get("root_lvli", []) if x.get("category") == "WEAP" and not x.get("is_unique")]
        ra = [x for x in parsed.get("root_lvli", []) if x.get("category") == "ARMO" and not x.get("is_unique")]
        weap_sel = rw or [w for w in parsed.get("weap_families", []) if not w.get("is_unique")]
        armo_sel = ra or [a for a in group_armor_sets(parsed.get("armo_list", [])) if not a.get("is_unique") and not a.get("is_orphan_accessory")]
        npc_sel = [] if (weap_sel or armo_sel) else [n for n in parsed.get("npc_list", []) if not n.get("is_unique")]
        return {"WEAP": weap_sel, "ARMO": armo_sel, "NPC_": npc_sel}

    def _on_edit_row(self, row: int, _col: int):
        chk = self.table.item(row, 0)
        if not chk: return
        mod_name, fname, parsed, sug = chk.data(QtUserRole)
        dlg = QuickEditRowDialog(mod_name, fname, sug, self._counts, self._extra_weap, self._extra_armo, self._label_map, parsed=parsed, mods_dir=self.organizer.modsPath(), parent=self)
        if _exec_dialog(dlg):
            new_sug = dlg.get_updated_sug(sug)
            from .robco_utils import save_user_override
            save_user_override(self.organizer.modsPath(), fname, {"targets": new_sug.get("targets", []), "level": new_sug.get("level", 1), "chance": new_sug.get("chance", 0), "weight": new_sug.get("weight", 1), "item_factions": new_sug.get("item_factions", {})})
            chk.setData(QtUserRole, (mod_name, fname, parsed, new_sug))
            cb = self._get_row_checkbox(row)
            if cb: cb.setChecked(bool(new_sug["targets"]))
            self._refresh_row_display(row, new_sug)

    def _on_table_context_menu(self, pos):
        idx = self.table.indexAt(pos)
        if not idx.isValid(): return
        menu = QMenu(self)
        act_e = menu.addAction("Edit Selected Row...")
        act_b = menu.addAction("Blacklist Plugin(s)")
        act_i = menu.addAction("Ignore Entire Mod(s)")
        chosen = menu.exec(self.table.viewport().mapToGlobal(pos)) if hasattr(menu, "exec") else menu.exec_(self.table.viewport().mapToGlobal(pos))
        if chosen == act_e: self._on_edit_row(idx.row(), 0)
        elif chosen == act_b: self._blacklist_selected_rows(False)
        elif chosen == act_i: self._blacklist_selected_rows(True)

    def _blacklist_selected_rows(self, entire_mod: bool):
        rows = sorted({idx.row() for idx in self.table.selectedIndexes()}, reverse=True)
        bl_p, bl_m = _load_blacklist(); ign = load_json_set(IGNORE_FILE)
        for r in rows:
            chk = self.table.item(r, 0)
            if chk:
                m, f, _, _ = chk.data(QtUserRole)
                if entire_mod: ign.add(m)
                else: bl_p.add(f.lower())
            self.table.removeRow(r)
        if entire_mod: save_json_set(IGNORE_FILE, ign)
        else: _save_blacklist(bl_p, bl_m)

    def _purge_wizard_output(self):
        from .robco_utils import auto_activate_output
        out_root = os.path.join(self.organizer.modsPath(), OUTPUT_MOD_NAME)
        ini_dir = os.path.join(out_root, "F4SE", "Plugins", "RobCo_Patcher", "leveledList")
        if os.path.isdir(ini_dir):
            for fn in os.listdir(ini_dir):
                if fn.lower().endswith(("_robco_ll.ini", "_robco_omod.ini")) or fn.lower() == "robco_masterpools_ll.ini":
                    try: os.remove(os.path.join(ini_dir, fn))
                    except Exception: pass
        esl_p = os.path.join(out_root, "RobCo_AutoSubLists.esp")
        if os.path.isfile(esl_p):
            try: os.remove(esl_p)
            except Exception: pass
        from .robco_parser import _PARSE_CACHE, _SCANNED_AMMO_MASTERS; _PARSE_CACHE.clear(); _SCANNED_AMMO_MASTERS.clear(); auto_activate_output(self.organizer); self.table.setRowCount(0); self._scan_mods()

    def _refresh_row_display(self, row: int, sug: dict):
        chk = self.table.item(row, 0)
        if chk:
            _, _, parsed, _ = chk.data(QtUserRole)
            sels = self._get_injectable_records(parsed)
            flat = [r.get("name") or r.get("edid") or r.get("form_id", "?") for c in ("WEAP", "ARMO", "NPC_") for r in sels.get(c, [])]
            prev = ", ".join(flat[:4]) + (f" (+{len(flat) - 4} more)" if len(flat) > 4 else "")
            self.table.setItem(row, 3, QTableWidgetItem(f"[{len(flat)}] {prev}" if flat else "(None)"))
        tnames = [self._label_map.get(t, t) for t in sug.get("targets", [])]
        self.table.setItem(row, 4, QTableWidgetItem(", ".join(tnames) if tnames else "(None)"))
        self.table.setItem(row, 5, QTableWidgetItem(f"{sug.get('tier','early').title()} (Lvl {sug.get('level',1)}, {sug.get('weight',1)}x)"))

    def _scan_mods(self):
        from .robco_utils import WizardSplashDialog
        splash = WizardSplashDialog(self, title="Auto-Batch Scanner", message="Counting existing RobCo INI entries...")
        try:
            self._skipped_mods.clear(); self._extra_weap.clear(); self._extra_armo.clear()
            mods_dir = self.organizer.modsPath()
            user_ovs = load_user_overrides(mods_dir)
            active_mods = {m for m in self.organizer.modList().allModsByProfilePriority() if bool(self.organizer.modList().state(m) & mobase.ModState.ACTIVE)}
            patched = find_already_patched_plugins(mods_dir, active_mods=active_mods)
            ignored = load_json_set(IGNORE_FILE); bl_p, bl_m = _load_blacklist()
            self._counts = count_all_ll_entries(mods_dir)
            plist = self.organizer.pluginList()
            act_p = {pn.lower() for pn in plist.pluginNames() if bool(plist.state(pn) & 2)}

            all_mods = list(self.organizer.modList().allModsByProfilePriority())
            total = len(all_mods)
            for idx, mod_name in enumerate(all_mods, 1):
                if idx % 10 == 0 or idx == total:
                    splash.update(f"Scanning mod {idx}/{total}: {mod_name[:38]}", idx, total)
                if mod_name == OUTPUT_MOD_NAME or mod_name in ignored or mod_name.lower() in bl_m or mod_name.endswith("_separator") or mod_name not in active_mods:
                    continue
                mod_dir = os.path.join(mods_dir, mod_name)
                if not os.path.isdir(mod_dir): continue
                for fname in sorted(os.listdir(mod_dir)):
                    if not fname.lower().endswith((".esp", ".esl")) or fname.lower() in bl_p or fname.lower() not in act_p or fname.lower() in patched:
                        continue
                    res = self.organizer.resolvePath(fname)
                    parsed = parse_plugin(res if res and os.path.isfile(res) else os.path.join(mod_dir, fname))
                    if not parsed or is_protected_overhaul(fname, parsed): continue
                    if any(uk in fname.lower() for uk in ("follower", "companion", "perk", "vats", "workshop", "tweaks", "brahmin")): continue
                    if parsed.get("has_script_injector") and not self.chk_script_inj.isChecked(): continue
                    if parsed.get("new_wrld_count", 0) > 0 or parsed.get("new_cell_count", 0) > 60: continue
                    sels = self._get_injectable_records(parsed)
                    if not any(sels.values()): continue
                    sug_in = dict(parsed); sug_in["weap_families"] = sels["WEAP"]; sug_in["armo_list"] = sels["ARMO"]
                    sug = suggest_targets_heuristic(sug_in, self._counts, open_plugins=act_p)
                    if sug.get("per_item_targets"):
                        sug["item_factions"] = {k: list(v) for k, v in sug["per_item_targets"].items() if v}
                    saved_ov = user_ovs.get(fname.lower())
                    if isinstance(saved_ov, dict) and ("targets" in saved_ov or "item_factions" in saved_ov):
                        sug.update(saved_ov)
                    if not sug.get("targets"): continue
                    row = self.table.rowCount(); self.table.insertRow(row)
                    chk = QTableWidgetItem(); chk.setData(QtUserRole, (mod_name, fname, parsed, sug))
                    self.table.setItem(row, 0, chk)
                    cb_w = QWidget(); cb_l = QHBoxLayout(cb_w); cb_l.setContentsMargins(0, 0, 0, 0)
                    cb_l.setAlignment(Qt.AlignmentFlag.AlignCenter if hasattr(Qt, "AlignmentFlag") else Qt.AlignCenter)
                    cb = QCheckBox(); cb.setChecked(True); cb_l.addWidget(cb); self.table.setCellWidget(row, 0, cb_w)
                    self.table.setItem(row, 1, QTableWidgetItem(mod_name))
                    self.table.setItem(row, 2, QTableWidgetItem(fname))
                    self._refresh_row_display(row, sug)
        finally:
            splash.close()

    def _apply_batch(self):
        from .robco_utils import WHITELIST_FILE, WizardSplashDialog, auto_activate_output
        from .robco_shield import build_override_shield
        mods_dir = self.organizer.modsPath()
        ini_dir = os.path.join(mods_dir, OUTPUT_MOD_NAME, "F4SE", "Plugins", "RobCo_Patcher", "leveledList")
        checked_rows = [r for r in range(self.table.rowCount()) if (self._get_row_checkbox(r) and self._get_row_checkbox(r).isChecked())]
        total = len(checked_rows)
        splash = WizardSplashDialog(self, title="Auto-Batch Generator", message=f"Preparing to generate {total} RobCo Patcher INI(s)...")
        written = 0
        try:
            for idx, r in enumerate(checked_rows, 1):
                mod_name, fname, parsed, sug = self.table.item(r, 0).data(QtUserRole)
                splash.update(f"Writing INI {idx}/{total}: {fname[:40]}", idx, total)
                sels = self._get_injectable_records(parsed)
                targets = {"WEAP": [], "ARMO": [], "NPC_": []}
                for t in sug.get("targets", []):
                    if t in _WEAP_FIDS or (t.startswith("POOL::") and "_ARMO_" not in t): targets["WEAP"].append(t)
                    elif t in _ARMO_FIDS or (t.startswith("POOL::") and "_ARMO_" in t): targets["ARMO"].append(t)
                    else: targets["NPC_"].append(t)
                if write_robco_ini(ini_dir, fname, mod_name, sels, targets, [(int(sug.get("level", 1)), int(sug.get("chance", 0)), int(sug.get("weight", 1)))], item_factions=sug.get("per_item_targets") or sug.get("item_factions", {}), bundle_ammo=True):
                    written += 1
            splash.update("Building Override Shield & activating output mod...", total, total)
            build_override_shield(self.organizer, os.path.join(mods_dir, OUTPUT_MOD_NAME, "RobCo_OverrideShield.esp"), load_json_set(WHITELIST_FILE, lower=True))
            auto_activate_output(self.organizer)
        finally:
            splash.close()
        QMessageBox.information(self, "Batch Complete", f"Generated {written} RobCo Patcher INI file(s).")
        self.accept()




