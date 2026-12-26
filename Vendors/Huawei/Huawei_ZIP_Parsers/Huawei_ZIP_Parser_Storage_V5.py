#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Parser_V5.py — парсер логов Huawei Storage V5.

Поддерживает два подтипа V5 через единый механизм изоляции секций:
1. "Плоский" V5 (OceanStor 2600 V5) — секции верхнего уровня.
2. "Вложенный" V5 (OceanStor 5110 / 5500 V5) — секции внутри Controller N.
"""

import re

from Utils.Utils_Regex_Helpers import (
    extract_label_fields,
    extract_bom_from_serial,
    make_name_from_label,
    make_bom_from_label_or_serial,
)
from Utils.Utils_Constants import TEXT_NO_DESCRIPTION


class V5Parser:
    """Парсер логов Huawei Storage V5 (OceanStor 2600 / 5110 / 5500 / ...)."""

    def __init__(self, content, sys_info):
        self.content = content
        self.sys_info = sys_info

    # --------------------------------------------------------------------------
    # ВСПОМОГАТЕЛЬНЫЙ МЕТОД ИЗОЛЯЦИИ СЕКЦИЙ
    # --------------------------------------------------------------------------

    def _extract_sections(self, *section_names: str) -> str:
        """
        Извлекает и объединяет содержимое всех секций с указанными заголовками
        (вида 'Section Name------'). Исключает пересечения между разными типами
        оборудования вне зависимости от того, плоский лог или вложенный.
        """
        names_alt = "|".join(re.escape(name) for name in section_names)
        pattern = (
            rf'(?:^|\n)\s*(?:{names_alt})\s*-{{5,}}\s*\n'
            rf'(.*?)'
            rf'(?=\n\s*[A-Za-z0-9_()][A-Za-z0-9_ ()/.-]*-{{5,}}|\n#{{5,}}|\Z)'
        )
        matches = re.findall(pattern, self.content, re.DOTALL)
        return "\n".join(matches)

    # --------------------------------------------------------------------------
    # ДИСПЕТЧЕР
    # --------------------------------------------------------------------------

    def parse_all(self, progress_callback=None):
        """Запускает все парсеры и возвращает общий список компонентов."""

        def _notify(text, percent):
            if progress_callback:
                progress_callback(text, percent)

        components = []

        _notify("Parsing enclosures...", 15)
        components.extend(self.parse_enclosures())

        _notify("Parsing controllers...", 25)
        components.extend(self.parse_controllers())

        _notify("Parsing disks...", 40)
        components.extend(self.parse_disks())

        _notify("Parsing power supplies...", 50)
        components.extend(self.parse_power())

        _notify("Parsing fans...", 60)
        components.extend(self.parse_fan())

        _notify("Parsing BBUs...", 70)
        components.extend(self.parse_bbu())

        _notify("Parsing I/O modules...", 80)
        components.extend(self.parse_iom())

        _notify("Parsing expander boards...", 85)
        components.extend(self.parse_expander())

        _notify("Parsing SFPs...", 95)
        components.extend(self.parse_sfp())

        return components

    # --------------------------------------------------------------------------
    # 1. ENCLOSURES
    # --------------------------------------------------------------------------

    def parse_enclosures(self):
        """Парсит Enclosure Info (V5)."""
        components = []
        seen_ids = set()

        section_text = self._extract_sections("Enclosure Info", "ENCLOSURE")
        if not section_text:
            section_text = self.content

        pattern = (
            r'Enclosure ID:\s*((?:CTE|DAE|DSW)\d+)\s*\n'
            r'(.*?)'
            r'(?=\n\s*Enclosure ID:|\Z)'
        )

        for m in re.finditer(pattern, section_text, re.DOTALL):
            enc_id = m.group(1)
            if enc_id in seen_ids:
                continue
            seen_ids.add(enc_id)

            block = m.group(2)

            lbl = {"description": "N/A", "barcode": "N/A", "item": "N/A"}
            elabel_m = re.search(r'Electronic Label:\s*(.*)', block, re.DOTALL)
            if elabel_m:
                lbl = extract_label_fields(elabel_m.group(1))

            sn_m = re.search(r'\bSN:\s*(\S+)', block)
            sn = sn_m.group(1).strip() if sn_m else None

            bom = make_bom_from_label_or_serial(lbl, serial=sn)
            name = make_name_from_label(lbl, fallback_text=TEXT_NO_DESCRIPTION)
            comp_type = "Data Switch" if enc_id.startswith("DSW") else "Enclosure"

            components.append({
                "id":   enc_id,
                "name": name,
                "type": comp_type,
                "bom":  bom,
            })

        return components

    # --------------------------------------------------------------------------
    # 2. CONTROLLERS
    # --------------------------------------------------------------------------

    # --------------------------------------------------------------------------
    # 2. CONTROLLERS
    # --------------------------------------------------------------------------

    def parse_controllers(self):
        """Парсит контроллеры (0A, 0B, 0C, 0D)."""
        components = []
        seen_ids = set()

        section_text = self._extract_sections("Control Board Info")
        if not section_text:
            section_text = self.content

        pattern = (
            r'Controller(?:\s+ID)?:\s*(\d+[A-Z])\s*\n'
            r'(.*?)'
            r'(?=\n\s*Controller(?:\s+ID)?:|\Z)'
        )

        for m in re.finditer(pattern, section_text, re.DOTALL):
            ctrl_id = m.group(1)
            if ctrl_id in seen_ids:
                continue
            seen_ids.add(ctrl_id)

            block = m.group(2)

            if "Electronic Label:" not in block and "CPU:" not in block:
                continue

            lbl = {"description": "N/A", "barcode": "N/A", "item": "N/A"}
            elabel_m = re.search(r'Electronic Label:\s*(.*)', block, re.DOTALL)
            if elabel_m:
                lbl = extract_label_fields(elabel_m.group(1))

            if lbl["item"] == "N/A" and lbl["barcode"] == "N/A":
                continue

            name = make_name_from_label(lbl, fallback_text=TEXT_NO_DESCRIPTION)

            components.append({
                "id":   ctrl_id,
                "name": name,
                "type": "Controller",
                "bom":  lbl["item"],
            })

        return components


    # --------------------------------------------------------------------------
    # 3. DISKS (таблица "#### Disk Info ####" + Member Disk Info)
    # --------------------------------------------------------------------------

    def parse_disks(self):
        """Парсит диски V5 (таблица Disk Info + Member Disk Info)."""
        components = []
        seen_ids = set()

        table_match = re.search(
            r'#{3,}\s*Disk Info\s*#{3,}(.*?)#{3,}',
            self.content,
            re.DOTALL
        )
        if not table_match:
            return components

        table_content = table_match.group(1)
        member_disk_text = self._extract_sections("Member Disk Info") or self.content

        row_pattern = (
            r'((?:CTE|DAE)\d+\.\d+)\s+'
            r'\S+\s+'
            r'\S+\s+'
            r'(\S+)\s+'
            r'[\d.]+TB\s+'
            r'Member Disk\s+'
            r'\d+\s+'
            r'\S+\s+\S+\s+'
            r'(\S{10,})\s+'
            r'(\S+)'
        )

        for m in re.finditer(row_pattern, table_content):
            disk_id = m.group(1)
            disk_type = m.group(2)
            item = m.group(4)

            if disk_id in seen_ids:
                continue
            seen_ids.add(disk_id)

            desc = "N/A"

            detail_match = re.search(
                rf'Disk Frame and Slot ID:\s*{re.escape(disk_id)}\s*\n(.*?)(?=\n\s*Disk ID:|\Z)',
                member_disk_text,
                re.DOTALL
            )
            if detail_match:
                detail_block = detail_match.group(1)
                elabel_m = re.search(
                    r'Disk Elabel:\s*(.*?)(?=\n\s*Disk [A-Z]|\Z)',
                    detail_block,
                    re.DOTALL
                )
                if elabel_m:
                    lbl = extract_label_fields(elabel_m.group(1))
                    if lbl["description"] != "N/A":
                        desc = lbl["description"]
                    if lbl["item"] != "N/A":
                        item = lbl["item"]

            name = desc if desc != "N/A" else disk_type

            components.append({
                "id":   disk_id,
                "name": name,
                "type": "Disk",
                "bom":  item,
            })

        return components
    # --------------------------------------------------------------------------
    # 4. POWER SUPPLY
    # --------------------------------------------------------------------------

    def parse_power(self):
        """Парсит блоки Power строго из секций Power Info."""
        components = []
        seen_ids = set()

        section_text = self._extract_sections("Power Info")
        if not section_text:
            return components

        pattern = (
            r'(?:^|\n)\s*(?:Power )?ID:\s*'
            r'((?:CTE|DAE)\d+\.(?:PSU|POWER)\s*\d+)\s*\n'
            r'(.*?)'
            r'(?=\n\s*(?:Enclosure |Power )?ID:|\Z)'
        )

        for m in re.finditer(pattern, section_text, re.DOTALL):
            psu_id = re.sub(r'\s+', '', m.group(1))
            if psu_id in seen_ids:
                continue
            seen_ids.add(psu_id)

            block = m.group(2)

            lbl = {"description": "N/A", "barcode": "N/A", "item": "N/A"}
            elabel_m = re.search(r'Electronic Label:\s*(.*)', block, re.DOTALL)
            if elabel_m:
                lbl = extract_label_fields(elabel_m.group(1))

            sn_m = re.search(r'Serial Number:\s*(\S+)', block)
            sn = sn_m.group(1).strip() if sn_m else None

            if lbl["item"] == "N/A":
                item_m = re.search(r'Item:\s*(\S+)', block)
                if item_m and item_m.group(1).strip() != "--":
                    lbl["item"] = item_m.group(1).strip()

            fallback_name = TEXT_NO_DESCRIPTION
            mfg_m = re.search(r'Manufacturer:\s*(.+)', block)
            mod_m = re.search(r'Model:\s*(.+)', block)
            type_m = re.search(r'Type:\s*(.+)', block)

            mfg = mfg_m.group(1).strip() if mfg_m else ""
            mod = mod_m.group(1).strip() if mod_m else ""
            ptype = type_m.group(1).strip() if type_m else ""

            if mod and mod != "--":
                parts = [p for p in (mfg, mod) if p and p != "--"]
                fallback_name = " ".join(parts)
                if ptype and ptype != "--":
                    fallback_name += f" ({ptype})"

            bom = make_bom_from_label_or_serial(lbl, serial=sn)
            name = make_name_from_label(lbl, fallback_text=fallback_name)

            components.append({
                "id":   psu_id,
                "name": name,
                "type": "Power Supply",
                "bom":  bom,
            })

        return components

    # --------------------------------------------------------------------------
    # 5. FAN
    # --------------------------------------------------------------------------

    def parse_fan(self):
        """Парсит блоки Fan строго из секций Fan Info."""
        components = []
        seen_ids = set()

        section_text = self._extract_sections("Fan Info")
        if not section_text:
            return components

        pattern = (
            r'(?:^|\n)\s*(?:Fan )?ID:\s*'
            r'((?:CTE|DAE)\d+(?:\.[A-Z])?\.FAN\s*\d+)\s*\n'
            r'(.*?)'
            r'(?=\n\s*(?:Enclosure |Fan )?ID:|\Z)'
        )

        for m in re.finditer(pattern, section_text, re.DOTALL):
            fan_id = re.sub(r'\s+', '', m.group(1))
            if fan_id in seen_ids:
                continue
            seen_ids.add(fan_id)

            block = m.group(2)

            lbl = {"description": "N/A", "barcode": "N/A", "item": "N/A"}
            elabel_m = re.search(r'Electronic Label:\s*(.*)', block, re.DOTALL)
            if elabel_m:
                lbl = extract_label_fields(elabel_m.group(1))

            if lbl["item"] == "N/A":
                item_m = re.search(r'Item:\s*(\S+)', block)
                if item_m and item_m.group(1).strip() != "--":
                    lbl["item"] = item_m.group(1).strip()
                else:
                    continue

            name = make_name_from_label(lbl, fallback_text=TEXT_NO_DESCRIPTION)

            components.append({
                "id":   fan_id,
                "name": name,
                "type": "Fan",
                "bom":  lbl["item"],
            })

        return components

    # --------------------------------------------------------------------------
    # 6. BBU
    # --------------------------------------------------------------------------

    def parse_bbu(self):
        """Парсит блоки BBU строго из секций BBU Info."""
        components = []
        seen_ids = set()

        section_text = self._extract_sections("BBU Info")
        if not section_text:
            return components

        pattern = (
            r'(?:^|\n)\s*(?:BBU )?ID:\s*'
            r'(CTE\d+(?:\.(?:[A-Z]\.BBU\s*\d*|BBU\s*\d+|\d+|[A-Z]\.\d+)))\s*\n'
            r'(.*?)'
            r'(?=\n\s*(?:Enclosure |BBU )?ID:|\Z)'
        )

        for m in re.finditer(pattern, section_text, re.DOTALL):
            bbu_id = re.sub(r'\s+', '', m.group(1))
            if bbu_id in seen_ids:
                continue
            seen_ids.add(bbu_id)

            block = m.group(2)

            lbl = {"description": "N/A", "barcode": "N/A", "item": "N/A"}
            elabel_m = re.search(r'Electronic Label:\s*(.*)', block, re.DOTALL)
            if elabel_m:
                lbl = extract_label_fields(elabel_m.group(1))

            if lbl["item"] == "N/A":
                continue

            name = make_name_from_label(lbl, fallback_text=TEXT_NO_DESCRIPTION)

            components.append({
                "id":   bbu_id,
                "name": name,
                "type": "BBU",
                "bom":  lbl["item"],
            })

        return components
    # --------------------------------------------------------------------------
    # 7. I/O MODULE (Interface Board)
    # --------------------------------------------------------------------------

    def parse_iom(self):
        """Парсит Interface Board строго из секций Interface Board."""
        components = []
        seen_ids = set()

        section_text = self._extract_sections("Interface Board")
        if not section_text:
            return components

        pattern = (
            r'(?:^|\n)\s*(?:Board )?ID:\s*'
            r'(CTE\d+\.[A-Z]\.IOM\d+)\s*\n'
            r'(.*?)'
            r'(?=\n\s*(?:Enclosure |Board )?ID:|\Z)'
        )

        for m in re.finditer(pattern, section_text, re.DOTALL):
            board_id = m.group(1)
            if board_id in seen_ids:
                continue
            seen_ids.add(board_id)

            block = m.group(2)

            lbl = {"description": "N/A", "barcode": "N/A", "item": "N/A"}
            elabel_m = re.search(r'Electronic Label:\s*(.*)', block, re.DOTALL)
            if elabel_m:
                lbl = extract_label_fields(elabel_m.group(1))

            if lbl["item"] == "N/A":
                continue

            name = make_name_from_label(lbl, fallback_text=TEXT_NO_DESCRIPTION)

            components.append({
                "id":   board_id,
                "name": name,
                "type": "I/O Module",
                "bom":  lbl["item"],
            })

        return components

    # --------------------------------------------------------------------------
    # 8. EXPANDER BOARD
    # --------------------------------------------------------------------------

    def parse_expander(self):
        """Парсит Expander Board строго из секций Expander Board Info."""
        components = []
        seen_ids = set()

        section_text = self._extract_sections("Expander Board Info")
        if not section_text:
            return components

        pattern = (
            r'(?:^|\n)\s*(?:Board )?ID:\s*'
            r'(DAE\d+\.[A-Z])\s*\n'
            r'(.*?)'
            r'(?=\n\s*(?:Enclosure |Board )?ID:|\Z)'
        )

        for m in re.finditer(pattern, section_text, re.DOTALL):
            exp_id = m.group(1)
            if exp_id in seen_ids:
                continue
            seen_ids.add(exp_id)

            block = m.group(2)

            lbl = {"description": "N/A", "barcode": "N/A", "item": "N/A"}
            elabel_m = re.search(r'Electronic Label:\s*(.*)', block, re.DOTALL)
            if elabel_m:
                lbl = extract_label_fields(elabel_m.group(1))

            if lbl["item"] == "N/A":
                continue

            name = make_name_from_label(lbl, fallback_text=TEXT_NO_DESCRIPTION)

            components.append({
                "id":   exp_id,
                "name": name,
                "type": "Expansion Board",
                "bom":  lbl["item"],
            })

        return components

    # --------------------------------------------------------------------------
    # 9. SFP MODULE
    # --------------------------------------------------------------------------

    def parse_sfp(self):
        """Парсит SFP-модули (плоский и вложенный варианты)."""
        components = []
        seen_serials = set()

        sfp_section = self._extract_sections("SFP")
        if sfp_section:
            pattern = (
                r'PortID:\s*(\S+)\s*\n'
                r'(.*?)'
                r'(?=\n\s*PortID:|\Z)'
            )
            for m in re.finditer(pattern, sfp_section, re.DOTALL):
                sfp_id = m.group(1)
                block = m.group(2)
                self._add_sfp(components, seen_serials, sfp_id, block)

        ports_section = self._extract_sections(
            "ETH Port", "FC Port", "SAS Port", "FCoE Port", "IB Port"
        )
        if ports_section:
            pattern = (
                r'(?:^|\n)\s*ID:\s*(\S+)\s*\n'
                r'(.*?)'
                r'SFP Info:\s*\n(.*?)'
                r'(?=\n\s*(?:ID:|SFP Info:)|\Z)'
            )
            for m in re.finditer(pattern, ports_section, re.DOTALL):
                port_id = m.group(1)
                sfp_block = m.group(3)
                self._add_sfp(components, seen_serials, port_id, sfp_block)

        return components

    def _add_sfp(self, components, seen_serials, sfp_id, block):
        """Вспомогательный метод: извлекает SFP и добавляет в список."""
        vendor_m = (re.search(r'Vendor\s+Name:\s*(.+)', block)
                    or re.search(r'Vendor:\s*(.+)', block))
        model_m  = (re.search(r'Vendor\s+PN:\s*(.+)', block)
                    or re.search(r'Model:\s*(.+)', block))
        sn_m     = (re.search(r'Vendor\s+SN:\s*(\S+)', block)
                    or re.search(r'SN:\s*(\S+)', block))

        vendor = vendor_m.group(1).strip() if vendor_m else ""
        model  = model_m.group(1).strip()  if model_m  else ""
        sn     = sn_m.group(1).strip()     if sn_m     else ""

        if not vendor and not model:
            return

        if sn and sn in seen_serials:
            return
        if sn:
            seen_serials.add(sn)

        sfp_name = f"{vendor} {model}".strip()

        components.append({
            "id":   sfp_id,
            "name": sfp_name,
            "type": "SFP Module",
            "bom":  sfp_name,
        })
