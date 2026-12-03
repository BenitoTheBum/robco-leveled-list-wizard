"""Wizard UI pages for the RobCo Leveled List Wizard."""

import os

try:
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import (
        QWizard, QWizardPage, QDialog,
        QVBoxLayout, QHBoxLayout, QGridLayout,
        QLabel, QPushButton, QComboBox, QLineEdit,
        QTabWidget, QTreeWidget, QTreeWidgetItem, QHeaderView,
        QCheckBox, QSpinBox, QMessageBox, QFileDialog, QScrollArea, QWidget,
    )
    _PYQT6 = True
except ImportError:
    from PyQt5.QtCore import Qt
    from PyQt5.QtWidgets import (
        QWizard, QWizardPage, QDialog,
        QVBoxLayout, QHBoxLayout, QGridLayout,
        QLabel, QPushButton, QComboBox, QLineEdit,
        QTabWidget, QTreeWidget, QTreeWidgetItem, QHeaderView,
        QCheckBox, QSpinBox, QMessageBox, QFileDialog, QScrollArea, QWidget,
    )
    _PYQT6 = False

import mobase

from .robco_utils import (
    QtChecked, QtUnchecked, QtUserRole, MsgYes, MsgNo,
    OUTPUT_MOD_NAME, IGNORE_FILE, WHITELIST_FILE,
    exec_dialog as _exec_dialog, load_json_set, save_json_set,
)
from .robco_parser import parse_plugin, find_already_patched_plugins
from .robco_data import POOL_DESCRIPTIONS
from .robco_engine import (
    WEAPON_LISTS, ARMOR_LISTS, CREATURE_LISTS,
    _WEAPON_FIDS, _ARMOR_FIDS, _FID_TO_LABEL,
    count_all_ll_entries, suggest_targets_heuristic, write_robco_ini,
)

_WEAP_POOLS = [(f"Pool -> {v.split(' -> ')[0]}", k) for k, v in POOL_DESCRIPTIONS.items() if "_ARMO_" not in k]
_ARMO_POOLS = [(f"Pool -> {v.split(' -> ')[0]}", k) for k, v in POOL_DESCRIPTIONS.items() if "_ARMO_" in k]


def _set_modern_style(wizard):
    try:
        wizard.setWizardStyle(QWizard.WizardStyle.ModernStyle)
    except AttributeError:
        try:
            wizard.setWizardStyle(QWizard.ModernStyle)
        except AttributeError:
            pass


def _decode_biped_slots(mask: int) -> str:
    if not mask:
        return ""
    slot_names = []
    if mask & 0x00000008: slot_names.append("Body/Underarmor")
    if mask & 0x00000800: slot_names.append("Chest/Torso")
    if mask & 0x00001000: slot_names.append("Left Arm")
    if mask & 0x00002000: slot_names.append("Right Arm")
    if mask & 0x00004000: slot_names.append("Left Leg")
    if mask & 0x00008000: slot_names.append("Right Leg")
    if mask & 0x00000007: slot_names.append("Head")
    if mask & 0x001F0000: slot_names.append("Mask")
    if mask & 0x00200030: slot_names.append("Hands/Gloves")
    if mask & 0x07C00000: slot_names.append("Accessory/Pack")
    return ", ".join(slot_names)


def _describe_record(rec: dict) -> tuple:
    rtype = rec.get("type", "")
    fid = rec.get("form_id", "")
    edid = rec.get("edid", "")
    raw_name = rec.get("name", "") or edid or fid

    if rtype in ("LVLI", "LVLN"):
        title = f"[Author LVLI] {edid or fid}"
        children = rec.get("child_names", [])
        cnt = rec.get("entry_count", len(children))
        if children:
            preview = ", ".join(children[:3]) + (f" (+{len(children) - 3} more)" if len(children) > 3 else "")
            detail = f"{cnt} items: {preview}"
            tip = f"EditorID: {edid}\nFormID: {fid}\nContents ({cnt}):\n" + "\n".join(f"  - {c}" for c in children)
        else:
            detail, tip = f"{cnt} items", f"EditorID: {edid}\nFormID: {fid}"
        return title, detail, tip

    if rtype == "WEAP_FAMILY":
        title = f"{raw_name} ({fid})"
        cls = rec.get("weap_class", "").replace("_", " ").title() or "Weapon"
        uniq = "Unique/Boss" if rec.get("is_unique") else "Standard"
        detail = f"{cls} | {uniq}" + (f" | {edid}" if edid and edid.lower() != raw_name.lower() else "")
        tip = f"Weapon: {raw_name}\nEditorID: {edid}\nFormID: {fid}\nClass: {cls}\nPool: {uniq}"
        return title, detail, tip

    if rtype == "ARMO":
        slots_txt = _decode_biped_slots(rec.get("armo_slots", 0))
        arch = rec.get("armor_arch", "Armor")
        tag = slots_txt or arch
        title = f"[{tag}] {raw_name}"
        uniq = "Unique" if rec.get("is_unique") else "Standard"
        detail = f"{arch} ({uniq}) | {fid}" + (f" | {edid}" if (edid and edid.lower() != raw_name.lower()) else "")
        tip = f"Armor: {raw_name}\nBiped Slots: {tag}\nArchitecture: {arch}\nEditorID: {edid}\nFormID: {fid}"
        return title, detail, tip

    title = f"[NPC] {raw_name} ({fid})"
    detail = edid if (edid and edid.lower() != raw_name.lower()) else "Actor / Creature"
    tip = f"NPC/Creature: {raw_name}\nEditorID: {edid}\nFormID: {fid}"
    return title, detail, tip

class ItemMultiTargetDialog(QDialog):
    def __init__(self, item_title: str, options: list, selected_fids: list, counts: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Select Target Lists - {item_title}")
        self.resize(780, 560)
        self._cbs = {}

        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Check one or more Virtual Pools or target leveled lists for this item:"))

        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filter pools or target lists by faction, role, or EditorID...")
        self.search.textChanged.connect(self._filter)
        btn_clear = QPushButton("Clear All (Auto Split)")
        btn_clear.clicked.connect(self._clear)
        top.addWidget(self.search)
        top.addWidget(btn_clear)
        lay.addLayout(top)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        box = QWidget()
        box_lay = QVBoxLayout(box)

        sel_set = set(selected_fids or [])
        for lbl, fid in options:
            if fid.startswith("POOL::"):
                cb = QCheckBox(lbl)
                cb.setToolTip(POOL_DESCRIPTIONS.get(fid, lbl))
                cb.setStyleSheet("color: #00e5ff;")
            else:
                cnt = counts.get(fid.lower(), counts.get(fid, 0))
                cb = QCheckBox(f"{lbl}  [{cnt}/255]")
                if cnt >= 255:
                    cb.setStyleSheet("color: red; font-weight: bold;")
                elif cnt >= 200:
                    cb.setStyleSheet("color: orange;")
            cb.setChecked(fid in sel_set)
            self._cbs[fid] = cb
            box_lay.addWidget(cb)

        box_lay.addStretch()
        scroll.setWidget(box)
        lay.addWidget(scroll)

        btns = QHBoxLayout()
        btn_ok = QPushButton("Apply Lists")
        btn_cancel = QPushButton("Cancel")
        btn_ok.clicked.connect(self.accept)
        btn_cancel.clicked.connect(self.reject)
        btns.addStretch()
        btns.addWidget(btn_ok)
        btns.addWidget(btn_cancel)
        lay.addLayout(btns)

    def _filter(self, txt: str):
        q = txt.strip().lower()
        for fid, cb in self._cbs.items():
            cb.setVisible(not q or q in cb.text().lower() or q in fid.lower() or q in cb.toolTip().lower())

    def _clear(self):
        for cb in self._cbs.values():
            cb.setChecked(False)

    def get_selected(self) -> list:
        return [fid for fid, cb in self._cbs.items() if cb.isChecked()]


class SelectItemsPage(QWizardPage):
    def __init__(self, wizard, parent=None, preselect_mod=None, preselect_plugin=None):
        super().__init__(parent)
        self._wizard = wizard
        self._preselect_mod = preselect_mod
        self._preselect_plugin = preselect_plugin
        self._all_candidate_mods = []
        self._item_targets = {}
        self._row_widgets = {}
        self._counts = None
        self._overhaul_cache = None
        self._label_map = dict(_FID_TO_LABEL)
        self.setTitle("Select Mod, Items & Target Lists (Step 1 of 2)")
        self.setSubTitle("Check items to inject and assign 1 or more Virtual Pools or target leveled lists per row.")
        self._setup_ui()
        self.populate_mods()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        action_bar = QHBoxLayout()
        self.btn_next_mod = QPushButton("Next Unpatched Mod >>")
        self.btn_skip_mod = QPushButton("Skip / Ignore Mod")
        self.btn_batch = QPushButton("Auto-Batch All Unpatched...")
        action_bar.addWidget(self.btn_next_mod)
        action_bar.addWidget(self.btn_skip_mod)
        action_bar.addWidget(self.btn_batch)
        self.btn_export_active_csv = QPushButton("Export Active INIs to CSV...")
        self.btn_export_active_csv.clicked.connect(self._export_active_inis_csv)
        action_bar.addWidget(self.btn_export_active_csv)
        self.btn_export_manual_csv = QPushButton("Export Current Mod CSV...")
        self.btn_export_manual_csv.clicked.connect(self._export_current_mod_csv)
        action_bar.addWidget(self.btn_export_manual_csv)
        layout.addLayout(action_bar)

        shield_bar = QHBoxLayout()
        self.btn_shield = QPushButton("Build / Refresh Override Shield ESP")
        self.btn_whitelist = QPushButton("Whitelist Current Plugin (Allow Overrides)")
        self.chk_script_inj = QCheckBox("Include Script-Injected Mods (Injection Blocker)")
        self.chk_script_inj.setChecked(bool(self._wizard.settings.get("include_script_injected", False)))
        self.chk_script_inj.toggled.connect(self._on_toggle_script_inj)
        shield_bar.addWidget(self.btn_shield)
        shield_bar.addWidget(self.btn_whitelist)
        shield_bar.addWidget(self.chk_script_inj)
        self.btn_translate_ll = QPushButton("Translate Vanilla LL Overrides")
        self.btn_translate_ll.clicked.connect(self._on_translate_vanilla_ll)
        shield_bar.addWidget(self.btn_translate_ll)
        layout.addLayout(shield_bar)

        grid = QGridLayout()
        grid.addWidget(QLabel("Search:"), 0, 0)
        search_row = QHBoxLayout()
        self.search_mod = QLineEdit()
        self.search_mod.setPlaceholderText("Filter mods by name...")
        self.chk_unpatched_only = QCheckBox("Unpatched Only")
        self.chk_unpatched_only.toggled.connect(lambda _: self._filter_mods(self.search_mod.text()))
        search_row.addWidget(self.search_mod)
        search_row.addWidget(self.chk_unpatched_only)
        grid.addLayout(search_row, 0, 1)

        grid.addWidget(QLabel("Mod:"), 1, 0)
        self.combo_mod = QComboBox()
        grid.addWidget(self.combo_mod, 1, 1)

        grid.addWidget(QLabel("Plugin:"), 2, 0)
        self.combo_plugin = QComboBox()
        grid.addWidget(self.combo_plugin, 2, 1)
        layout.addLayout(grid)

        self.lbl_warning = QLabel()
        self.lbl_warning.setStyleSheet("color: orange; font-weight: bold;")
        layout.addWidget(self.lbl_warning)

        self.tabs = QTabWidget()
        self.list_weapons = self._make_item_tree()
        self.list_armors = self._make_item_tree()
        self.list_creatures = self._make_item_tree()
        self.tabs.addTab(self.list_weapons, "Weapons")
        self.tabs.addTab(self.list_armors, "Armors / Outfits")
        self.tabs.addTab(self.list_creatures, "Creatures / NPCs")
        layout.addWidget(self.tabs)

        btn_row = QHBoxLayout()
        self.btn_check_all = QPushButton("Check All in Tab")
        self.btn_uncheck_all = QPushButton("Uncheck All in Tab")
        self.btn_apply_all_tab = QPushButton("Copy Row 1 Targets to All Checked in Tab")
        btn_row.addWidget(self.btn_check_all)
        btn_row.addWidget(self.btn_uncheck_all)
        btn_row.addWidget(self.btn_apply_all_tab)
        layout.addLayout(btn_row)

        self.search_mod.textChanged.connect(self._filter_mods)
        self.combo_mod.currentIndexChanged.connect(self._on_mod_changed)
        self.combo_plugin.currentIndexChanged.connect(self._parse_current_plugin)
        self.btn_next_mod.clicked.connect(self._on_next_unpatched)
        self.btn_skip_mod.clicked.connect(self._on_skip_ignore)
        self.btn_batch.clicked.connect(self._on_batch_preview)
        self.btn_check_all.clicked.connect(self._check_all_in_tab)
        self.btn_uncheck_all.clicked.connect(self._uncheck_all_in_tab)
        self.btn_apply_all_tab.clicked.connect(self._apply_first_target_to_tab)
        self.btn_shield.clicked.connect(self._on_build_shield)
        self.btn_whitelist.clicked.connect(self._on_toggle_whitelist)

    def _make_item_tree(self) -> QTreeWidget:
        tree = QTreeWidget()
        tree.setHeaderLabels(["Record / Item", "Details / Contents", "Target Leveled Lists / Pools (Multi-Select)", "Set Role"])
        tree.setRootIsDecorated(False)
        hdr = tree.header()
        try:
            hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
            hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
            hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        except AttributeError:
            hdr.setSectionResizeMode(0, QHeaderView.Interactive)
            hdr.setSectionResizeMode(1, QHeaderView.Stretch)
            hdr.setSectionResizeMode(2, QHeaderView.Interactive)
            hdr.setSectionResizeMode(3, QHeaderView.Fixed)
        tree.setColumnWidth(0, 420)
        tree.setColumnWidth(2, 270)
        tree.setColumnWidth(3, 185)
        return tree

    def populate_mods(self):
        self._all_candidate_mods = []
        mods_dir = self._wizard.organizer.modsPath()
        for mod_name in self._wizard.organizer.modList().allModsByProfilePriority():
            if mod_name == OUTPUT_MOD_NAME or mod_name in self._wizard.ignored_mods or mod_name.endswith("_separator"):
                continue
            if not bool(self._wizard.organizer.modList().state(mod_name) & mobase.ModState.ACTIVE):
                continue
            mod_path = os.path.join(mods_dir, mod_name)
            if os.path.isdir(mod_path) and any(f.lower().endswith((".esp", ".esl", ".esm")) for f in os.listdir(mod_path)):
                self._all_candidate_mods.append(mod_name)
        self._filter_mods(self.search_mod.text(), initial_select=self._preselect_mod)

    def _filter_mods(self, text, initial_select=None):
        query = text.strip().lower() if isinstance(text, str) else ""
        target = initial_select or self.combo_mod.currentText()
        unpatched_only = getattr(self, "chk_unpatched_only", None) and self.chk_unpatched_only.isChecked()
        already_patched = find_already_patched_plugins(self._wizard.organizer.modsPath()) if unpatched_only else set()
        mods_dir = self._wizard.organizer.modsPath()
        self.combo_mod.blockSignals(True)
        self.combo_mod.clear()
        for mod in self._all_candidate_mods:
            if query and query not in mod.lower():
                continue
            if unpatched_only:
                mp = os.path.join(mods_dir, mod)
                if not os.path.isdir(mp) or not any(f.lower().endswith((".esp", ".esl", ".esm")) and f.lower() not in already_patched for f in os.listdir(mp)):
                    continue
            self.combo_mod.addItem(mod)
        if target and self.combo_mod.findText(target) >= 0:
            self.combo_mod.setCurrentText(target)
        elif self.combo_mod.count() > 0:
            self.combo_mod.setCurrentIndex(0)
        self.combo_mod.blockSignals(False)
        self._on_mod_changed()

    def _on_mod_changed(self):
        self.combo_plugin.blockSignals(True)
        self.combo_plugin.clear()
        mod_name = self.combo_mod.currentText()
        if mod_name:
            mod_path = os.path.join(self._wizard.organizer.modsPath(), mod_name)
            if os.path.isdir(mod_path):
                for entry in sorted(os.listdir(mod_path)):
                    if entry.lower().endswith((".esp", ".esl", ".esm")):
                        self.combo_plugin.addItem(entry)
        if self._preselect_plugin and self.combo_plugin.findText(self._preselect_plugin) >= 0:
            self.combo_plugin.setCurrentText(self._preselect_plugin)
            self._preselect_plugin = None
        elif self.combo_plugin.count() > 0:
            self.combo_plugin.setCurrentIndex(0)
        self.combo_plugin.blockSignals(False)
        self._parse_current_plugin()

    def _parse_current_plugin(self):
        mod_name, plugin_name = self.combo_mod.currentText(), self.combo_plugin.currentText()
        self._clear_lists()
        self.lbl_warning.clear()
        if not mod_name or not plugin_name:
            self._wizard.current_parsed = self._wizard.current_plugin = None
            return
        mods_dir = self._wizard.organizer.modsPath()
        resolved = self._wizard.organizer.resolvePath(plugin_name)
        target_path = resolved if resolved and os.path.isfile(resolved) else os.path.join(mods_dir, mod_name, plugin_name)
        parsed = parse_plugin(target_path)
        self._wizard.current_parsed, self._wizard.current_plugin = parsed, plugin_name
        if not parsed:
            self.lbl_warning.setText("Failed to parse plugin")
            return
        from .robco_shield import is_protected_overhaul
        if is_protected_overhaul(plugin_name, parsed):
            self.lbl_warning.setText("Warning: Faction/NPC Overhaul detected (Auto-protected from Override Shield)")
        elif parsed.get("placed_actor_count", 0) >= 5 and parsed.get("npc_list") and not (parsed.get("weap_families") or parsed.get("armo_list")):
            self.lbl_warning.setText(f"Notice: {parsed['placed_actor_count']} hand-placed world actors detected -> prefer 'Translate Vanilla LL Overrides'")
        elif parsed.get("has_script_injector"):
            self.lbl_warning.setText("Warning: Mod contains a script injector quest")
        elif plugin_name.lower() in find_already_patched_plugins(mods_dir):
            self.lbl_warning.setText("Notice: This plugin is already patched")
        self._populate_lists(parsed)

    def _clear_lists(self):
        self.list_weapons.clear(); self.list_armors.clear(); self.list_creatures.clear()
        self._item_targets = {}; self._row_widgets = {}; self._item_roles = {}; self._saved_roles = getattr(self, "_saved_roles", {})

    def _format_target_summary(self, fids: list) -> tuple:
        if not fids:
            return "Auto (Pool Matrix)", "Automatic 4-stage Pool Matrix routing"
        names = [str(self._label_map.get(f, f)) for f in fids]
        if len(names) == 1:
            return names[0], names[0]
        return f"[{len(names)} targets] " + ", ".join(names), "\n".join(f"- {n}" for n in names)

    def _update_row_target_ui(self, fid: str):
        info = self._row_widgets.get(fid)
        if info:
            lbl_w, btn_w = info
            sel = self._item_targets.get(fid, [])
            txt, tip = self._format_target_summary(sel)
            lbl_w.setText(txt); lbl_w.setToolTip(tip)
            btn_w.setText(f"Edit ({len(sel)})..." if sel else "Pick Lists...")

    def _populate_lists(self, parsed: dict):
        self._clear_lists()
        mods_dir = self._wizard.organizer.modsPath()
        from .robco_utils import load_user_overrides
        from .robco_shield import collect_overhaul_lists
        saved_ov = load_user_overrides(mods_dir).get((self._wizard.current_plugin or "").lower(), {})
        saved_facs = saved_ov.get("item_factions", {}) if isinstance(saved_ov, dict) else {}
        self._saved_roles = saved_ov.get("item_roles", {}) if isinstance(saved_ov, dict) else {}
        if self._counts is None:
            self._counts = count_all_ll_entries(mods_dir)
        if self._overhaul_cache is None:
            self._overhaul_cache = collect_overhaul_lists(self._wizard.organizer, "")
        ew, ea = self._overhaul_cache
        for lbl, fid in ew + ea:
            self._label_map[fid] = lbl
        _act_p = {p.lower() for p in self._wizard.organizer.pluginList().pluginNames() if bool(self._wizard.organizer.pluginList().state(p) & 2)}
        sug_res = suggest_targets_heuristic(parsed, self._counts, open_plugins=_act_p)
        sug_targets = sug_res.get("targets", [])
        self._per_item_sug = sug_res.get("per_item_targets", {})
        def_w = [t for t in sug_targets if t in _WEAPON_FIDS or (t.startswith("POOL::") and "_ARMO_" not in t)]
        def_a = [t for t in sug_targets if t in _ARMOR_FIDS or (t.startswith("POOL::") and "_ARMO_" in t)]
        def_n = [t for t in sug_targets if t not in def_w and t not in def_a]
        rw = [r for r in parsed.get("root_lvli", []) if r.get("category") == "WEAP"]
        ra = [r for r in parsed.get("root_lvli", []) if r.get("category") == "ARMO"]
        self._fill_list(self.list_weapons, rw, parsed.get("weap_families", []), _WEAP_POOLS + WEAPON_LISTS + ew, saved_facs, def_w)
        self._fill_list(self.list_armors, ra, parsed.get("armo_list", []), _ARMO_POOLS + ARMOR_LISTS + ea, saved_facs, def_a)
        rn = [r for r in parsed.get("root_lvli", []) if r.get("category") == "NPC_"]
        self._fill_list(self.list_creatures, rn, parsed.get("npc_list", []), CREATURE_LISTS, saved_facs, def_n)
        if rw or parsed.get("weap_families"): self.tabs.setCurrentIndex(0)
        elif ra or parsed.get("armo_list"): self.tabs.setCurrentIndex(1)
        elif rn or parsed.get("npc_list"): self.tabs.setCurrentIndex(2)

    def _fill_list(self, tree: QTreeWidget, root_items: list, family_items: list, options: list, saved_facs: dict, default_fids: list):
        tree.setUpdatesEnabled(False)
        def add_row(rec: dict, default_checked: bool):
            fid = rec.get("form_id", "")
            raw = saved_facs.get(fid)
            is_skip = (raw == "SKIP" or raw == ["SKIP"])
            init_fids = [x for x in raw if ("|" in str(x) or str(x).startswith("POOL::"))] if (isinstance(raw, list) and not is_skip) else ([raw] if (isinstance(raw, str) and ("|" in raw or raw.startswith("POOL::"))) else list(self._per_item_sug.get(fid, default_fids)))
            self._item_targets[fid] = init_fids
            title, detail, tip = _describe_record(rec)
            item = QTreeWidgetItem(tree)
            item.setText(0, title); item.setText(1, detail); item.setToolTip(0, tip); item.setToolTip(1, tip)
            item.setData(0, QtUserRole, rec)
            item.setCheckState(0, QtUnchecked if is_skip else (QtChecked if default_checked else QtUnchecked))
            cw = QWidget(); cl = QHBoxLayout(cw); cl.setContentsMargins(2, 1, 2, 1)
            lt = QLabel(); bt = QPushButton(); bt.setMaximumWidth(105)
            cl.addWidget(lt, 1); cl.addWidget(bt, 0)
            tree.setItemWidget(item, 2, cw)
            if rec.get("type") == "ARMO" or (rec.get("type") == "LVLI" and rec.get("category") == "ARMO"):
                role_cb = QComboBox()
                role_cb.setEditable(True)
                role_cb.addItems([
                    "Outfit Set 1 - Wear Together",
                    "Outfit Set 2 - Wear Together",
                    "Outfit Set 3 - Wear Together",
                    "Variant Pool A - Pick 1 Random",
                    "Variant Pool B - Pick 1 Random",
                ])
                low_r = f"{rec.get('name','')} {rec.get('edid','')}".lower()
                if any(k in low_r for k in ("helmet", "hood", "hat", "mask", "goggles", "visor", "beret", "cap", "backpack", "bag")):
                    def_r = "Variant Pool A - Pick 1 Random"
                elif "heavy" in low_r:
                    def_r = "Outfit Set 3 - Wear Together"
                elif any(k in low_r for k in ("sturdy", "medium")):
                    def_r = "Outfit Set 2 - Wear Together"
                else:
                    def_r = "Outfit Set 1 - Wear Together"
                def_r = getattr(self, "_saved_roles", {}).get(fid, def_r)
                role_cb.setCurrentText(def_r)
                self._item_roles[fid] = def_r
                role_cb.currentTextChanged.connect(lambda val, f=fid: self._item_roles.__setitem__(f, val))
                tree.setItemWidget(item, 3, role_cb)
            elif rec.get("type") in ("LVLI", "LVLN"):
                item.setText(3, "Author LVLI (As-Is)")
            self._row_widgets[fid] = (lt, bt)
            self._update_row_target_ui(fid)
            bt.clicked.connect(lambda _=False, f=fid, t=title, opts=options: self._open_row_picker(f, t, opts))

        has_primary_roots = any(not r.get("is_unique", False) for r in root_items)
        for rec in root_items:
            add_row(rec, not rec.get("is_unique", False))
        for rec in family_items:
            add_row(rec, not has_primary_roots and not rec.get("is_unique", False) and rec.get("armor_arch") not in ("Gloves/Hands", "Accessory"))
        tree.setUpdatesEnabled(True)

    def _open_row_picker(self, fid: str, title: str, options: list):
        dlg = ItemMultiTargetDialog(title, options, self._item_targets.get(fid, []), (self._counts or {}), parent=self)
        if _exec_dialog(dlg):
            self._item_targets[fid] = dlg.get_selected()
            self._update_row_target_ui(fid)

    def _apply_first_target_to_tab(self):
        tree = self.tabs.currentWidget()
        if isinstance(tree, QTreeWidget) and tree.topLevelItemCount() > 0:
            f0 = list(self._item_targets.get(tree.topLevelItem(0).data(0, QtUserRole).get("form_id", ""), []))
            for i in range(1, tree.topLevelItemCount()):
                if tree.topLevelItem(i).checkState(0) == QtChecked:
                    fid = tree.topLevelItem(i).data(0, QtUserRole).get("form_id", "")
                    self._item_targets[fid] = list(f0); self._update_row_target_ui(fid)

    def _check_all_in_tab(self):
        t = self.tabs.currentWidget()
        if isinstance(t, QTreeWidget):
            for i in range(t.topLevelItemCount()): t.topLevelItem(i).setCheckState(0, QtChecked)

    def _uncheck_all_in_tab(self):
        t = self.tabs.currentWidget()
        if isinstance(t, QTreeWidget):
            for i in range(t.topLevelItemCount()): t.topLevelItem(i).setCheckState(0, QtUnchecked)

    def get_selected_items(self) -> dict:
        c = lambda t: [t.topLevelItem(i).data(0, QtUserRole) for i in range(t.topLevelItemCount()) if t.topLevelItem(i).checkState(0) == QtChecked]
        return {"WEAP": c(self.list_weapons), "ARMO": c(self.list_armors), "NPC_": c(self.list_creatures)}

    def get_item_roles(self) -> dict:
        return dict(self._item_roles)

    def get_item_factions(self) -> dict:
        return {fid: list(fids) for fid, fids in self._item_targets.items() if fids}

    def get_selected_targets_from_rows(self) -> dict:
        sel = self.get_selected_items()
        res = {"WEAP": [], "ARMO": [], "NPC_": []}
        for k in ("WEAP", "ARMO", "NPC_"):
            for r in sel.get(k, []):
                for fv in self._item_targets.get(r.get("form_id", ""), []):
                    if fv and ("|" in fv or fv.startswith("POOL::")) and fv not in res[k]:
                        res[k].append(fv)
        return res

    def _export_current_mod_csv(self):
        mod_name, plugin_name = self.combo_mod.currentText(), self.combo_plugin.currentText()
        if not mod_name or not plugin_name:
            return
        import csv
        default_path = os.path.join(self._wizard.organizer.modsPath(), OUTPUT_MOD_NAME, f"{os.path.splitext(plugin_name)[0]}_Manual_Preview.csv")
        os.makedirs(os.path.dirname(default_path), exist_ok=True)
        path, _ = QFileDialog.getSaveFileName(self, "Export Current Mod Preview CSV", default_path, "CSV Files (*.csv)")
        if not path:
            return
        rows = []
        for cat_k, tree in (("WEAP", self.list_weapons), ("ARMO", self.list_armors), ("NPC_", self.list_creatures)):
            for i in range(tree.topLevelItemCount()):
                it = tree.topLevelItem(i)
                rec = it.data(0, QtUserRole) or {}
                fid = rec.get("form_id", "")
                t_fids = self._item_targets.get(fid, [])
                t_names = "; ".join(f"{self._label_map.get(f, f)} [{f}]" for f in t_fids) if t_fids else "Auto (Pool Matrix)"
                rows.append([mod_name, plugin_name, "YES" if it.checkState(0) == QtChecked else "NO", cat_k, rec.get("type", ""), fid, rec.get("edid", ""), rec.get("name", ""), t_names])
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["Mod Name", "Plugin", "Checked", "Category", "Record Type", "FormID", "EditorID", "Display Name", "Assigned Target Lists"])
            w.writerows(rows)
        QMessageBox.information(self, "Manual Preview Exported", f"Saved {len(rows)} rows to:\n{path}")

    def _on_next_unpatched(self):
        self.search_mod.clear()
        mods_dir = self._wizard.organizer.modsPath()
        already_patched = find_already_patched_plugins(mods_dir)
        inc_script = bool(self._wizard.settings.get("include_script_injected", False))
        current = self.combo_mod.currentText()
        mod_names = list(self._wizard.organizer.modList().allModsByProfilePriority())
        start = (mod_names.index(current) + 1) if current in mod_names else 0
        for name in mod_names[start:]:
            if name == OUTPUT_MOD_NAME or name in self._wizard.ignored_mods or name.endswith("_separator"):
                continue
            if not bool(self._wizard.organizer.modList().state(name) & mobase.ModState.ACTIVE):
                continue
            mod_path = os.path.join(mods_dir, name)
            if not os.path.isdir(mod_path):
                continue
            for f in os.listdir(mod_path):
                if not f.lower().endswith((".esp", ".esl", ".esm")) or f.lower() in already_patched:
                    continue
                if not inc_script:
                    res = self._wizard.organizer.resolvePath(f)
                    p_info = parse_plugin(res if res and os.path.isfile(res) else os.path.join(mod_path, f))
                    if p_info and p_info.get("has_script_injector"):
                        continue
                idx = self.combo_mod.findText(name)
                if idx >= 0:
                    self.combo_mod.setCurrentIndex(idx)
                    return
        QMessageBox.information(self, "No More Mods", "No more unpatched active mods found.")

    def _on_skip_ignore(self):
        mod_name = self.combo_mod.currentText()
        if mod_name:
            self._wizard.ignored_mods.add(mod_name)
            save_json_set(IGNORE_FILE, self._wizard.ignored_mods)
        self._on_next_unpatched()

    def _on_batch_preview(self):
        from .batch_dialog import BatchPreviewDialog
        dlg = BatchPreviewDialog(self._wizard.organizer, parent=self, include_script_injected=self.chk_script_inj.isChecked())
        if _exec_dialog(dlg):
            self.populate_mods()

    def _on_toggle_script_inj(self, checked: bool):
        self._wizard.settings["include_script_injected"] = bool(checked)
        from .robco_utils import load_wizard_prefs, save_wizard_prefs
        prefs = load_wizard_prefs()
        prefs["include_script_injected"] = bool(checked)
        save_wizard_prefs(prefs)

    def _on_toggle_whitelist(self):
        plugin = self.combo_plugin.currentText().strip()
        if not plugin:
            return
        wl = load_json_set(WHITELIST_FILE, lower=True)
        if plugin.lower() in wl:
            wl.remove(plugin.lower())
            msg = f"Removed {plugin} from Shield Whitelist."
        else:
            wl.add(plugin.lower())
            msg = f"Added {plugin} to Shield Whitelist."
        save_json_set(WHITELIST_FILE, wl)
        QMessageBox.information(self, "Shield Whitelist Updated", msg)

    def _on_build_shield(self):
        from .robco_shield import build_override_shield
        mods_dir = self._wizard.organizer.modsPath()
        shield_path = os.path.join(mods_dir, OUTPUT_MOD_NAME, "RobCo_OverrideShield.esp")
        ok, count, sources = build_override_shield(self._wizard.organizer, shield_path, load_json_set(WHITELIST_FILE, lower=True))
        try:
            self._wizard.organizer.refresh()
        except Exception:
            pass
        if ok and count > 0:
            QMessageBox.information(self, "Override Shield Built", f"Built RobCo_OverrideShield.esp blocking {count} override(s) from {len(sources)} plugin(s).")
        elif ok:
            QMessageBox.information(self, "Override Shield Clean", "No non-whitelisted vanilla LVLI/LVLN overrides found.")

    def _on_translate_vanilla_ll(self):
        mod_name, plugin_name = self.combo_mod.currentText(), self.combo_plugin.currentText()
        if not mod_name or not plugin_name:
            return
        mods_dir = self._wizard.organizer.modsPath()
        resolved = self._wizard.organizer.resolvePath(plugin_name)
        target_path = resolved if resolved and os.path.isfile(resolved) else os.path.join(mods_dir, mod_name, plugin_name)
        from .robco_parser import extract_direct_ll_translations, extract_vmad_ll_injections
        from .robco_shield import is_protected_overhaul
        direct = [] if is_protected_overhaul(plugin_name) else extract_direct_ll_translations(target_path)
        entries = direct + extract_vmad_ll_injections(target_path)
        if not entries:
            QMessageBox.information(self, "No LL Overrides", f"{plugin_name} has no vanilla LVLI/LVLN overrides or VMAD script injections.")
            return
        ini_dir = os.path.join(mods_dir, OUTPUT_MOD_NAME, "F4SE", "Plugins", "RobCo_Patcher", "leveledList")
        from .robco_engine import write_translated_ll_ini
        write_translated_ll_ini(ini_dir, plugin_name, mod_name, entries)
        from .robco_utils import auto_activate_output
        auto_activate_output(self._wizard.organizer)
        QMessageBox.information(self, "Direct Translation Saved", f"Translated {len(entries)} entries from {plugin_name}.")

    def validatePage(self) -> bool:
        sel_armo = [self.list_armors.topLevelItem(i).data(0, QtUserRole) for i in range(self.list_armors.topLevelItemCount()) if self.list_armors.topLevelItem(i).checkState(0) == QtChecked and (self.list_armors.topLevelItem(i).data(0, QtUserRole) or {}).get("type") == "ARMO"]
        if len(sel_armo) > 1:
            sets = {}
            for r in sel_armo:
                role = self._item_roles.get(r.get("form_id", ""), "Outfit Set 1 - Wear Together")
                if "random" not in role.lower():
                    sets.setdefault(role, []).append(r)
            for s_name, members in sets.items():
                archs = {m.get("armor_arch", "") for m in members}
                if "Monolithic Outfit" in archs and ("Underarmor" in archs or "Modular Armor" in archs):
                    QMessageBox.warning(self, "Incompatible Armor Bundle", f"In '{s_name}', Monolithic Outfit overlaps Underarmor/Modular Armor.")
                    return False
                used_mask = 0
                for m in members:
                    ms = m.get("armo_slots", 0)
                    if ms and (used_mask & ms):
                        QMessageBox.warning(self, "Overlapping Biped Slots", f"In '{s_name}', '{m.get('name')}' shares a biped slot with another piece.")
                        return False
                    used_mask |= ms
        return True

    def nextId(self):
        return 1

    def _export_active_inis_csv(self):
        from .robco_utils import export_active_robco_inis_csv
        export_active_robco_inis_csv(self)


class TierSettingsPage(QWizardPage):
    def __init__(self, wizard, parent=None):
        super().__init__(parent)
        self._wizard = wizard
        self.setTitle("Tier & Spawn Weight Settings (Step 2 of 2)")
        self.setSubTitle("Check one or more tiers and set spawn Weight (copies injected into the draw pool).")

        layout = QVBoxLayout(self)
        grid = QGridLayout()
        self.chk_early = QCheckBox("Early  (Min Level 1  | ChanceNone 0)")
        self.chk_mid = QCheckBox("Mid    (Min Level 15 | ChanceNone 25)")
        self.chk_late = QCheckBox("Late   (Min Level 30 | ChanceNone 50)")
        self.chk_custom = QCheckBox("Custom")

        self.w_early = QSpinBox(); self.w_early.setRange(1, 10); self.w_early.setValue(1); self.w_early.setPrefix("Weight: ")
        self.w_mid = QSpinBox(); self.w_mid.setRange(1, 10); self.w_mid.setValue(1); self.w_mid.setPrefix("Weight: ")
        self.w_late = QSpinBox(); self.w_late.setRange(1, 10); self.w_late.setValue(1); self.w_late.setPrefix("Weight: ")
        self.w_custom = QSpinBox(); self.w_custom.setRange(1, 10); self.w_custom.setValue(1); self.w_custom.setPrefix("Weight: ")

        for row, (cb, sp) in enumerate([(self.chk_early, self.w_early), (self.chk_mid, self.w_mid), (self.chk_late, self.w_late), (self.chk_custom, self.w_custom)]):
            grid.addWidget(cb, row, 0)
            grid.addWidget(sp, row, 1)
        layout.addLayout(grid)

        custom_row = QHBoxLayout()
        self.spin_level = QSpinBox(); self.spin_level.setRange(1, 100); self.spin_level.setValue(1)
        self.spin_chance = QSpinBox(); self.spin_chance.setRange(0, 99); self.spin_chance.setValue(0)
        custom_row.addWidget(QLabel("Custom Min Level:")); custom_row.addWidget(self.spin_level)
        custom_row.addWidget(QLabel("Custom ChanceNone:")); custom_row.addWidget(self.spin_chance)
        layout.addLayout(custom_row)

        self.checkbox_bundle = QCheckBox("Group checked items into a single sub-list (1-Mod-1-Vote)")
        self.checkbox_bundle.setChecked(True)
        layout.addWidget(self.checkbox_bundle)

        self.checkbox_use_all_set = QCheckBox("Equip checked armor pieces together as a complete matching outfit")
        self.checkbox_use_all_set.setChecked(False)
        layout.addWidget(self.checkbox_use_all_set)

        self.checkbox_split_factions = QCheckBox("Split multi-faction items by keyword when set to Auto Split")
        self.checkbox_split_factions.setChecked(True)
        layout.addWidget(self.checkbox_split_factions)
        layout.addStretch()

    def initializePage(self):
        parsed = self._wizard.current_parsed or {}
        mods_dir = self._wizard.organizer.modsPath()
        from .robco_utils import load_user_overrides
        saved_ov = load_user_overrides(mods_dir).get((self._wizard.current_plugin or "").lower())
        lvlo_levels = parsed.get("lvlo_levels", [])
        for cb in (self.chk_early, self.chk_mid, self.chk_late, self.chk_custom):
            cb.setChecked(False)
        for sp in (self.w_early, self.w_mid, self.w_late, self.w_custom):
            sp.setValue(1)

        if isinstance(saved_ov, dict) and "level" in saved_ov:
            s_lvl, s_chg = int(saved_ov.get("level", 1)), int(saved_ov.get("chance", 0))
            self.spin_level.setValue(max(1, min(100, s_lvl)))
            self.spin_chance.setValue(max(0, min(99, s_chg)))
            self.w_custom.setValue(max(1, min(10, int(saved_ov.get("weight", 1)))))
            self.chk_custom.setChecked(True)
            self.chk_custom.setText(f"Custom (Restored Saved Rule: Lvl {s_lvl}, Chance {s_chg})")
            self.checkbox_use_all_set.setChecked(bool(saved_ov.get("use_all_set", False)))
        elif lvlo_levels:
            detected_lvl = min(lvlo_levels)
            self.spin_level.setValue(max(1, min(100, detected_lvl)))
            self.chk_custom.setChecked(True)
            self.chk_custom.setText(f"Custom (Detected from mod LVLI: Level {detected_lvl})")
        else:
            self.chk_custom.setText("Custom")
            tier = suggest_targets_heuristic(parsed, {}).get("tier", "early")
            (self.chk_late if tier == "late" else (self.chk_mid if tier == "mid" else self.chk_early)).setChecked(True)

    def get_selected_tiers(self) -> list:
        tiers = []
        if self.chk_early.isChecked():  tiers.append((1, 0, self.w_early.value()))
        if self.chk_mid.isChecked():    tiers.append((15, 25, self.w_mid.value()))
        if self.chk_late.isChecked():   tiers.append((30, 50, self.w_late.value()))
        if self.chk_custom.isChecked(): tiers.append((self.spin_level.value(), self.spin_chance.value(), self.w_custom.value()))
        return tiers or [(1, 0, 1)]

    def is_bundle(self) -> bool:
        return self.checkbox_bundle.isChecked()

    def is_use_all_set(self) -> bool:
        return self.checkbox_use_all_set.isChecked()

    def is_split_factions(self) -> bool:
        return self.checkbox_split_factions.isChecked()

    def nextId(self):
        return -1


class RobCoFomodWizard(QWizard):
    def __init__(self, organizer, parent=None, settings=None, ignored_mods=None, preselect_mod=None, plugin_name=None):
        super().__init__(parent)
        self.organizer = organizer
        self.settings = settings or {}
        self.ignored_mods = ignored_mods if ignored_mods is not None else set()
        self.current_parsed = None
        self.current_plugin = None
        self.setWindowTitle("RobCo Leveled List Wizard")
        self.resize(1240, 680)
        _set_modern_style(self)
        self.page_items = SelectItemsPage(self, preselect_mod=preselect_mod, preselect_plugin=plugin_name)
        self.page_tier = TierSettingsPage(self)
        self.addPage(self.page_items)
        self.addPage(self.page_tier)

    def accept(self):
        items = self.page_items.get_selected_items()
        targets = self.page_items.get_selected_targets_from_rows()
        if any(items.get(c) and not targets.get(c) for c in ("WEAP", "ARMO", "NPC_")):
            sug = suggest_targets_heuristic(self.current_parsed or {}, {})
            for t in sug.get("targets", []):
                if (t in _WEAPON_FIDS or (t.startswith("POOL::") and "_ARMO_" not in t)) and items.get("WEAP") and not targets["WEAP"]:
                    targets["WEAP"].append(t)
                elif (t in _ARMOR_FIDS or (t.startswith("POOL::") and "_ARMO_" in t)) and items.get("ARMO") and not targets["ARMO"]:
                    targets["ARMO"].append(t)
                elif t not in _WEAPON_FIDS and t not in _ARMOR_FIDS and not t.startswith("POOL::") and items.get("NPC_") and not targets["NPC_"]:
                    targets["NPC_"].append(t)

        tiers = self.page_tier.get_selected_tiers()
        plugin_fname = self.current_plugin or "unknown.esp"
        mod_name_txt = self.page_items.combo_mod.currentText() or "Unknown Mod"
        mods_dir = self.organizer.modsPath()
        ini_dir = os.path.join(mods_dir, OUTPUT_MOD_NAME, "F4SE", "Plugins", "RobCo_Patcher", "leveledList")

        if write_robco_ini(ini_dir, plugin_fname, mod_name_txt, items, targets, tiers, 0, self.page_tier.is_bundle(), split_factions=self.page_tier.is_split_factions(), item_factions=self.page_items.get_item_factions(), use_all_set=self.page_tier.is_use_all_set(), item_roles=self.page_items.get_item_roles()):
            from .robco_utils import save_user_override, auto_activate_output
            from .robco_shield import build_override_shield
            flat_targets = targets.get("WEAP", []) + targets.get("ARMO", []) + targets.get("NPC_", [])
            t_cats = {f: c for c in ("WEAP", "ARMO", "NPC_") for f in targets.get(c, [])}
            t0 = tiers[0] if tiers else (1, 0, 1)
            save_user_override(mods_dir, plugin_fname, {"targets": flat_targets, "target_cats": t_cats, "level": t0[0], "chance": t0[1], "weight": t0[2] if len(t0) > 2 else 1, "item_factions": self.page_items.get_item_factions(), "item_roles": self.page_items.get_item_roles(), "use_all_set": self.page_tier.is_use_all_set()})
            shield_path = os.path.join(mods_dir, OUTPUT_MOD_NAME, "RobCo_OverrideShield.esp")
            sh_ok, sh_cnt, _ = build_override_shield(self.organizer, shield_path, load_json_set(WHITELIST_FILE, lower=True))
            auto_activate_output(self.organizer)
            sh_note = f"\nOverride Shield updated ({sh_cnt} vanilla list override(s) blocked)." if (sh_ok and sh_cnt > 0) else ""
            if QMessageBox.question(self, "Patch Saved", f"Patch saved!{sh_note}\n\nJump to the next unpatched mod?", MsgYes | MsgNo) == MsgYes:
                self.restart()
                self.page_items._on_next_unpatched()
                return
        else:
            QMessageBox.warning(self, "Error", "Failed to write INI file. Check the log for details.")
        super().accept()
