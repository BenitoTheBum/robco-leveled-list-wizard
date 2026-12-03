"""Reusable collapsible & searchable target list picker for RobCo Leveled List Wizard."""

from collections import OrderedDict

try:
    from PyQt6.QtWidgets import (
        QCheckBox, QHBoxLayout, QLabel, QLineEdit,
        QPushButton, QScrollArea, QVBoxLayout, QWidget,
    )
except ImportError:
    from PyQt5.QtWidgets import (
        QCheckBox, QHBoxLayout, QLabel, QLineEdit,
        QPushButton, QScrollArea, QVBoxLayout, QWidget,
    )

try:
    from .robco_data import (
        WEAPON_LISTS, ARMOR_LISTS, CREATURE_LISTS,
        POOL_DESCRIPTIONS, MASTER_POOL_SUBSCRIPTIONS,
    )
except ImportError:
    from robco_data import (
        WEAPON_LISTS, ARMOR_LISTS, CREATURE_LISTS,
        POOL_DESCRIPTIONS, MASTER_POOL_SUBSCRIPTIONS,
    )

_WEAP_POOL_ITEMS = [
    (f"Pool -> {desc.split(' -> ')[0]}", pid, desc)
    for pid, desc in POOL_DESCRIPTIONS.items()
    if "_ARMO_" not in pid
]
_ARMO_POOL_ITEMS = [
    (f"Pool -> {desc.split(' -> ')[0]}", pid, desc)
    for pid, desc in POOL_DESCRIPTIONS.items()
    if "_ARMO_" in pid
]


class VanillaTargetPicker(QWidget):
    """Three-column collapsible faction/pool target list selector with live search & summary."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._checkboxes = {}
        self._cb_category = {}
        self._group_widgets = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        bar = QHBoxLayout()
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Filter target lists by pool, faction, role, or EditorID...")
        self.search_box.textChanged.connect(self._filter_checkboxes)
        bar.addWidget(self.search_box)

        self.btn_expand = QPushButton("Expand All")
        self.btn_collapse = QPushButton("Collapse All")
        self.btn_clear = QPushButton("Clear All")
        self.btn_expand.clicked.connect(lambda: self._set_all_expanded(True))
        self.btn_collapse.clicked.connect(lambda: self._set_all_expanded(False))
        self.btn_clear.clicked.connect(self._clear_all_checks)
        bar.addWidget(self.btn_expand)
        bar.addWidget(self.btn_collapse)
        bar.addWidget(self.btn_clear)
        layout.addLayout(bar)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self._container = QWidget()
        self._cols_layout = QHBoxLayout(self._container)
        self.scroll.setWidget(self._container)
        layout.addWidget(self.scroll)

        self.lbl_summary = QLabel("Selected Targets: 0 Weapons, 0 Armors, 0 Creatures")
        self.lbl_summary.setStyleSheet("color: #39ff14; font-weight: bold;")
        layout.addWidget(self.lbl_summary)

    def _clear_layout(self, lay):
        while lay.count():
            item = lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                self._clear_layout(item.layout())

    def populate(self, selected_fids: set, counts: dict):
        self._clear_layout(self._cols_layout)
        self._checkboxes.clear()
        self._cb_category.clear()
        self._group_widgets.clear()
        self.search_box.blockSignals(True)
        self.search_box.clear()
        self.search_box.blockSignals(False)

        sections = [
            ("WEAP", "WEAPONS", WEAPON_LISTS, _WEAP_POOL_ITEMS),
            ("ARMO", "ARMORS & WORLD LOOT", ARMOR_LISTS, _ARMO_POOL_ITEMS),
            ("NPC_", "CREATURE SPAWNS & INVENTORIES", CREATURE_LISTS, []),
        ]

        for cat_key, header_title, items_list, pool_items in sections:
            col_box = QVBoxLayout()
            lbl_header = QLabel(f"=== {header_title} ===")
            lbl_header.setStyleSheet("color: #39ff14; font-weight: bold; padding-bottom: 4px;")
            col_box.addWidget(lbl_header)

            grouped = OrderedDict()
            if pool_items:
                grouped["Virtual Pools (Recommended)"] = [
                    (sub, desc, pid) for sub, pid, desc in pool_items
                ]
            for label, fid in items_list:
                grp, sub = label.split(" -> ", 1) if " -> " in label else ("General", label)
                subs_for_fid = MASTER_POOL_SUBSCRIPTIONS.get(fid, [])
                pulls = ", ".join(s[0] for s in subs_for_fid[:5])
                if len(subs_for_fid) > 5:
                    pulls += f" (+{len(subs_for_fid) - 5})"
                tip = f"{label} ({fid})" + (f"\n<- Pulls from: {pulls}" if pulls else "")
                grouped.setdefault(grp, []).append((sub, tip, fid))

            for grp, entries in grouped.items():
                btn = QPushButton()
                btn.setFlat(True)
                is_pool_grp = grp.startswith("Virtual Pools")
                btn.setStyleSheet(
                    "text-align: left; font-weight: bold; color: #00e5ff; padding: 2px 0px;"
                    if is_pool_grp else
                    "text-align: left; font-weight: bold; color: #39ff14; padding: 2px 0px;"
                )
                body = QWidget()
                body_lay = QVBoxLayout(body)
                body_lay.setContentsMargins(14, 0, 0, 2)
                body_lay.setSpacing(2)

                grp_cbs = []
                for sub, tip_txt, fid in entries:
                    if fid.startswith("POOL::"):
                        cb = QCheckBox(sub)
                    else:
                        count = counts.get(fid.lower(), counts.get(fid, 0))
                        cb = QCheckBox(f"{sub}  [{count}/255]")
                        if count >= 255:
                            cb.setStyleSheet("color: red; font-weight: bold;")
                        elif count >= 200:
                            cb.setStyleSheet("color: orange;")
                    cb.setToolTip(tip_txt)
                    cb.setChecked(fid in selected_fids)
                    self._checkboxes[fid] = cb
                    self._cb_category[fid] = cat_key
                    grp_cbs.append(cb)
                    body_lay.addWidget(cb)

                body.setVisible(any(c.isChecked() for c in grp_cbs))

                def _make_updater(b=btn, w=body, g=grp, cbs=grp_cbs):
                    def _upd():
                        n_sel = sum(1 for c in cbs if c.isChecked())
                        arrow = "[-]" if w.isVisible() else "[+]"
                        b.setText(f"{arrow} {g} ({n_sel}/{len(cbs)})")
                    return _upd

                upd_fn = _make_updater()
                upd_fn()
                for c in grp_cbs:
                    c.toggled.connect(lambda _, f=upd_fn: (f(), self._update_summary()))
                btn.clicked.connect(lambda _, w=body, f=upd_fn: (w.setVisible(not w.isVisible()), f()))
                self._group_widgets.append((grp, btn, body, grp_cbs, upd_fn))
                col_box.addWidget(btn)
                col_box.addWidget(body)

            col_box.addStretch()
            self._cols_layout.addLayout(col_box)

        self._update_summary()

    def _update_summary(self):
        sel = self.get_selected_by_category()
        self.lbl_summary.setText(
            f"Selected Targets: {len(sel['WEAP'])} Weapons, {len(sel['ARMO'])} Armors, {len(sel['NPC_'])} Creatures"
        )

    def _set_all_expanded(self, expanded: bool):
        for _, btn, body, _, upd_fn in self._group_widgets:
            if btn.isVisible():
                body.setVisible(expanded)
                upd_fn()

    def _clear_all_checks(self):
        for cb in self._checkboxes.values():
            if cb.isChecked():
                cb.setChecked(False)

    def _filter_checkboxes(self, text: str):
        q = text.strip().lower()
        for grp, btn, body, cbs, upd_fn in self._group_widgets:
            if not q:
                for c in cbs:
                    c.setVisible(True)
                btn.setVisible(True)
                body.setVisible(any(c.isChecked() for c in cbs))
                upd_fn()
            else:
                grp_match = q in grp.lower()
                any_vis = False
                for c in cbs:
                    vis = grp_match or (q in c.text().lower()) or (q in c.toolTip().lower())
                    c.setVisible(vis)
                    any_vis = any_vis or vis
                btn.setVisible(any_vis)
                body.setVisible(any_vis)
                upd_fn()

    def get_selected_by_category(self) -> dict:
        result = {"WEAP": [], "ARMO": [], "NPC_": []}
        for fid, cb in self._checkboxes.items():
            if cb.isChecked():
                result[self._cb_category.get(fid, "WEAP")].append(fid)
        return result
