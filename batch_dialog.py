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
