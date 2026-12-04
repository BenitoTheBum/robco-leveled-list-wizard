"""Modernized single-window UI for RobCo Leveled List Wizard."""

import csv
import os
import mobase

try:
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QIcon
    from PyQt6.QtWidgets import (
        QCheckBox, QComboBox, QDialog, QFileDialog, QGridLayout, QHBoxLayout,
        QHeaderView, QLabel, QLineEdit, QMenu, QMessageBox, QPlainTextEdit,
        QGroupBox, QPushButton, QScrollArea, QSlider, QSpinBox, QTabWidget, QTableWidget, QTableWidgetItem, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
    )
except ImportError:
    from PyQt5.QtCore import Qt
    from PyQt5.QtGui import QIcon
    from PyQt5.QtWidgets import (
        QCheckBox, QComboBox, QDialog, QFileDialog, QGridLayout, QHBoxLayout,
        QHeaderView, QLabel, QLineEdit, QMenu, QMessageBox, QPlainTextEdit,
        QGroupBox, QPushButton, QScrollArea, QSlider, QSpinBox, QTabWidget, QTableWidget, QTableWidgetItem, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
    )

from .robco_utils import (
    QtChecked, QtUnchecked, QtUserRole, MsgYes, MsgNo,
    OUTPUT_MOD_NAME, IGNORE_FILE, WHITELIST_FILE,
    exec_dialog, load_json_set, save_json_set,
    load_wizard_prefs, save_wizard_prefs,
    load_user_overrides, save_user_override,
    auto_activate_output, export_active_robco_inis_csv,
)
from .robco_parser import parse_plugin, find_already_patched_plugins, extract_direct_ll_translations, extract_vmad_ll_injections
from .robco_data import (
    WEAPON_LISTS, ARMOR_LISTS, CREATURE_LISTS, POOL_DESCRIPTIONS,
    DEFAULT_FACTION_RATIOS, _WEAPON_FIDS, _ARMOR_FIDS, _FID_TO_LABEL,
    has_supermutant_animation_unlock, load_wizard_addons,
)
from .robco_engine import (
    count_all_ll_entries, suggest_targets_heuristic, write_robco_ini,
    write_translated_ll_ini, build_master_pool_ini, _ensure_master_pools_ini,
)
from .robco_shield import is_protected_overhaul, collect_overhaul_lists, build_override_shield
from .wizard_pages import ItemMultiTargetDialog, _describe_record



class WizardHelpDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("RobCo Leveled List Wizard - User Guide & FAQ")
        self.resize(780, 540)
        lay = QVBoxLayout(self)
        tabs = QTabWidget()
        sections = [
            ("1. Quick Start", """<h3>Single-Mod Workflow</h3>
<ul>
<li><b>Select a Mod:</b> Choose any unpatched mod from the left list (green = ready, gray = already patched or worldspace/utility mod).</li>
<li><b>Review Detected Items:</b> Check/uncheck individual weapons, armor sets, or NPCs in the center table.</li>
<li><b>Assign Targets:</b> Use the auto-suggested <i>Virtual Pools</i> (recommended) or pick specific vanilla/overhaul leveled lists.</li>
<li><b>Generate INI:</b> Click <b>Save Patch</b> - the wizard writes the INI, updates <code>RobCo_AutoSubLists.esp</code>, and activates the output mod automatically.</li>
</ul>
<h3>Auto-Batch All...</h3>
<p>Scans every active, unpatched weapon/armor/creature mod in your load order at once. Double-click any row to customize its target lists, level, or spawn weight before generating.</p>"""),
            ("2. Pool Matrix", """<h3>Why Virtual Pools (RobCo_AutoSubLists.esp)?</h3>
<p>Vanilla leveled lists cap at <b>255 entries</b>. Injecting 200+ weapon mods directly into vanilla lists causes silent overflow and unbalanced spawns.</p>
<ul>
<li><b>Archetype & Damage Separation:</b> Weapons are sorted by class (Pistol, SMG, Shotgun, Rifle, Sniper, Heavy, Melee) and damage type (Ballistic vs. Energy vs. Fire), so Raiders never spawn with high-tech plasma rifles unless tagged for Raiders.</li>
<li><b>Faction vs. General Ratios:</b> <code>RobCo_MasterPools_LL.ini</code> links faction lists (e.g., Gunners, BoS, Minutemen) to both their faction pool and neutral pools using weighted ratios you can tune anytime.</li>
</ul>"""),
            ("3. Munitions & Shield", """<h3>Munitions & Exotic Ammo Bundling</h3>
<p>When <b>Bundle Munitions/Exotic Ammo</b> is enabled, the wizard reads <code>DNAM</code> ammo references and resolves <code>AMMO</code> EditorIDs from active masters like <i>Munitions - An Ammo Expansion.esl</i>. Non-vanilla rounds are injected into vanilla <code>LVLI</code> ammo/loot/vendor lists (<code>LL_Ammo_Any</code>, <code>LL_Loot_Ammo_Small</code>, <code>LL_Vendor_Ammo_Any</code>) - never into weapon or actor lists.</p>
<h3>RobCo_OverrideShield.esp</h3>
<p>If an active plugin directly edits a vanilla leveled list, Fallout 4's engine can ignore RobCo Patcher's runtime edits on that list. <code>RobCo_OverrideShield.esp</code> forwards clean vanilla headers at the end of your load order so RobCo Patcher always wins.</p>"""),
            ("4. Addons & Overrides", """<h3>Custom JSON Rules (addons/)</h3>
<p>Drop any <code>.json</code> file into <code>plugins/Robco Wizard Testing Branch/addons/</code> to define custom <code>virtual_pools</code>, <code>keyword_rules</code>, <code>exclude_rules</code>, or <code>faction_ratios</code> without editing Python code.</p>
<h3>Per-Mod Overrides & Blacklists</h3>
<ul>
<li>Edits made in <b>Quick Edit</b> or the main tabs are saved to <code>user_overrides.json</code> and remembered across batch runs.</li>
<li>Right-click any row in <b>Auto-Batch Preview</b> to blacklist a plugin or ignore an entire mod folder.</li>
</ul>"""),
            ("5. Troubleshooting", """<h3>Common Questions</h3>
<ul>
<li><b>Why is a mod missing from Auto-Batch?</b> Mods already referenced in any active <code>*_RobCo_LL.ini</code>, protected overhauls (like <i>Mutant Menagerie</i>), quest-script injectors (unless toggled on), and follower/perk/UI utilities are skipped automatically.</li>
<li><b>How do I rebuild everything cleanly?</b> Click <b>Tools -> Purge Wizard Output...</b> (or use <b>Reset Ignored Mods List...</b> to restore skipped mods) to clear generated INIs, parser caches, and <code>RobCo_AutoSubLists.esp</code> before regenerating.</li>
<li><b>Where should RobCo_OverrideShield.esp load?</b> Keep it near the bottom of your plugin load order (above bashed/smashed patches if you use them, or at the very bottom).</li>
</ul>"""),
        ]
        for title, html in sections:
            w = QWidget(); wl = QVBoxLayout(w)
            lbl = QLabel(html); lbl.setWordWrap(True)
            try:
                lbl.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
            except AttributeError:
                lbl.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            sc = QScrollArea(); sc.setWidgetResizable(True); sc.setWidget(lbl)
            wl.addWidget(sc); tabs.addTab(w, title)
        lay.addWidget(tabs)
        btn_close = QPushButton("Close"); btn_close.clicked.connect(self.accept)
        row = QHBoxLayout(); row.addStretch(); row.addWidget(btn_close); lay.addLayout(row)


class RobCoWizardDialog(QDialog):
    def __init__(self, organizer, parent=None, settings=None, ignored_mods=None, preselect_mod=None, plugin_name=None, splash=None):
        super().__init__(parent)
        self.organizer = organizer
        self.settings = settings or load_wizard_prefs()
        self.ignored_mods = ignored_mods if ignored_mods is not None else load_json_set(IGNORE_FILE)
        self._preselect_mod = preselect_mod
        self._preselect_plugin = plugin_name
        self.current_parsed = None
        self.current_plugin = None
        self._all_candidate_mods = []
        self._item_targets = {}
        self._item_roles = {}
        self._saved_roles = {}
        self._row_widgets = {}
        self._per_item_sug = {}
        self._counts = None
        self._overhaul_cache = None
        self._label_map = dict(_FID_TO_LABEL)

        self.setWindowTitle("RobCo Leveled List Wizard v0.2.0")
        self.resize(1280, 660)
        if splash: splash.update("Building interface...")
        self._build_ui()
        if splash: splash.update("Indexing active mods & plugins...")
        self._populate_mods()

    def _build_ui(self):
        root = QVBoxLayout(self)

        # Top Decluttered Selector & Action Bar
        top = QHBoxLayout()
        self.search_mod = QLineEdit()
        self.search_mod.setPlaceholderText("Search mods...")
        self.search_mod.setMaximumWidth(135)
        self.chk_unpatched_only = QCheckBox("Unpatched Only")
        self.combo_mod = QComboBox(); self.combo_mod.setMinimumWidth(160)
        self.combo_plugin = QComboBox()
        self.combo_plugin.setMaximumWidth(165)

        self.btn_next_mod = QPushButton("Next Unpatched >>"); self.btn_next_mod.setMinimumWidth(135)
        self.btn_help = QPushButton("Help / Guide"); self.btn_help.setMinimumWidth(95)
        self.btn_help.clicked.connect(lambda: exec_dialog(WizardHelpDialog(self)))
        self.btn_batch = QPushButton("Auto-Batch All..."); self.btn_batch.setMinimumWidth(125)
        self.btn_tools = QPushButton("Tools")
        tools_menu = QMenu(self.btn_tools)
        tools_menu.addAction("Skip / Ignore Current Mod", self._on_skip_ignore)
        tools_menu.addAction("Reset Ignored Mods List...", self._on_reset_ignored)
        tools_menu.addAction("Whitelist / Unwhitelist Plugin (Override Shield)", self._on_toggle_whitelist)
        tools_menu.addAction("Purge Wizard Output...", self._on_purge_output)
        tools_menu.addAction("Build / Refresh Override Shield ESP", self._on_build_shield)
        tools_menu.addAction("Translate Vanilla LL Overrides (1:1)", self._on_translate_vanilla_ll)
        tools_menu.addSeparator()
        tools_menu.addAction("Reload Modular Addons (addons/*.json)", self._on_reload_addons)
        tools_menu.addAction("Export Active RobCo INIs to CSV...", lambda: export_active_robco_inis_csv(self))
        tools_menu.addAction("Export Current Mod Preview CSV...", self._export_current_mod_csv)
        self.btn_tools.setMenu(tools_menu)

        top.addWidget(self.search_mod)
        top.addWidget(self.chk_unpatched_only)
        top.addWidget(QLabel("Mod:")); top.addWidget(self.combo_mod, 1)
        top.addWidget(QLabel("Plugin:")); top.addWidget(self.combo_plugin, 1)
        top.addWidget(self.btn_next_mod)
        top.addWidget(self.btn_help)
        top.addWidget(self.btn_batch)
        top.addWidget(self.btn_tools)
        root.addLayout(top)

        self.lbl_warning = QLabel()
        self.lbl_warning.setStyleSheet("color: orange; font-weight: bold;")
        root.addWidget(self.lbl_warning)

        self.main_tabs = QTabWidget()
        root.addWidget(self.main_tabs, 1)

        # --- TAB 1: Items & Target Routing ---
        tab1 = QWidget(); t1_lay = QVBoxLayout(tab1)
        self.item_tabs = QTabWidget()
        self.list_weapons = self._make_item_tree()
        self.list_armors = self._make_item_tree()
        self.list_creatures = self._make_item_tree()
        self.item_tabs.addTab(self.list_weapons, "Weapons")
        self.item_tabs.addTab(self.list_armors, "Armors / Outfits")
        self.item_tabs.addTab(self.list_creatures, "Creatures / NPCs")
        t1_lay.addWidget(self.item_tabs, 1)

        row_tools = QHBoxLayout()
        btn_chk_all = QPushButton("Check All in Tab"); btn_unchk_all = QPushButton("Uncheck All in Tab")
        btn_copy_t = QPushButton("Copy Row 1 Targets to Checked")
        self.chk_script_inj = QCheckBox("Include Script-Injected Mods")
        self.chk_script_inj.setChecked(bool(self.settings.get("include_script_injected", False)))
        row_tools.addWidget(btn_chk_all); row_tools.addWidget(btn_unchk_all); row_tools.addWidget(btn_copy_t)
        row_tools.addStretch(); row_tools.addWidget(self.chk_script_inj)
        t1_lay.addLayout(row_tools)

        # Compact 2-Row Tier, Weight & Bundling Bar
        tier_row1 = QHBoxLayout()
        self.chk_early = QCheckBox("Early (Lvl 1)"); self.chk_mid = QCheckBox("Mid (Lvl 15)"); self.chk_late = QCheckBox("Late (Lvl 30)")
        self.chk_custom = QCheckBox("Custom:")
        self.spin_level = QSpinBox(); self.spin_level.setRange(1, 100); self.spin_level.setValue(1); self.spin_level.setPrefix("Lvl ")
        self.spin_chance = QSpinBox(); self.spin_chance.setRange(0, 99); self.spin_chance.setValue(0); self.spin_chance.setPrefix("Chance ")
        self.spin_weight = QSpinBox(); self.spin_weight.setRange(1, 10); self.spin_weight.setValue(1); self.spin_weight.setPrefix("Wt ")
        for w in (self.chk_early, self.chk_mid, self.chk_late, self.chk_custom, self.spin_level, self.spin_chance, self.spin_weight):
            tier_row1.addWidget(w)
        tier_row1.addStretch()
        t1_lay.addLayout(tier_row1)

        tier_row2 = QHBoxLayout()
        self.chk_bundle = QCheckBox("1-Mod-1-Vote"); self.chk_bundle.setChecked(True)
        self.chk_outfit_set = QCheckBox("Wear Checked Armors as Set")
        self.chk_bundle_ammo = QCheckBox("Bundle Munitions/Exotic Ammo")
        self.chk_bundle_ammo.setChecked(bool(self.settings.get("bundle_ammo", True)))
        self.chk_bundle_ammo.toggled.connect(lambda c: save_wizard_prefs({"bundle_ammo": bool(c)}))
        for w in (self.chk_bundle, self.chk_outfit_set, self.chk_bundle_ammo):
            tier_row2.addWidget(w)
        tier_row2.addStretch()
        t1_lay.addLayout(tier_row2)
        self.main_tabs.addTab(tab1, "1. Items & Target Routing")

        # --- TAB 2: Faction Weight Splits & Pool Matrix ---
        tab2 = QWidget(); t2_lay = QVBoxLayout(tab2)
        t2_lay.setSpacing(8)
        hdr2 = QLabel("<b>Faction vs. General Spawn Sliders</b> - Slide left for more neutral wasteland gear, right for more faction-themed gear:")
        hdr2.setWordWrap(True)
        t2_lay.addWidget(hdr2)

        try:
            _horiz = Qt.Orientation.Horizontal
        except AttributeError:
            _horiz = Qt.Horizontal

        f_grid = QGridLayout()
        f_grid.setSpacing(8)
        self._ratio_sliders = {}
        saved_ratios = self.settings.get("faction_ratios", {})
        for idx, (fac, (df, dg)) in enumerate(DEFAULT_FACTION_RATIOS.items()):
            cf, cg = saved_ratios.get(fac, [df, dg])
            tot = max(1, int(cf) + int(cg))
            pct = int(round(100 * int(cf) / tot))
            card = QGroupBox(fac)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(8, 12, 8, 6); cl.setSpacing(4)
            lbl_val = QLabel()
            sld = QSlider(_horiz); sld.setRange(0, 100); sld.setSingleStep(5); sld.setPageStep(10); sld.setValue(pct)
            def _upd_sld(val, lb=lbl_val):
                f_w = round(val / 10)
                g_w = 10 - f_w
                lb.setText(f"{val}% Faction  /  {100 - val}% General   ({f_w}:{g_w})")
            _upd_sld(pct)
            sld.valueChanged.connect(_upd_sld)
            sld.valueChanged.connect(self._refresh_pool_preview)
            cl.addWidget(lbl_val); cl.addWidget(sld)
            r, c = divmod(idx, 3)
            f_grid.addWidget(card, r, c)
            self._ratio_sliders[fac] = sld
        t2_lay.addLayout(f_grid)

        act_p = {p.lower() for p in self.organizer.pluginList().pluginNames() if bool(self.organizer.pluginList().state(p) & 2)}
        self.chk_sm_eq = QCheckBox("Super Mutant Equality (Allow Pistols, SMGs, Shotguns & Energy weapons on Super Mutants)")
        self.chk_sm_eq.setChecked(bool(self.settings.get("supermutant_equality", has_supermutant_animation_unlock(act_p))))
        self.chk_sm_eq.toggled.connect(self._refresh_pool_preview)
        t2_lay.addWidget(self.chk_sm_eq)

        sub_t2 = QTabWidget()
        self.tbl_pool_matrix = QTableWidget(0, 3)
        self.tbl_pool_matrix.setHorizontalHeaderLabels(["Vanilla Target List", "Subscribed Virtual Pools", "Weights"])
        self.tbl_pool_matrix.horizontalHeader().setStretchLastSection(True)
        self.tbl_pool_matrix.setColumnWidth(0, 290); self.tbl_pool_matrix.setColumnWidth(1, 460)
        sub_t2.addTab(self.tbl_pool_matrix, "Pool Routing Summary")

        self.pool_preview = QPlainTextEdit(); self.pool_preview.setReadOnly(True)
        sub_t2.addTab(self.pool_preview, "Raw MasterPools INI")
        t2_lay.addWidget(sub_t2, 1)

        p_btns = QHBoxLayout()
        btn_reset_r = QPushButton("Reset Default Sliders"); btn_save_r = QPushButton("Save & Rebuild RobCo_MasterPools_LL.ini")
        btn_reset_r.clicked.connect(self._reset_ratios); btn_save_r.clicked.connect(self._save_ratios)
        p_btns.addWidget(btn_reset_r); p_btns.addStretch(); p_btns.addWidget(btn_save_r)
        t2_lay.addLayout(p_btns)
        self.main_tabs.addTab(tab2, "2. Faction Weight Splits & Pool Matrix")

        # --- TAB 3: Live INI Preview ---
        tab3 = QWidget(); t3_lay = QVBoxLayout(tab3)
        self.ini_preview = QPlainTextEdit(); self.ini_preview.setReadOnly(True)
        t3_lay.addWidget(self.ini_preview)
        self.main_tabs.addTab(tab3, "3. Live INI Preview")

        # Bottom Action Bar
        bot = QHBoxLayout()
        self.lbl_status = QLabel("Ready")
        self.lbl_status.setStyleSheet("color: #39ff14;")
        btn_save = QPushButton("Save Patch")
        btn_save_next = QPushButton("Save Patch && Next Unpatched >>")
        btn_close = QPushButton("Close")
        btn_save.clicked.connect(lambda: self._save_patch(jump_next=False))
        btn_save_next.clicked.connect(lambda: self._save_patch(jump_next=True))
        btn_close.clicked.connect(self.reject)
        bot.addWidget(self.lbl_status, 1); bot.addWidget(btn_save); bot.addWidget(btn_save_next); bot.addWidget(btn_close)
        root.addLayout(bot)

        # Connect signals
        self.search_mod.textChanged.connect(self._filter_mods)
        self.chk_unpatched_only.toggled.connect(lambda _: self._filter_mods(self.search_mod.text()))
        self.combo_mod.currentIndexChanged.connect(self._on_mod_changed)
        self.combo_plugin.currentIndexChanged.connect(self._parse_current_plugin)
        self.btn_next_mod.clicked.connect(self._on_next_unpatched)
        self.btn_batch.clicked.connect(self._on_batch_preview)
        self.chk_script_inj.toggled.connect(lambda c: (self.settings.__setitem__("include_script_injected", bool(c)), save_wizard_prefs({"include_script_injected": bool(c)})))
        btn_chk_all.clicked.connect(lambda: self._set_tab_checks(True))
        btn_unchk_all.clicked.connect(lambda: self._set_tab_checks(False))
        btn_copy_t.clicked.connect(self._copy_first_target_to_tab)
        self.main_tabs.currentChanged.connect(lambda idx: self._refresh_live_ini_preview() if idx == 2 else (self._refresh_pool_preview() if idx == 1 else None))
        self._refresh_pool_preview()

    def _make_item_tree(self) -> QTreeWidget:
        tree = QTreeWidget()
        tree.setHeaderLabels(["Record / Item", "Details / Contents", "Target Leveled Lists / Pools", "Set Role"])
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
        tree.setColumnWidth(0, 330); tree.setColumnWidth(2, 390); tree.setColumnWidth(3, 175)
        return tree

    def _populate_mods(self):
        self._all_candidate_mods = []
        mods_dir = self.organizer.modsPath()
        for mod_name in self.organizer.modList().allModsByProfilePriority():
            if mod_name == OUTPUT_MOD_NAME or mod_name in self.ignored_mods or mod_name.endswith("_separator"):
                continue
            if not bool(self.organizer.modList().state(mod_name) & mobase.ModState.ACTIVE):
                continue
            mp = os.path.join(mods_dir, mod_name)
            if os.path.isdir(mp) and any(f.lower().endswith((".esp", ".esl", ".esm")) for f in os.listdir(mp)):
                self._all_candidate_mods.append(mod_name)
        self._filter_mods(self.search_mod.text(), initial_select=self._preselect_mod)

    def _filter_mods(self, text, initial_select=None):
        q = text.strip().lower() if isinstance(text, str) else ""
        target = initial_select or self.combo_mod.currentText()
        unpatched = self.chk_unpatched_only.isChecked()
        patched_set = find_already_patched_plugins(self.organizer.modsPath()) if unpatched else set()
        mods_dir = self.organizer.modsPath()
        self.combo_mod.blockSignals(True); self.combo_mod.clear()
        for mod in self._all_candidate_mods:
            if q and q not in mod.lower():
                continue
            if unpatched:
                mp = os.path.join(mods_dir, mod)
                if not os.path.isdir(mp) or not any(f.lower().endswith((".esp", ".esl", ".esm")) and f.lower() not in patched_set for f in os.listdir(mp)):
                    continue
            self.combo_mod.addItem(mod)
        if target and self.combo_mod.findText(target) >= 0: self.combo_mod.setCurrentText(target)
        elif self.combo_mod.count() > 0: self.combo_mod.setCurrentIndex(0)
        self.combo_mod.blockSignals(False)
        self._on_mod_changed()

    def _on_mod_changed(self):
        self.combo_plugin.blockSignals(True); self.combo_plugin.clear()
        mod_name = self.combo_mod.currentText()
        if mod_name:
            mp = os.path.join(self.organizer.modsPath(), mod_name)
            if os.path.isdir(mp):
                for fn in sorted(os.listdir(mp)):
                    if fn.lower().endswith((".esp", ".esl", ".esm")):
                        self.combo_plugin.addItem(fn)
        if self._preselect_plugin and self.combo_plugin.findText(self._preselect_plugin) >= 0:
            self.combo_plugin.setCurrentText(self._preselect_plugin); self._preselect_plugin = None
        elif self.combo_plugin.count() > 0:
            self.combo_plugin.setCurrentIndex(0)
        self.combo_plugin.blockSignals(False)
        self._parse_current_plugin()

    def _parse_current_plugin(self):
        mod_name, plugin_name = self.combo_mod.currentText(), self.combo_plugin.currentText()
        for t in (self.list_weapons, self.list_armors, self.list_creatures): t.clear()
        self._item_targets.clear(); self._item_roles.clear(); self._row_widgets.clear()
        self.lbl_warning.clear()
        if not mod_name or not plugin_name:
            self.current_parsed = self.current_plugin = None
            return
        mods_dir = self.organizer.modsPath()
        res = self.organizer.resolvePath(plugin_name)
        parsed = parse_plugin(res if res and os.path.isfile(res) else os.path.join(mods_dir, mod_name, plugin_name))
        self.current_parsed, self.current_plugin = parsed, plugin_name
        if not parsed:
            self.lbl_warning.setText("Failed to parse plugin")
            return
        if is_protected_overhaul(plugin_name, parsed):
            self.lbl_warning.setText("Warning: Faction/NPC Overhaul detected (Auto-protected from Override Shield)")
        elif parsed.get("has_script_injector"):
            self.lbl_warning.setText("Warning: Mod contains a script injector quest")
        elif plugin_name.lower() in find_already_patched_plugins(mods_dir):
            self.lbl_warning.setText("Notice: This plugin already has an active RobCo INI")
        self._populate_lists(parsed)

    def _populate_lists(self, parsed: dict):
        mods_dir = self.organizer.modsPath()
        saved_ov = load_user_overrides(mods_dir).get((self.current_plugin or "").lower(), {})
        saved_facs = saved_ov.get("item_factions", {}) if isinstance(saved_ov, dict) else {}
        self._saved_roles = saved_ov.get("item_roles", {}) if isinstance(saved_ov, dict) else {}
        if self._counts is None: self._counts = count_all_ll_entries(mods_dir)
        if self._overhaul_cache is None: self._overhaul_cache = collect_overhaul_lists(self.organizer, "")
        ew, ea = self._overhaul_cache
        for lbl, fid in ew + ea: self._label_map[fid] = lbl

        act_p = {p.lower() for p in self.organizer.pluginList().pluginNames() if bool(self.organizer.pluginList().state(p) & 2)}
        sug = suggest_targets_heuristic(parsed, self._counts, open_plugins=act_p)
        self._per_item_sug = sug.get("per_item_targets", {})
        for cb in (self.chk_early, self.chk_mid, self.chk_late, self.chk_custom): cb.setChecked(False)
        if isinstance(saved_ov, dict) and "level" in saved_ov:
            self.spin_level.setValue(max(1, min(100, int(saved_ov.get("level", 1)))))
            self.spin_chance.setValue(max(0, min(99, int(saved_ov.get("chance", 0)))))
            self.spin_weight.setValue(max(1, min(10, int(saved_ov.get("weight", 1)))))
            self.chk_custom.setChecked(True)
            self.chk_outfit_set.setChecked(bool(saved_ov.get("use_all_set", False)))
        else:
            t_str = sug.get("tier", "early")
            (self.chk_late if t_str == "late" else (self.chk_mid if t_str == "mid" else self.chk_early)).setChecked(True)

        w_pools = [(f"Pool -> {v.split(' -> ')[0]}", k) for k, v in POOL_DESCRIPTIONS.items() if "_ARMO_" not in k]
        a_pools = [(f"Pool -> {v.split(' -> ')[0]}", k) for k, v in POOL_DESCRIPTIONS.items() if "_ARMO_" in k]
        def_w = [t for t in sug.get("targets", []) if t in _WEAPON_FIDS or (t.startswith("POOL::") and "_ARMO_" not in t)]
        def_a = [t for t in sug.get("targets", []) if t in _ARMOR_FIDS or (t.startswith("POOL::") and "_ARMO_" in t)]
        def_n = [t for t in sug.get("targets", []) if t not in def_w and t not in def_a]
        rw = [r for r in parsed.get("root_lvli", []) if r.get("category") == "WEAP"]
        ra = [r for r in parsed.get("root_lvli", []) if r.get("category") == "ARMO"]
        rn = [r for r in parsed.get("root_lvli", []) if r.get("category") == "NPC_"]
        self._fill_tree(self.list_weapons, rw, parsed.get("weap_families", []), w_pools + WEAPON_LISTS + ew, saved_facs, def_w)
        self._fill_tree(self.list_armors, ra, parsed.get("armo_list", []), a_pools + ARMOR_LISTS + ea, saved_facs, def_a)
        self._fill_tree(self.list_creatures, rn, parsed.get("npc_list", []), CREATURE_LISTS, saved_facs, def_n)
        if rw or parsed.get("weap_families"): self.item_tabs.setCurrentIndex(0)
        elif ra or parsed.get("armo_list"): self.item_tabs.setCurrentIndex(1)
        elif rn or parsed.get("npc_list"): self.item_tabs.setCurrentIndex(2)

    def _update_row_target_ui(self, fid: str):
        info = self._row_widgets.get(fid)
        if not info:
            return
        lbl_w, btn_w = info
        sel = self._item_targets.get(fid, [])
        if not sel:
            lbl_w.setText("Auto (Pool Matrix)"); lbl_w.setToolTip("Automatic 4-stage Pool Matrix routing")
            btn_w.setText("Pick Lists...")
        else:
            names = [str(self._label_map.get(f, f)) for f in sel]
            lbl_w.setText(names[0] if len(names) == 1 else f"[{len(names)} targets] " + ", ".join(names))
            lbl_w.setToolTip("\n".join(f"- {n}" for n in names))
            btn_w.setText(f"Edit ({len(sel)})...")

    def _fill_tree(self, tree: QTreeWidget, root_items: list, fam_items: list, options: list, saved_facs: dict, def_fids: list):
        tree.setUpdatesEnabled(False)
        def add_row(rec: dict, checked: bool):
            fid = rec.get("form_id", "")
            raw = saved_facs.get(fid)
            is_skip = (raw == "SKIP" or raw == ["SKIP"])
            init = [x for x in raw if ("|" in str(x) or str(x).startswith("POOL::"))] if (isinstance(raw, list) and not is_skip) else list(self._per_item_sug.get(fid, def_fids))
            self._item_targets[fid] = init
            title, detail, tip = _describe_record(rec)
            it = QTreeWidgetItem(tree)
            it.setText(0, title); it.setText(1, detail); it.setToolTip(0, tip); it.setToolTip(1, tip)
            it.setData(0, QtUserRole, rec)
            it.setCheckState(0, QtUnchecked if is_skip else (QtChecked if checked else QtUnchecked))
            cw = QWidget(); cl = QHBoxLayout(cw); cl.setContentsMargins(2, 1, 2, 1)
            lt = QLabel(); bt = QPushButton(); bt.setMinimumWidth(115); bt.setMaximumWidth(125); bt.setStyleSheet("padding: 2px 6px;")
            cl.addWidget(lt, 1); cl.addWidget(bt, 0)
            tree.setItemWidget(it, 2, cw)
            if rec.get("type") == "ARMO" or (rec.get("type") == "LVLI" and rec.get("category") == "ARMO"):
                rcb = QComboBox(); rcb.setEditable(True)
                rcb.addItems(["Outfit Set 1 - Wear Together", "Outfit Set 2 - Wear Together", "Outfit Set 3 - Wear Together", "Variant Pool A - Pick 1 Random", "Variant Pool B - Pick 1 Random"])
                low_r = f"{rec.get('name','')} {rec.get('edid','')}".lower()
                def_r = "Variant Pool A - Pick 1 Random" if any(k in low_r for k in ("helmet", "hood", "hat", "mask", "goggles", "visor", "beret", "cap", "backpack", "bag")) else ("Outfit Set 3 - Wear Together" if "heavy" in low_r else ("Outfit Set 2 - Wear Together" if any(k in low_r for k in ("sturdy", "medium")) else "Outfit Set 1 - Wear Together"))
                def_r = self._saved_roles.get(fid, def_r)
                rcb.setCurrentText(def_r); self._item_roles[fid] = def_r
                rcb.currentTextChanged.connect(lambda v, f=fid: self._item_roles.__setitem__(f, v))
                tree.setItemWidget(it, 3, rcb)
            elif rec.get("type") in ("LVLI", "LVLN"):
                it.setText(3, "Author LVLI (As-Is)")
            self._row_widgets[fid] = (lt, bt)
            self._update_row_target_ui(fid)
            bt.clicked.connect(lambda _=False, f=fid, t=title, o=options: self._open_row_picker(f, t, o))

        has_prim = any(not r.get("is_unique", False) for r in root_items)
        for r in root_items: add_row(r, not r.get("is_unique", False))
        for r in fam_items: add_row(r, not has_prim and not r.get("is_unique", False) and r.get("armor_arch") not in ("Gloves/Hands", "Accessory"))
        tree.setUpdatesEnabled(True)

    def _open_row_picker(self, fid: str, title: str, options: list):
        dlg = ItemMultiTargetDialog(title, options, self._item_targets.get(fid, []), (self._counts or {}), parent=self)
        if exec_dialog(dlg):
            self._item_targets[fid] = dlg.get_selected()
            self._update_row_target_ui(fid)

    def _copy_first_target_to_tab(self):
        tree = self.item_tabs.currentWidget()
        if isinstance(tree, QTreeWidget) and tree.topLevelItemCount() > 0:
            f0 = list(self._item_targets.get(tree.topLevelItem(0).data(0, QtUserRole).get("form_id", ""), []))
            for i in range(1, tree.topLevelItemCount()):
                if tree.topLevelItem(i).checkState(0) == QtChecked:
                    fid = tree.topLevelItem(i).data(0, QtUserRole).get("form_id", "")
                    self._item_targets[fid] = list(f0); self._update_row_target_ui(fid)

    def _set_tab_checks(self, checked: bool):
        tree = self.item_tabs.currentWidget()
        if isinstance(tree, QTreeWidget):
            for i in range(tree.topLevelItemCount()):
                tree.topLevelItem(i).setCheckState(0, QtChecked if checked else QtUnchecked)

    def _get_selected_items(self) -> dict:
        c = lambda t: [t.topLevelItem(i).data(0, QtUserRole) for i in range(t.topLevelItemCount()) if t.topLevelItem(i).checkState(0) == QtChecked]
        return {"WEAP": c(self.list_weapons), "ARMO": c(self.list_armors), "NPC_": c(self.list_creatures)}

    def _get_tiers(self) -> list:
        wt = self.spin_weight.value()
        tiers = []
        if self.chk_early.isChecked(): tiers.append((1, 0, wt))
        if self.chk_mid.isChecked(): tiers.append((15, 25, wt))
        if self.chk_late.isChecked(): tiers.append((30, 50, wt))
        if self.chk_custom.isChecked(): tiers.append((self.spin_level.value(), self.spin_chance.value(), wt))
        return tiers or [(1, 0, wt)]

    def _get_ratios(self) -> dict:
        out = {}
        for fac, sld in self._ratio_sliders.items():
            fw = round(sld.value() / 10)
            out[fac] = (fw, 10 - fw)
        return out

    def _reset_ratios(self):
        for fac, (df, dg) in DEFAULT_FACTION_RATIOS.items():
            tot = max(1, df + dg)
            self._ratio_sliders[fac].setValue(int(round(100 * df / tot)))

    def _refresh_pool_preview(self):
        act_p = {p.lower() for p in self.organizer.pluginList().pluginNames() if bool(self.organizer.pluginList().state(p) & 2)}
        self.pool_preview.setPlainText(build_master_pool_ini(self._get_ratios(), installed_plugins=act_p, pool_prefix="RobCo_Pool_"))
        if hasattr(self, "tbl_pool_matrix"):
            from .robco_data import MASTER_POOL_SUBSCRIPTIONS
            from .robco_engine import compute_pool_weights, _FACTION_PREFIX_MAP
            self.tbl_pool_matrix.setRowCount(0)
            for v_fid, subs in MASTER_POOL_SUBSCRIPTIONS.items():
                r = self.tbl_pool_matrix.rowCount(); self.tbl_pool_matrix.insertRow(r)
                self.tbl_pool_matrix.setItem(r, 0, QTableWidgetItem(_FID_TO_LABEL.get(v_fid, v_fid)))
                self.tbl_pool_matrix.setItem(r, 1, QTableWidgetItem(", ".join(POOL_DESCRIPTIONS.get(f"POOL::{item[0]}", item[0]).split(" -> ")[0] for item in subs)))
                w_pairs = compute_pool_weights(subs, _FACTION_PREFIX_MAP.get(v_fid, ""), self._get_ratios())
                self.tbl_pool_matrix.setItem(r, 2, QTableWidgetItem(", ".join(f"{pn.split('_')[-1]}:{wt}" for pn, wt in w_pairs)))

    def _save_ratios(self):
        ratios = {k: list(v) for k, v in self._get_ratios().items()}
        self.settings["faction_ratios"] = ratios
        self.settings["supermutant_equality"] = self.chk_sm_eq.isChecked()
        save_wizard_prefs({"faction_ratios": ratios, "supermutant_equality": self.chk_sm_eq.isChecked()})
        ini_dir = os.path.join(self.organizer.modsPath(), OUTPUT_MOD_NAME, "F4SE", "Plugins", "RobCo_Patcher", "leveledList")
        os.makedirs(ini_dir, exist_ok=True)
        _ensure_master_pools_ini(ini_dir, os.path.join(self.organizer.modsPath(), OUTPUT_MOD_NAME, "RobCo_AutoSubLists.esp"))
        auto_activate_output(self.organizer)
        self.lbl_status.setText("Saved Faction Weight Splits & rebuilt RobCo_MasterPools_LL.ini")

    def _refresh_live_ini_preview(self):
        items = self._get_selected_items()
        if not any(items.values()):
            self.ini_preview.setPlainText("; No items currently checked for this plugin.")
            return
        from .robco_engine import generate_robco_ini
        assigns = []
        for cat in ("WEAP", "ARMO", "NPC_"):
            for r in items.get(cat, []):
                fid = r.get("form_id", "")
                for lvl, chg, wt in self._get_tiers():
                    assigns.append({"form_id": fid, "name": r.get("name", fid), "targets": self._item_targets.get(fid, []), "level": lvl, "chance": chg, "count": wt})
        self.ini_preview.setPlainText(generate_robco_ini(self.current_plugin or "preview.esp", assigns))

    def _save_patch(self, jump_next: bool = False):
        items = self._get_selected_items()
        if self.chk_outfit_set.isChecked() and len(items.get("ARMO", [])) > 1:
            sets = {}
            for r in items["ARMO"]:
                if r.get("type") == "ARMO":
                    role = self._item_roles.get(r.get("form_id", ""), "Outfit Set 1 - Wear Together")
                    if "random" not in role.lower():
                        sets.setdefault(role, []).append(r)
            for s_name, members in sets.items():
                archs = {m.get("armor_arch", "") for m in members}
                if "Monolithic Outfit" in archs and ("Underarmor" in archs or "Modular Armor" in archs):
                    QMessageBox.warning(self, "Incompatible Armor Bundle", f"In '{s_name}', a Monolithic Outfit overlaps Underarmor/Modular Armor.")
                    return
                used_mask = 0
                for m in members:
                    ms = m.get("armo_slots", 0)
                    if ms and (used_mask & ms):
                        QMessageBox.warning(self, "Overlapping Biped Slots", f"In '{s_name}', '{m.get('name')}' shares a biped slot with another piece.")
                        return
                    used_mask |= ms
        targets = {"WEAP": [], "ARMO": [], "NPC_": []}
        for k in ("WEAP", "ARMO", "NPC_"):
            for r in items.get(k, []):
                for fv in self._item_targets.get(r.get("form_id", ""), []):
                    if fv and fv not in targets[k]: targets[k].append(fv)
        tiers = self._get_tiers()
        plugin_fname = self.current_plugin or "unknown.esp"
        mod_name_txt = self.combo_mod.currentText() or "Unknown Mod"
        mods_dir = self.organizer.modsPath()
        ini_dir = os.path.join(mods_dir, OUTPUT_MOD_NAME, "F4SE", "Plugins", "RobCo_Patcher", "leveledList")
        if write_robco_ini(ini_dir, plugin_fname, mod_name_txt, items, targets, tiers, 0, self.chk_bundle.isChecked(), True, {f: list(v) for f, v in self._item_targets.items() if v}, self.chk_outfit_set.isChecked(), dict(self._item_roles), bundle_ammo=self.chk_bundle_ammo.isChecked()):
            t0 = tiers[0]
            save_user_override(mods_dir, plugin_fname, {"targets": targets["WEAP"] + targets["ARMO"] + targets["NPC_"], "level": t0[0], "chance": t0[1], "weight": t0[2], "item_factions": {f: list(v) for f, v in self._item_targets.items() if v}, "item_roles": dict(self._item_roles), "use_all_set": self.chk_outfit_set.isChecked()})
            build_override_shield(self.organizer, os.path.join(mods_dir, OUTPUT_MOD_NAME, "RobCo_OverrideShield.esp"), load_json_set(WHITELIST_FILE, lower=True))
            auto_activate_output(self.organizer)
            self.lbl_status.setText(f"Saved {os.path.splitext(plugin_fname)[0]}_RobCo_LL.ini!")
            if jump_next: self._on_next_unpatched()
        else:
            QMessageBox.warning(self, "Nothing Saved", "Check at least one item with a target list or pool first.")

    def _on_next_unpatched(self):
        self.search_mod.clear()
        mods_dir = self.organizer.modsPath()
        patched = find_already_patched_plugins(mods_dir)
        inc_s = self.chk_script_inj.isChecked()
        cur = self.combo_mod.currentText()
        names = list(self.organizer.modList().allModsByProfilePriority())
        start = (names.index(cur) + 1) if cur in names else 0
        for name in names[start:]:
            if name == OUTPUT_MOD_NAME or name in self.ignored_mods or name.endswith("_separator") or not bool(self.organizer.modList().state(name) & mobase.ModState.ACTIVE): continue
            mp = os.path.join(mods_dir, name)
            if not os.path.isdir(mp): continue
            for f in os.listdir(mp):
                if not f.lower().endswith((".esp", ".esl", ".esm")) or f.lower() in patched: continue
                if not inc_s:
                    res = self.organizer.resolvePath(f)
                    pi = parse_plugin(res if res and os.path.isfile(res) else os.path.join(mp, f))
                    if pi and pi.get("has_script_injector"): continue
                idx = self.combo_mod.findText(name)
                if idx >= 0: self.combo_mod.setCurrentIndex(idx); return
        QMessageBox.information(self, "Complete", "No more unpatched active mods found.")

    def _on_skip_ignore(self):
        m = self.combo_mod.currentText()
        if m: self.ignored_mods.add(m); save_json_set(IGNORE_FILE, self.ignored_mods)
        self._on_next_unpatched()

    def _on_reset_ignored(self):
        cnt = len(self.ignored_mods)
        if not cnt:
            QMessageBox.information(self, "Ignored Mods", "Your ignored mods list is already empty.")
            return
        if QMessageBox.question(self, "Reset Ignored Mods", f"Restore all {cnt} ignored mod(s) back into the wizard?") == MsgYes:
            self.ignored_mods.clear()
            save_json_set(IGNORE_FILE, self.ignored_mods)
            self._populate_mods()
            self.lbl_status.setText(f"Restored {cnt} previously ignored mod(s).")

    def _on_purge_output(self):
        from .robco_utils import purge_wizard_output
        purge_wizard_output(self.organizer)
        self._populate_mods()
        self.lbl_status.setText("Purged wizard output & refreshed mod list.")

    def _on_batch_preview(self):
        from .batch_dialog import BatchPreviewDialog
        if exec_dialog(BatchPreviewDialog(self.organizer, parent=self, include_script_injected=self.chk_script_inj.isChecked())):
            self._populate_mods()

    def _on_toggle_whitelist(self):
        p = self.combo_plugin.currentText().strip()
        if not p: return
        wl = load_json_set(WHITELIST_FILE, lower=True)
        if p.lower() in wl: wl.remove(p.lower()); msg = f"Removed {p} from Shield Whitelist."
        else: wl.add(p.lower()); msg = f"Added {p} to Shield Whitelist."
        save_json_set(WHITELIST_FILE, wl); self.lbl_status.setText(msg)

    def _on_build_shield(self):
        ok, cnt, srcs = build_override_shield(self.organizer, os.path.join(self.organizer.modsPath(), OUTPUT_MOD_NAME, "RobCo_OverrideShield.esp"), load_json_set(WHITELIST_FILE, lower=True))
        auto_activate_output(self.organizer)
        self.lbl_status.setText(f"Override Shield updated ({cnt} vanilla list(s) protected from {len(srcs)} mod(s))." if ok else "Override Shield check failed.")

    def _on_translate_vanilla_ll(self):
        m, p = self.combo_mod.currentText(), self.combo_plugin.currentText()
        if not m or not p: return
        res = self.organizer.resolvePath(p)
        tp = res if res and os.path.isfile(res) else os.path.join(self.organizer.modsPath(), m, p)
        entries = ([] if is_protected_overhaul(p) else extract_direct_ll_translations(tp)) + extract_vmad_ll_injections(tp)
        if not entries: QMessageBox.information(self, "No Overrides", f"{p} has no vanilla LVLI/LVLN overrides or VMAD injections."); return
        write_translated_ll_ini(os.path.join(self.organizer.modsPath(), OUTPUT_MOD_NAME, "F4SE", "Plugins", "RobCo_Patcher", "leveledList"), p, m, entries)
        auto_activate_output(self.organizer); self.lbl_status.setText(f"Translated {len(entries)} entries from {p}!")

    def _on_reload_addons(self):
        load_wizard_addons(); self._label_map.update(_FID_TO_LABEL); self._parse_current_plugin()
        self.lbl_status.setText("Reloaded modular JSON addons from addons/*.json!")

    def _export_current_mod_csv(self):
        m, p = self.combo_mod.currentText(), self.combo_plugin.currentText()
        if not m or not p: return
        dp = os.path.join(self.organizer.modsPath(), OUTPUT_MOD_NAME, f"{os.path.splitext(p)[0]}_Manual_Preview.csv")
        os.makedirs(os.path.dirname(dp), exist_ok=True)
        path, _ = QFileDialog.getSaveFileName(self, "Export Current Mod CSV", dp, "CSV Files (*.csv)")
        if not path: return
        rows = [[m, p, "YES" if tr.topLevelItem(i).checkState(0) == QtChecked else "NO", ck, (tr.topLevelItem(i).data(0, QtUserRole) or {}).get("form_id", ""), (tr.topLevelItem(i).data(0, QtUserRole) or {}).get("name", ""), "; ".join(self._item_targets.get((tr.topLevelItem(i).data(0, QtUserRole) or {}).get("form_id", ""), []))] for ck, tr in (("WEAP", self.list_weapons), ("ARMO", self.list_armors), ("NPC_", self.list_creatures)) for i in range(tr.topLevelItemCount())]
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f); w.writerow(["Mod", "Plugin", "Checked", "Category", "FormID", "Name", "Assigned Targets"]); w.writerows(rows)
        self.lbl_status.setText(f"Exported {len(rows)} rows to CSV.")


class RobCoLeveledListWizard(mobase.IPluginTool):
    def __init__(self):
        super().__init__(); self._organizer = None; self._parent = None
    def init(self, organizer: mobase.IOrganizer) -> bool:
        self._organizer = organizer; return True
    def name(self) -> str: return "RobCo Leveled List Wizard"
    def author(self) -> str: return "RobCo Wizard"
    def description(self) -> str: return "Automated & manual RobCo Patcher leveled list generator with Pool Matrix routing."
    def version(self) -> mobase.VersionInfo: return mobase.VersionInfo(0, 2, 0, mobase.ReleaseType.BETA)
    def isActive(self) -> bool: return self._organizer.pluginList().state("Fallout4.esm") == mobase.PluginState.ACTIVE
    def settings(self) -> list: return []
    def displayName(self) -> str: return "RobCo Leveled List Wizard"
    def tooltip(self) -> str: return "Open RobCo Leveled List Wizard"
    def icon(self): return QIcon()
    def setParentWidget(self, widget) -> None: self._parent = widget
    def display(self) -> None:
        from .robco_utils import WizardSplashDialog
        splash = WizardSplashDialog(self._parent, message="Scanning active mods & RobCo Patcher INIs...")
        try:
            dlg = RobCoWizardDialog(self._organizer, parent=self._parent, splash=splash)
        finally:
            splash.close()
        exec_dialog(dlg)


def createPlugin():
    return RobCoLeveledListWizard()


