"""Shared MO2 profile helpers, JSON persistence, compatibility shims, and INI/CSV writers."""

import csv
import json
import os
import re
from typing import Dict, List, Set, Tuple

try:
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QFileDialog, QMessageBox
    QtChecked = Qt.CheckState.Checked
    QtUnchecked = Qt.CheckState.Unchecked
    QtUserRole = Qt.ItemDataRole.UserRole
    MsgYes = QMessageBox.StandardButton.Yes
    MsgNo = QMessageBox.StandardButton.No
    _PYQT6 = True
except ImportError:
    try:
        from PyQt5.QtCore import Qt
        from PyQt5.QtWidgets import QFileDialog, QMessageBox
        QtChecked = Qt.Checked
        QtUnchecked = Qt.Unchecked
        QtUserRole = Qt.UserRole
        MsgYes = QMessageBox.Yes
        MsgNo = QMessageBox.No
    except ImportError:
        QtChecked, QtUnchecked, QtUserRole, MsgYes, MsgNo = 2, 0, 0x0100, 0x00004000, 0x00010000
    _PYQT6 = False

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_MOD_NAME = "RobCo Leveled List Wizard Output"
IGNORE_FILE = os.path.join(_BASE_DIR, "ignored_mods.json")
WHITELIST_FILE = os.path.join(_BASE_DIR, "shield_whitelist.json")
BLACKLIST_FILE = os.path.join(_BASE_DIR, "batch_blacklist.json")
PREFS_FILE = os.path.join(_BASE_DIR, "wizard_prefs.json")


def exec_dialog(dlg) -> bool:
    res = dlg.exec() if hasattr(dlg, "exec") else dlg.exec_()
    return bool(res)


def load_json_set(path: str, lower: bool = False) -> set:
    if not os.path.isfile(path):
        return set()
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        items = data if isinstance(data, list) else data.get("items", [])
        return {str(x).lower() if lower else str(x) for x in items}
    except Exception:
        return set()


def save_json_set(path: str, items: set) -> None:
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(sorted(items), f, indent=2)
    except Exception:
        pass


def load_blacklist() -> Tuple[set, set]:
    if not os.path.isfile(BLACKLIST_FILE):
        return set(), set()
    try:
        with open(BLACKLIST_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return (
            {str(x).lower() for x in data.get("plugins", [])},
            {str(x).lower() for x in data.get("mods", [])},
        )
    except Exception:
        return set(), set()


def save_blacklist(plugins: set, mods: set) -> None:
    try:
        with open(BLACKLIST_FILE, "w", encoding="utf-8") as f:
            json.dump({"plugins": sorted(plugins), "mods": sorted(mods)}, f, indent=2)
    except Exception:
        pass


def load_wizard_prefs() -> dict:
    if not os.path.isfile(PREFS_FILE):
        return {}
    try:
        with open(PREFS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_wizard_prefs(updates: dict) -> None:
    cur = load_wizard_prefs()
    cur.update(updates or {})
    try:
        with open(PREFS_FILE, "w", encoding="utf-8") as f:
            json.dump(cur, f, indent=2)
    except Exception:
        pass

def _overrides_path(mods_dir: str) -> str:
    if mods_dir:
        out_p = os.path.join(mods_dir, OUTPUT_MOD_NAME, "user_overrides.json")
        if os.path.isfile(out_p):
            return out_p
    return os.path.join(_BASE_DIR, "user_overrides.json")


def load_user_overrides(mods_dir: str = "") -> dict:
    path = _overrides_path(mods_dir)
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return {str(k).lower(): v for k, v in data.items()} if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_user_override(mods_dir: str, plugin_name: str, rule: dict) -> None:
    path = _overrides_path(mods_dir)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    cur = load_user_overrides(mods_dir)
    cur[plugin_name.strip().lower()] = rule
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(cur, f, indent=2)
    except Exception:
        pass


def delete_user_override(mods_dir: str, plugin_name: str) -> None:
    path = _overrides_path(mods_dir)
    cur = load_user_overrides(mods_dir)
    if plugin_name.strip().lower() in cur:
        del cur[plugin_name.strip().lower()]
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(cur, f, indent=2)
        except Exception:
            pass


def auto_activate_output(organizer) -> None:
    if not organizer:
        return
    try:
        organizer.refresh()
        ml = organizer.modList()
        ml.setActive(OUTPUT_MOD_NAME, True)
        pl = organizer.pluginList()
        for esp in ("RobCo_AutoSubLists.esp", "RobCo_OverrideShield.esp", "RobCo_AttachmentTemplates.esp"):
            if esp in pl.pluginNames():
                pl.setState(esp, 2)
    except Exception:
        pass


def read_active_mo2_mods(profile_dir: str) -> List[str]:
    modlist_path = os.path.join(profile_dir, "modlist.txt")
    if not os.path.isfile(modlist_path):
        return []
    enabled = []
    with open(modlist_path, "r", encoding="utf-8", errors="ignore") as f:
        for raw in f:
            line = raw.strip()
            if line.startswith("+"):
                enabled.append(line[1:].strip())
    enabled.reverse()
    return enabled


def read_active_plugins(profile_dir: str) -> Set[str]:
    active = {"fallout4.esm"}
    plugins_path = os.path.join(profile_dir, "plugins.txt")
    if not os.path.isfile(plugins_path):
        return active
    with open(plugins_path, "r", encoding="utf-8", errors="ignore") as f:
        for raw in f:
            line = raw.strip()
            if line.startswith("*"):
                active.add(line[1:].strip().lower())
    return active


def export_active_robco_inis_csv(parent_widget) -> None:
    org = getattr(getattr(parent_widget, "_wizard", parent_widget), "organizer", None)
    if not org:
        return
    mods_dir = org.modsPath()
    default_csv = os.path.join(mods_dir, OUTPUT_MOD_NAME, "Active_RobCo_INIs_Audit.csv")
    os.makedirs(os.path.dirname(default_csv), exist_ok=True)
    path, _ = QFileDialog.getSaveFileName(parent_widget, "Export Active RobCo INIs to CSV", default_csv, "CSV Files (*.csv)")
    if not path:
        return
    rows = []
    for mod_name in org.modList().allModsByProfilePriority():
        ll_dir = os.path.join(mods_dir, mod_name, "F4SE", "Plugins", "RobCo_Patcher", "leveledList")
        if not os.path.isdir(ll_dir):
            continue
        for fn in sorted(os.listdir(ll_dir)):
            if not fn.lower().endswith(".ini"):
                continue
            with open(os.path.join(ll_dir, fn), "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    s = line.strip()
                    if s and not s.startswith(";"):
                        rows.append([mod_name, fn, s])
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Mod Folder", "INI File", "Rule"])
        w.writerows(rows)
    QMessageBox.information(parent_widget, "CSV Exported", f"Exported {len(rows)} active RobCo rules to:\n{path}")


class WizardSplashDialog:
    """Lightweight frameless progress splash shown while scanning plugins and INIs."""
    def __init__(self, parent=None, title="RobCo Leveled List Wizard", message="Initializing..."):
        try:
            from PyQt6.QtCore import Qt
            from PyQt6.QtWidgets import QApplication, QDialog, QLabel, QProgressBar, QVBoxLayout
            flags = Qt.WindowType.SplashScreen | Qt.WindowType.WindowStaysOnTopHint
        except ImportError:
            from PyQt5.QtCore import Qt
            from PyQt5.QtWidgets import QApplication, QDialog, QLabel, QProgressBar, QVBoxLayout
            flags = Qt.SplashScreen | Qt.WindowStaysOnTopHint

        self._app = QApplication.instance()
        self._dlg = QDialog(parent, flags)
        self._dlg.setFixedSize(460, 125)
        self._dlg.setStyleSheet("QDialog { background-color: #161b18; border: 2px solid #39ff14; border-radius: 6px; } QLabel { color: #e0ffe0; } QProgressBar { border: 1px solid #39ff14; border-radius: 3px; text-align: center; color: #ffffff; background: #0d110f; } QProgressBar::chunk { background-color: #2ecc71; }")
        lay = QVBoxLayout(self._dlg)
        lbl_t = QLabel(f"<b>{title}</b>")
        lbl_t.setStyleSheet("color: #39ff14; font-size: 13px;")
        self._lbl = QLabel(message)
        self._bar = QProgressBar()
        self._bar.setRange(0, 0)
        lay.addWidget(lbl_t); lay.addWidget(self._lbl); lay.addWidget(self._bar)
        self._dlg.show()
        if self._app: self._app.processEvents()

    def update(self, message: str, current: int = None, total: int = None):
        self._lbl.setText(message)
        if current is not None and total and total > 0:
            self._bar.setRange(0, total)
            self._bar.setValue(min(current, total))
        if self._app: self._app.processEvents()

    def close(self):
        self._dlg.close()
        self._dlg.deleteLater()


def purge_wizard_output(organizer) -> None:
    """Remove generated RobCo INIs and RobCo_AutoSubLists.esp and clear parser caches."""
    if not organizer:
        return
    out_root = os.path.join(organizer.modsPath(), OUTPUT_MOD_NAME)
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
    from .robco_parser import _PARSE_CACHE, _SCANNED_AMMO_MASTERS
    _PARSE_CACHE.clear()
    _SCANNED_AMMO_MASTERS.clear()
    auto_activate_output(organizer)
