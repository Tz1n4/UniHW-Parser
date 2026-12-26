#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GUI_Dialog_Reference.py — окно «Справочная информация».
Слева список документов, справа содержимое.
"""

import os

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QListWidget, QStackedWidget,
    QTextEdit, QPushButton, QWidget,
)
from PyQt6.QtGui import QFont

from Utils.Utils_Locale import tr


class ReferenceDialog(QDialog):
    """Окно «Справочная информация» (README / USER_GUIDE / CHANGELOG)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("ref_title"))
        self.setMinimumSize(1000, 680)

        self._docs = [
            (tr("ref_tab_readme"), "README.txt"),
            (tr("ref_tab_userguide"), "USER_GUIDE.txt"),
            (tr("ref_tab_changelog"), "CHANGELOG.txt"),
        ]

        self._build_ui()
        self._load_docs()

    # --------------------------------------------------------------------------
    # UI
    # --------------------------------------------------------------------------

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(10)

        body = QHBoxLayout()
        body.setSpacing(12)

        self.nav_list = QListWidget()
        self.nav_list.setFixedWidth(220)
        self.nav_list.setStyleSheet("""
            QListWidget {
                background-color: #1e1e1e;
                color: #d4d4d4;
                border: 1px solid #3c3c3c;
                border-radius: 3px;
                outline: none;
            }
            QListWidget::item { padding: 8px 10px; }
            QListWidget::item:selected {
                background-color: #2d2d2d;
                color: #2196F3;
                font-weight: bold;
            }
            QListWidget::item:hover { background-color: #2a2a2a; }
        """)
        for title, _ in self._docs:
            self.nav_list.addItem(title)

        body.addWidget(self.nav_list)

        self.stack = QStackedWidget()
        self._texts = []

        for _title, _fname in self._docs:
            edit = QTextEdit()
            edit.setReadOnly(True)
            edit.setFont(QFont("Consolas", 10))
            edit.setStyleSheet("""
                QTextEdit {
                    background-color: #1e1e1e;
                    color: #d4d4d4;
                    border: 1px solid #3c3c3c;
                    border-radius: 3px;
                    padding: 8px;
                }
            """)
            self._texts.append(edit)
            self.stack.addWidget(edit)

        body.addWidget(self.stack, 1)
        root.addLayout(body, 1)

        self.nav_list.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.nav_list.setCurrentRow(0)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)

        close_btn = QPushButton(tr("close"))
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: #2d2d2d; color: #d4d4d4;
                border: 1px solid #555555; border-radius: 5px;
                padding: 8px 15px;
            }
            QPushButton:hover { background-color: #3d3d3d; }
        """)
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)

        root.addLayout(btn_row)

    # --------------------------------------------------------------------------
    # ЗАГРУЗКА ДОКУМЕНТОВ
    # --------------------------------------------------------------------------

    def _docs_dir(self) -> str:
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        return os.path.join(project_root, "Docs")

    def _load_docs(self):
        docs_dir = self._docs_dir()

        for idx, (_title, fname) in enumerate(self._docs):
            path = os.path.join(docs_dir, fname)
            edit = self._texts[idx]

            try:
                if os.path.exists(path):
                    with open(path, "r", encoding="utf-8", errors="ignore") as f:
                        edit.setPlainText(f.read())
                else:
                    edit.setPlainText(tr("ref_file_missing") + f"\n{path}")
            except Exception as e:
                edit.setPlainText(f"{tr('ref_file_missing')}\n{path}\n\n{e}")