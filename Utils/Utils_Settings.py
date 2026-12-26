#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Utils_Settings.py — работа с файлом Settings.ini по секциям (без QSettings).
"""

import os

_SETTINGS_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "Settings.ini"
)

_DEFAULT_SECTIONS = ["General", "Parse_Mode", "CRM2", "Logs", "Window"]


# ---------------------------------------------------------------------------
# ВНУТРЕННИЕ ХЕЛПЕРЫ
# ---------------------------------------------------------------------------

def _ensure_file():
    if not os.path.exists(_SETTINGS_PATH):
        try:
            with open(_SETTINGS_PATH, "w", encoding="utf-8") as f:
                for sec in _DEFAULT_SECTIONS:
                    f.write(f"[{sec}]\n\n")
        except Exception:
            pass


def _read_lines():
    try:
        if os.path.exists(_SETTINGS_PATH):
            with open(_SETTINGS_PATH, "r", encoding="utf-8") as f:
                return f.readlines()
    except Exception:
        pass
    return []


def _write_lines(lines):
    try:
        with open(_SETTINGS_PATH, "w", encoding="utf-8") as f:
            f.writelines(lines)
    except Exception as e:
        print(f"Failed to write Settings.ini: {e}")


def _read_str(key, default="", section=None):
    try:
        if os.path.exists(_SETTINGS_PATH):
            with open(_SETTINGS_PATH, "r", encoding="utf-8") as f:
                lines = f.readlines()

            cur_sec = None
            for line in lines:
                s = line.strip()
                if s.startswith("[") and s.endswith("]"):
                    cur_sec = s[1:-1].strip()
                    continue
                if s.startswith(f"{key}="):
                    if section is None or (cur_sec or "").lower() == section.lower():
                        return s.split("=", 1)[1].strip()
    except Exception:
        pass
    return default


def _write_str(key, value, section="General"):
    try:
        _ensure_file()
        lines = _read_lines()

        sec_idx = None
        for i, line in enumerate(lines):
            if line.strip().lower() == f"[{section.lower()}]":
                sec_idx = i
                break

        if sec_idx is None:
            if lines and not lines[-1].endswith("\n"):
                lines[-1] += "\n"
            if lines and lines[-1].strip() != "":
                lines.append("\n")
            lines.append(f"[{section}]\n")
            lines.append(f"{key}={value}\n")
            _write_lines(lines)
            return

        end_idx = len(lines)
        for j in range(sec_idx + 1, len(lines)):
            if lines[j].strip().startswith("["):
                end_idx = j
                break

        replaced = False
        for j in range(sec_idx + 1, end_idx):
            if lines[j].strip().startswith(f"{key}="):
                lines[j] = f"{key}={value}\n"
                replaced = True
                break

        if not replaced:
            insert_at = end_idx
            while insert_at > sec_idx + 1 and lines[insert_at - 1].strip() == "":
                insert_at -= 1
            lines.insert(insert_at, f"{key}={value}\n")

        _write_lines(lines)
    except Exception as e:
        print(f"Failed to write {key} to ini: {e}")


def _read_bool(key, default=False, section=None):
    val = _read_str(key, "", section=section).lower()
    if val in ("true", "1", "yes"):
        return True
    if val in ("false", "0", "no"):
        return False
    return default


def _write_bool(key, value, section="General"):
    _write_str(key, "true" if value else "false", section=section)


def _read_int(key, default=0, section=None):
    val = _read_str(key, "", section=section)
    try:
        return int(val)
    except Exception:
        return default


def _write_int(key, value, section="General"):
    _write_str(key, str(value), section=section)


# ---------------------------------------------------------------------------
# ОБЩИЙ ДОСТУП (секционно)
# ---------------------------------------------------------------------------

_SECTION_MAP = {
    "detailed_components": "General",
    "start_mode":          "General",
    "active_tab":          "General",
    "default_folder":      "General",
    "export_folder":       "General",
    "always_ask_export":   "General",
    "auto_open":           "General",
    "auto_open_details":   "General",
    "include_synthetic":   "General",
    "ask_customer":        "General",
    "clear_console":       "General",
    "clear_table":         "General",
    "verbose_logging":     "General",
    "language":            "General",

    "mode":                "Parse_Mode",
    "last_file":           "Parse_Mode",
    "last_folder":         "Parse_Mode",

    "crm_enabled":         "CRM2",
    "crm_token":           "CRM2",

    "log_cleanup_enabled": "Logs",
    "log_cleanup_days":    "Logs",

    "width":               "Window",
    "height":              "Window",
    "x":                   "Window",
    "y":                   "Window",
}


def get(key, default=""):
    sec = _SECTION_MAP.get(key)
    val = _read_str(key, None, section=sec)
    if val is None:
        val = _read_str(key, None, section=None)
    return default if val is None else val


def set(key, value):
    sec = _SECTION_MAP.get(key, "General")
    if isinstance(value, bool):
        _write_bool(key, value, section=sec)
    elif isinstance(value, int):
        _write_int(key, value, section=sec)
    else:
        _write_str(key, "" if value is None else str(value), section=sec)


def get_int(key, default=0):
    return _read_int(key, default, section=_SECTION_MAP.get(key))


def get_bool(key, default=False):
    return _read_bool(key, default, section=_SECTION_MAP.get(key))


# ---------------------------------------------------------------------------
# РЕЖИМ РАБОТЫ
# ---------------------------------------------------------------------------

def read_mode(settings=None):
    val = _read_str("mode", "", section="Parse_Mode").strip().lower()

    if val in ("0", "single"):
        return 0
    if val in ("1", "batch"):
        return 1
    if val in ("2", "server_archive", "archive"):
        return 2
    if val in ("3", "server_archive_folder", "archive_folder"):
        return 3

    return -1


def write_mode(settings=None, mode=0):
    try:
        v = int(mode)
    except Exception:
        v = 0
    v = max(0, min(3, v))
    _write_str("mode", str(v), section="Parse_Mode")


# ---------------------------------------------------------------------------
# ДЕТАЛЬНЫЕ КОМПОНЕНТЫ
# ---------------------------------------------------------------------------

def read_components():
    val = _read_str("detailed_components", "", section="General")
    if val:
        val = val.replace('"', '').replace("'", "")
        return [item.strip() for item in val.split(",") if item.strip()]
    return ["Controller", "Disk", "Power Supply", "BBU", "Fan",
            "I/O Module", "Expansion Board", "SFP Module", "Enclosure"]


def write_components(components):
    _write_str("detailed_components", ",".join(components), section="General")


# ---------------------------------------------------------------------------
# CRM2
# ---------------------------------------------------------------------------

def read_crm_enabled():
    return _read_bool("crm_enabled", False, section="CRM2")


def write_crm_enabled(value):
    _write_bool("crm_enabled", value, section="CRM2")


def read_crm_token():
    return _read_str("crm_token", "", section="CRM2")


def write_crm_token(value):
    _write_str("crm_token", value, section="CRM2")


# ---------------------------------------------------------------------------
# ЛОГИ
# ---------------------------------------------------------------------------

def read_log_cleanup_enabled():
    return _read_bool("log_cleanup_enabled", False, section="Logs")


def write_log_cleanup_enabled(value):
    _write_bool("log_cleanup_enabled", value, section="Logs")


def read_log_cleanup_days():
    val = _read_int("log_cleanup_days", 0, section="Logs")
    return max(0, val)


def write_log_cleanup_days(value):
    try:
        v = int(value)
        if v < 0:
            v = 0
    except Exception:
        v = 0
    _write_int("log_cleanup_days", v, section="Logs")