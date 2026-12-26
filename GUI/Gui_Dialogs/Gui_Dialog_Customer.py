#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Gui_Dialog_Customer.py — диалог ввода Заказчика / Проекта.
"""

from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QFormLayout
from PyQt6.QtGui import QFont

from Utils.Utils_Locale import tr


class CustomerDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("cust_dialog_title"))
        self.setMinimumWidth(460)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        header = QLabel(tr("cust_dialog_header"))
        header.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        layout.addWidget(header)

        hint = QLabel(tr("cust_dialog_hint"))
        hint.setStyleSheet("color: #888;")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        form = QFormLayout()
        form.setSpacing(10)

        self.customer_edit = QLineEdit()
        form.addRow(tr("cust_label_customer"), self.customer_edit)

        self.project_edit = QLineEdit()
        form.addRow(tr("cust_label_project"), self.project_edit)

        layout.addLayout(form)
        layout.addStretch(1)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)

        cancel_btn = QPushButton(tr("cancel"))
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        self.ok_btn = QPushButton(tr("cust_continue"))
        self.ok_btn.setAutoDefault(False)
        self.ok_btn.clicked.connect(self.accept)
        btn_row.addWidget(self.ok_btn)

        layout.addLayout(btn_row)

        self.customer_edit.textChanged.connect(self._validate)
        self.project_edit.textChanged.connect(self._validate)
        self._validate()

        self.customer_edit.setFocus()

    # --------------------------------------------------------------------------
    # ВАЛИДАЦИЯ
    # --------------------------------------------------------------------------

    def _validate(self):
        ok = bool(self.customer_edit.text().strip()) and bool(self.project_edit.text().strip())
        self.ok_btn.setEnabled(ok)

    def values(self):
        return (
            self.customer_edit.text().strip(),
            self.project_edit.text().strip(),
        )