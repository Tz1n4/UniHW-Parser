#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Core_System_Info.py — разбор шапки лога и определение версии системы.
"""

import re


# ==============================================================================
# 1. БАЗОВЫЙ ПАРСИНГ ПОЛЕЙ ШАПКИ
# ==============================================================================

def parse_system_info(content):
    """
    Извлекает поля System Name, Serial, Model, Version из содержимого лога.
    Возвращает dict с ключами: vendor, name, serial, model, version, location, fw.
    """
    vendor = detect_vendor(content)

    if vendor == "huawei":
        if _is_huawei_server(content):
            return _parse_huawei_server_system_info(content)
        return _parse_huawei_system_info(content)

    return {
        "vendor":   vendor or "unknown",
        "name":     "N/A",
        "serial":   "N/A",
        "model":    "N/A",
        "location": "N/A",
        "fw":       "",
        "version":  "Unknown",
    }


def _parse_huawei_system_info(content):
    """Разбор шапки лога Huawei (СХД)."""
    m = re.search(r'System Name:\s*(.+)', content)
    name = m.group(1).strip() if m else "N/A"

    m = re.search(r'Product Serial Number:\s*(.+)', content)
    serial = m.group(1).strip() if m else "N/A"

    m = re.search(r'Product Model:\s*(.+)', content)
    model = m.group(1).strip() if m else "N/A"

    m = re.search(r'Product Version:\s*(.+)', content)
    fw = m.group(1).strip() if m else ""

    m = re.search(r'System Location:\s*(.+)', content)
    location = m.group(1).strip() if m else "N/A"

    version = detect_version(model=model, fw=fw, content=content)

    return {
        "vendor":   "huawei",
        "name":     name,
        "serial":   serial,
        "model":    model,
        "location": location,
        "fw":       fw,
        "version":  version,
    }


def _is_huawei_server(content):
    if not content:
        return False
    markers = (
        "FRU Device Description",
        "Product Name          : 2288H",
        "Product Serial Number :",
        "iBMC",
    )
    return any(m in content for m in markers)


def _parse_huawei_server_system_info(content):
    """Разбор шапки лога Huawei xFusion (сервер)."""
    m = re.search(r'Extend label\s*:\s*Description=(.+)', content)
    name = m.group(1).strip() if m else ""

    if name:
        name = re.split(r'\n\s*(?:IssueNumber|CLEICode|BOM|Model)=', name, maxsplit=1)[0].strip()
    else:
        m = re.search(r'Product Name\s*:\s*(.+)', content)
        name = m.group(1).strip() if m else "N/A"

    m = re.search(r'Product Serial Number\s*:\s*(\S+)', content)
    serial = m.group(1).strip() if m else "N/A"

    m = re.search(r'Model=([^\s,]+)', content)
    model = m.group(1).strip() if m else name

    m = re.search(r'Product FRU File ID\s*:\s*(\S+)', content)
    fw = m.group(1).strip() if m else ""

    return {
        "vendor":   "huawei",
        "name":     name,
        "serial":   serial,
        "model":    model,
        "location": "N/A",
        "fw":       fw,
        "version":  "Srv_V5",
    }


# ==============================================================================
# 2. ОПРЕДЕЛЕНИЕ ВЕНДОРА
# ==============================================================================

def detect_vendor(content):
    """
    Определяет вендора по маркерам в тексте лога.
    Поддерживается Huawei (СХД и серверы xFusion).
    """
    if not content:
        return "unknown"

    if _is_huawei_server(content):
        return "huawei"

    markers_huawei = (
        "OceanStor", "Dorado", "Product Model:", "Product Serial Number:",
        "Control Board(", "Controller ID:"
    )
    for marker in markers_huawei:
        if marker in content:
            return "huawei"

    return "unknown"


# ==============================================================================
# 3. ОПРЕДЕЛЕНИЕ ВЕРСИИ СИСТЕМЫ (Huawei СХД)
# ==============================================================================

def detect_version(model, fw, content):
    if model and model != "N/A":
        m = re.search(r'\bV(\d)\b', model)
        if m:
            return f"V{m.group(1)}"

    if fw:
        m = re.match(r'^V(\d)', fw.strip())
        if m:
            return f"V{m.group(1)}"

    if "Control Board(" in content:
        return "V6"

    if (
        "Enclosure Info" in content
        and "Electronic Label" in content
        and "Controller ID:" in content
    ):
        return "V5"

    if "Controller ID:" in content and "sfp info:" in content:
        return "V3"
    if "Controller ID:" in content:
        return "V5"

    return "Unknown"