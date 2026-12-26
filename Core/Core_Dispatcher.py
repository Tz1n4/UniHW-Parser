#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Core_Dispatcher.py — диспетчер парсеров.

Читает файл лога (или архив), определяет версию (через Core_System_Info),
выбирает парсер по вендору/версии из Core_Aggregator и запускает разбор.
"""

import os

from Core.Core_Aggregator import parse_system_info, PARSERS
from Utils.Utils_Archive import is_archive, extract_named_files


class HuaweiStorageParser:
    """Диспетчер парсеров Huawei (СХД и серверы)."""

    def __init__(self):
        self.version = "Unknown"
        self.vendor = "huawei"
        self.sys_info = {}

    # --------------------------------------------------------------------------
    # ОБЩИЙ ВХОД
    # --------------------------------------------------------------------------

    def parse_file(self, file_path, progress_callback=None):
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Log file not found: {file_path}")

        if is_archive(file_path):
            return self.parse_archive(file_path, progress_callback=progress_callback)

        if progress_callback:
            progress_callback("Reading file...", 5)

        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()

        return self.parse_content(content, progress_callback=progress_callback)

    # --------------------------------------------------------------------------
    # АРХИВ (СЕРВЕР)
    # --------------------------------------------------------------------------

    def parse_archive(self, archive_path, progress_callback=None):
        if progress_callback:
            progress_callback("Reading archive...", 5)

        files = extract_named_files(archive_path, {"fruinfo.txt", "server_config.txt"})
        fru = files.get("fruinfo.txt", "")
        cfg = files.get("server_config.txt", "")

        if not fru and not cfg:
            raise ValueError("В архиве не найдены fruinfo.txt / server_config.txt")

        return self.parse_server_texts(fru, cfg, progress_callback=progress_callback)

    # --------------------------------------------------------------------------
    # ДВА ФАЙЛА (СЕРВЕР)
    # --------------------------------------------------------------------------

    def parse_server_files(self, fru_path, config_path, progress_callback=None):
        if not os.path.exists(fru_path):
            raise FileNotFoundError(f"File not found: {fru_path}")
        if not os.path.exists(config_path):
            raise FileNotFoundError(f"File not found: {config_path}")

        if progress_callback:
            progress_callback("Reading files...", 5)

        with open(fru_path, "r", encoding="utf-8", errors="ignore") as f:
            fru = f.read()
        with open(config_path, "r", encoding="utf-8", errors="ignore") as f:
            cfg = f.read()

        return self.parse_server_texts(fru, cfg, progress_callback=progress_callback)

    def parse_server_texts(self, fru_text, cfg_text, progress_callback=None):
        if progress_callback:
            progress_callback("Parsing system info...", 10)

        self.sys_info = parse_system_info(fru_text)
        if self.sys_info.get("version") in ("Unknown", "N/A", ""):
            self.sys_info["version"] = "Srv_V5"
            self.sys_info["vendor"] = "huawei"

        self.version = self.sys_info.get("version", "Srv_V5")
        self.vendor = self.sys_info.get("vendor", "huawei")

        vendor_parsers = PARSERS.get(self.vendor)
        if not vendor_parsers:
            raise ValueError(f"Unsupported vendor: '{self.vendor}'")

        parser_cls = vendor_parsers.get(self.version)
        if not parser_cls:
            raise ValueError(
                f"Unsupported system version: '{self.version}' for vendor '{self.vendor}'. "
                f"Supported: {list(vendor_parsers.keys())}"
            )

        content = {"fru": fru_text, "config": cfg_text}
        parser = parser_cls(content, self.sys_info)
        components = parser.parse_all(progress_callback=progress_callback)
        return self.sys_info, components

    # --------------------------------------------------------------------------
    # ОБЫЧНЫЙ ТЕКСТ (СХД)
    # --------------------------------------------------------------------------

    def parse_content(self, content, progress_callback=None):
        if progress_callback:
            progress_callback("Parsing system info...", 10)

        self.sys_info = parse_system_info(content)
        self.version = self.sys_info.get("version", "Unknown")
        self.vendor = self.sys_info.get("vendor", "huawei")

        vendor_parsers = PARSERS.get(self.vendor)
        if not vendor_parsers:
            raise ValueError(f"Unsupported vendor: '{self.vendor}'")

        if self.version not in vendor_parsers:
            raise ValueError(
                f"Unsupported system version: '{self.version}' for vendor '{self.vendor}'. "
                f"Supported: {list(vendor_parsers.keys())}"
            )

        parser_cls = vendor_parsers[self.version]
        parser = parser_cls(content, self.sys_info)
        components = parser.parse_all(progress_callback=progress_callback)

        return self.sys_info, components