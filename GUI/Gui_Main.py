#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GUI_Main.py — запуск GUI-приложения.
"""

import os
import sys

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_SCRIPT_DIR)

if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from PyQt6.QtWidgets import QApplication

from GUI.GUI_App import HuaHWTrackerGUI
from Utils.Utils_Locale import set_language, DEFAULT_LANGUAGE
import Utils.Utils_Settings as S


def gui_main():
    """Запускает GUI. Возвращает код выхода QApplication."""
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    lang = DEFAULT_LANGUAGE
    try:
        lang = S.get("language", DEFAULT_LANGUAGE)
    except Exception:
        pass

    set_language(lang)

    window = HuaHWTrackerGUI()
    window.show()

    app.aboutToQuit.connect(window.save_settings_on_quit)
    return app.exec()


if __name__ == "__main__":
    sys.exit(gui_main())