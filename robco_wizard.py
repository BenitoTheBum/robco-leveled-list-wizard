import os
import mobase

try:
    from PyQt6.QtWidgets import QMessageBox
except ImportError:
    from PyQt5.QtWidgets import QMessageBox

from .robco_utils import IGNORE_FILE, load_json_set, load_wizard_prefs, exec_dialog
from .wizard_pages import RobCoFomodWizard


class RobCoLeveledListWizard(mobase.IPluginTool):
    def __init__(self):
        super().__init__()
        self._organizer = None
        self._parent = None

    def init(self, organizer: mobase.IOrganizer) -> bool:
        self._organizer = organizer
        return True

    def name(self) -> str:
        return "RobCo Leveled List Wizard"

    def author(self) -> str:
        return "RobCo Wizard"

    def description(self) -> str:
        return "Automated & manual RobCo Patcher leveled list generator with Pool Matrix routing."

    def version(self) -> mobase.VersionInfo:
        return mobase.VersionInfo(0, 2, 0, mobase.ReleaseType.BETA)

    def isActive(self) -> bool:
        return self._organizer.pluginList().state("Fallout4.esm") == mobase.PluginState.ACTIVE

    def settings(self) -> list:
        return []

    def displayName(self) -> str:
        return "RobCo Leveled List Wizard"

    def tooltip(self) -> str:
        return "Open RobCo Leveled List Wizard"

    def icon(self):
        from PyQt6.QtGui import QIcon
        return QIcon()

    def setParentWidget(self, widget) -> None:
        self._parent = widget

    def display(self) -> None:
        dlg = RobCoFomodWizard(
            self._organizer,
            parent=self._parent,
            settings=load_wizard_prefs(),
            ignored_mods=load_json_set(IGNORE_FILE),
        )
        exec_dialog(dlg)

RobCoWizardDialog = RobCoFomodWizard


def createPlugin():
    return RobCoLeveledListWizard()
