#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Utils_Archive.py — чтение файлов из вложенных архивов (в памяти).
"""

import io
import os
import tarfile
import zipfile


# ==============================================================================
# ОПРЕДЕЛЕНИЕ ТИПА
# ==============================================================================

def is_zip(path):
    return str(path).lower().endswith(".zip")


def is_tar(path):
    p = str(path).lower()
    return p.endswith((".tar", ".tar.gz", ".tgz"))


def is_archive(path):
    return is_zip(path) or is_tar(path)


# ==============================================================================
# ДЕКОДИРОВАНИЕ
# ==============================================================================

def _decode_bytes(raw):
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16", errors="ignore")
    if b"\x00" in raw[:200]:
        try:
            return raw.decode("utf-16", errors="ignore")
        except Exception:
            pass
    return raw.decode("utf-8", errors="ignore")


# ==============================================================================
# РЕКУРСИВНЫЙ ПОИСК ФАЙЛОВ ПО ИМЕНИ
# ==============================================================================

def extract_named_files(archive_path, names):
    """
    Ищет в архиве (включая вложенные архивы) файлы с именами из names.
    Возвращает {basename_lower: text}. Первое найденное значение сохраняется.
    """
    wanted = {str(n).lower() for n in names}
    result = {}

    if not archive_path or not os.path.exists(archive_path):
        return result

    try:
        if is_zip(archive_path):
            with open(archive_path, "rb") as f:
                data = f.read()
            _scan_zip_bytes(data, wanted, result)
        elif is_tar(archive_path):
            _scan_tar_path(archive_path, wanted, result)
    except Exception:
        pass

    return result


def _scan_zip_bytes(data, wanted, result):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                base = os.path.basename(info.filename).lower()
                if base in wanted and base not in result:
                    try:
                        with zf.open(info) as f:
                            result[base] = _decode_bytes(f.read())
                    except Exception:
                        pass
                    continue

                lower_name = info.filename.lower()
                if lower_name.endswith((".zip", ".tar", ".tar.gz", ".tgz")):
                    try:
                        nested = zf.read(info)
                    except Exception:
                        continue
                    if lower_name.endswith(".zip"):
                        _scan_zip_bytes(nested, wanted, result)
                    else:
                        _scan_tar_bytes(nested, wanted, result)
    except Exception:
        pass


def _scan_tar_bytes(data, wanted, result):
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as tf:
            for member in tf.getmembers():
                if not member.isfile():
                    continue
                base = os.path.basename(member.name).lower()
                if base in wanted and base not in result:
                    try:
                        f = tf.extractfile(member)
                        if f is not None:
                            result[base] = _decode_bytes(f.read())
                    except Exception:
                        pass
                    continue

                lower_name = member.name.lower()
                if lower_name.endswith((".zip", ".tar", ".tar.gz", ".tgz")):
                    try:
                        f = tf.extractfile(member)
                        if f is None:
                            continue
                        nested = f.read()
                    except Exception:
                        continue
                    if lower_name.endswith(".zip"):
                        _scan_zip_bytes(nested, wanted, result)
                    else:
                        _scan_tar_bytes(nested, wanted, result)
    except Exception:
        pass


def _scan_tar_path(path, wanted, result):
    try:
        with tarfile.open(path, mode="r:*") as tf:
            for member in tf.getmembers():
                if not member.isfile():
                    continue
                base = os.path.basename(member.name).lower()
                if base in wanted and base not in result:
                    try:
                        f = tf.extractfile(member)
                        if f is not None:
                            result[base] = _decode_bytes(f.read())
                    except Exception:
                        pass
                    continue

                lower_name = member.name.lower()
                if lower_name.endswith((".zip", ".tar", ".tar.gz", ".tgz")):
                    try:
                        f = tf.extractfile(member)
                        if f is None:
                            continue
                        nested = f.read()
                    except Exception:
                        continue
                    if lower_name.endswith(".zip"):
                        _scan_zip_bytes(nested, wanted, result)
                    else:
                        _scan_tar_bytes(nested, wanted, result)
    except Exception:
        pass


# ==============================================================================
# ПАПКА С АРХИВАМИ DATACOLLECT
# ==============================================================================

def find_datacollect_archives(folder_path):
    """
    Рекурсивно ищет в папке архивы Datacollect*.zip (включая вложенные папки).
    Возвращает отсортированный список путей.
    """
    found = []
    if not folder_path or not os.path.isdir(folder_path):
        return found

    try:
        for root, _dirs, files in os.walk(folder_path):
            for name in files:
                low = name.lower()
                if low.startswith("datacollect") and low.endswith(".zip"):
                    found.append(os.path.join(root, name))
    except Exception:
        pass

    return sorted(found)