#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Huawei_ZIP_Parser_Srv_xFusion_V5.py — парсер серверов Huawei xFusion 2288H V5.
"""

import re


class xFusionV5Parser:
    """Парсер логов сервера Huawei xFusion 2288H V5."""

    def __init__(self, content, sys_info):
        if isinstance(content, dict):
            self.fru_text = content.get("fru", "") or ""
            self.cfg_text = content.get("config", "") or ""
        else:
            self.fru_text = ""
            self.cfg_text = str(content or "")
        self.sys_info = sys_info or {}
        self._sections = None

    # --------------------------------------------------------------------------
    # РАЗБИЕНИЕ НА СЕКЦИИ
    # --------------------------------------------------------------------------

    def _get_sections(self):
        if self._sections is not None:
            return self._sections

        sections = {}

        pattern = re.compile(
            r'-{5,}\s*(Cpu\s+info|Memory\s+info|Card\s+info|Fan\s+info|PSU\s+info|Storage\s+info)\s*-{5,}',
            re.IGNORECASE
        )

        parts = pattern.split(self.cfg_text)
        for i in range(1, len(parts), 2):
            name = re.sub(r'\s+', ' ', parts[i].strip().lower())
            body = parts[i + 1] if i + 1 < len(parts) else ""
            sections[name] = body

        self._sections = sections
        return sections

    def _find_section(self, name_part):
        sections = self._get_sections()
        target = re.sub(r'\s+', ' ', name_part.strip().lower())
        for key, text in sections.items():
            if target in key:
                return text
        return ""

    # --------------------------------------------------------------------------
    # ДИСПЕТЧЕР
    # --------------------------------------------------------------------------

    def parse_all(self, progress_callback=None):
        def _notify(text, percent):
            if progress_callback:
                progress_callback(text, percent)

        components = []

        _notify("Parsing CPU...", 10)
        components.extend(self.parse_cpu())

        _notify("Parsing memory...", 25)
        components.extend(self.parse_memory())

        _notify("Parsing cards...", 40)
        components.extend(self.parse_cards())

        _notify("Parsing fans...", 55)
        components.extend(self.parse_fans())

        _notify("Parsing power supplies...", 65)
        components.extend(self.parse_psu())

        _notify("Parsing storage...", 80)
        components.extend(self.parse_storage())

        _notify("Parsing motherboard...", 95)
        components.extend(self.parse_motherboard())

        return components

    # --------------------------------------------------------------------------
    # CPU
    # --------------------------------------------------------------------------

    def parse_cpu(self):
        components = []
        section = self._find_section("Cpu info")
        if not section:
            return components

        for line in section.splitlines():
            line = line.strip()
            if not line or line.lower().startswith("slot("):
                continue

            parts = [p.strip() for p in line.split(",")]
            if len(parts) < 14:
                continue

            cpu_id = parts[0]
            if not cpu_id.lower().startswith("cpu"):
                continue

            version = parts[2]
            pn = parts[10]
            sn = parts[13]

            if not version and not pn:
                continue

            components.append({
                "id": cpu_id,
                "name": version,
                "type": "CPU",
                "bom": pn if pn and pn != "N/A" else version,
                "sn": sn,
            })

        return components

    # --------------------------------------------------------------------------
    # MEMORY
    # --------------------------------------------------------------------------

    def parse_memory(self):
        components = []
        section = self._find_section("Memory info")
        if not section:
            return components

        for line in section.splitlines():
            line = line.strip()
            if not line or line.lower().startswith("slot("):
                continue

            parts = [p.strip() for p in line.split(",")]
            if len(parts) < 15:
                continue

            mem_id = parts[0]
            if not mem_id.lower().startswith("memory"):
                continue

            dimm_name = parts[2]
            manufacturer = parts[3]
            size = parts[4]
            speed = parts[6] or parts[5]
            mem_type = parts[7]
            sn = parts[8]
            bom_number = parts[13]
            part_number = parts[14]

            if "NO DIMM" in part_number or manufacturer == "Unknown":
                continue

            name = f"{manufacturer} {size} {speed} {mem_type}".strip()

            components.append({
                "id": dimm_name,
                "name": name,
                "type": "Memory",
                "bom": bom_number if bom_number and bom_number != "Unknown" else part_number,
                "sn": sn,
            })

        return components

    # --------------------------------------------------------------------------
    # CARDS
    # --------------------------------------------------------------------------

    def parse_cards(self):
        components = []
        section = self._find_section("Card info")
        if not section:
            return components

        components.extend(self._parse_pcie(section))
        components.extend(self._parse_riser(section))
        components.extend(self._parse_backplane(section))
        return components

    def _parse_pcie(self, section):
        components = []
        m = re.search(
            r'Pcie Card Info\s*\n(.*?)(?=\n\s*Riser Card Info|\n\s*HDD Backplane Info|\n\s*Main board Info|\Z)',
            section, re.DOTALL
        )
        if not m:
            return components

        for line in m.group(1).splitlines():
            line = line.strip()
            if not line or line.startswith("Slot") or line.startswith("---"):
                continue

            parts = [p.strip() for p in line.split("|")]
            if len(parts) < 17:
                continue

            slot = parts[0]
            desc = parts[9]
            partnum = parts[14]
            sn = parts[15]

            if not desc:
                continue

            # Исключаем RAID-контроллеры, так как они берутся из Storage info как Controller
            if "raid" in desc.lower():
                continue

            bom_val = desc if (not partnum or partnum == "N/A") else partnum

            components.append({
                "id": f"PCIE{slot}",
                "name": desc,
                "type": "Expansion Board",
                "bom": bom_val,
                "sn": "" if sn == "N/A" else sn,
            })

        return components

    def _parse_riser(self, section):
        components = []
        m = re.search(
            r'Riser Card Info\s*\n(.*?)(?=\n\s*HDD Backplane Info|\n\s*Main board Info|\Z)',
            section, re.DOTALL
        )
        if not m:
            return components

        for line in m.group(1).splitlines():
            line = line.strip()
            if not line or line.startswith("Slot") or line.startswith("---"):
                continue

            parts = [p.strip() for p in line.split("|")]
            if len(parts) < 7:
                continue

            slot = parts[0]
            name = parts[2]
            partnum = parts[5]

            if not name and not partnum:
                continue

            bom_val = name if (not partnum or partnum == "N/A") else partnum

            components.append({
                "id": f"RISER{slot}",
                "name": name,
                "type": "Riser",
                "bom": bom_val,
            })

        return components

    def _parse_backplane(self, section):
        components = []
        m = re.search(
            r'HDD Backplane Info\s*\n(.*?)(?=\n\s*Main board Info|\Z)',
            section, re.DOTALL
        )
        if not m:
            return components

        for line in m.group(1).splitlines():
            line = line.strip()
            if not line or line.startswith("Slot") or line.startswith("---"):
                continue

            parts = [p.strip() for p in line.split("|")]
            if len(parts) < 8:
                continue

            slot = parts[0]
            name = parts[2]
            partnum = parts[7]

            if not name and not partnum:
                continue

            bom_val = name if (not partnum or partnum == "N/A") else partnum

            components.append({
                "id": f"BP{slot}",
                "name": name,
                "type": "HDD Backplane",
                "bom": bom_val,
            })

        return components

    # --------------------------------------------------------------------------
    # FANS
    # --------------------------------------------------------------------------

    def parse_fans(self):
        components = []
        section = self._find_section("Fan info")
        if not section:
            return components

        for line in section.splitlines():
            line = line.strip()
            if not line or line.startswith("Fan ") or line.startswith("---"):
                continue

            parts = [p.strip() for p in line.split("|")]
            if len(parts) < 8:
                continue

            fan_id = parts[0]
            presence = parts[1]
            model = parts[5]
            partnum = parts[6]

            if presence != "present":
                continue

            bom_val = model if (not partnum or partnum == "N/A") else partnum

            components.append({
                "id": fan_id,
                "name": model,
                "type": "Fan",
                "bom": bom_val,
            })

        return components

    # --------------------------------------------------------------------------
    # PSU
    # --------------------------------------------------------------------------

    def parse_psu(self):
        components = []
        section = self._find_section("PSU info")
        if not section:
            return components

        for line in section.splitlines():
            line = line.strip()
            if not line or line.startswith("Slot") or line.startswith("---"):
                continue

            parts = [p.strip() for p in line.split("|")]
            if len(parts) < 12:
                continue

            slot = parts[0]
            presence = parts[1]
            manufacturer = parts[2]
            ptype = parts[3]
            sn = parts[4]
            partnum = parts[8]
            device_name = parts[9]

            if presence != "present":
                continue

            full_name = f"{manufacturer} {ptype}".strip()
            bom_val = full_name if (not partnum or partnum == "N/A") else partnum

            components.append({
                "id": device_name or f"PSU{slot}",
                "name": full_name,
                "type": "Power Supply",
                "bom": bom_val,
                "sn": sn,
            })

        return components

    # --------------------------------------------------------------------------
    # STORAGE (RAID CONTROLLER + DISKS)
    # --------------------------------------------------------------------------

    def parse_storage(self):
        components = []
        section = self._find_section("Storage info")
        if not section:
            return components

        components.extend(self._parse_raid_controller(section))
        components.extend(self._parse_physical_disks(section))
        return components

    def _parse_raid_controller(self, section):
        components = []
        for m in re.finditer(
            r'RAID Controller #(\d+) Information\s*\n=+\n(.*?)(?=\n\s*PHY Status|\n\s*Logical Drive Information|\Z)',
            section, re.DOTALL
        ):
            ctrl_num = m.group(1)
            body = m.group(2)
            name_m = re.search(r'Controller Name\s*:\s*(.+)', body)
            name = name_m.group(1).strip() if name_m else "RAID Controller"

            components.append({
                "id": f"RAID{ctrl_num}",
                "name": name,
                "type": "Controller",
                "bom": name,
            })

        return components

    def _parse_physical_disks(self, section):
        components = []
        m = re.search(
            r'Physical Drives Information\s*-+\n(.*?)(?=\n\s*Pass Through Drives Information|\Z)',
            section, re.DOTALL
        )
        if not m:
            return components

        body = m.group(1)
        chunks = re.split(r'(?:^|\n)\s*ID\s+:\s*\d+', body)

        for chunk in chunks[1:]:
            dev_m = re.search(r'Device Name\s*:\s*(\S+)', chunk)
            model_m = re.search(r'Model\s*:\s*(.+)', chunk)
            sn_m = re.search(r'Serial Number\s*:\s*(\S+)', chunk)

            dev = dev_m.group(1).strip() if dev_m else ""
            model = model_m.group(1).strip() if model_m else ""
            sn = sn_m.group(1).strip() if sn_m else ""

            if not dev:
                continue

            components.append({
                "id": dev,
                "name": model,
                "type": "Disk",
                "bom": model,
                "sn": sn,
            })

        return components

    # --------------------------------------------------------------------------
    # MOTHERBOARD
    # --------------------------------------------------------------------------

    def parse_motherboard(self):
        components = []
        section = self._find_section("Card info")
        if not section:
            return components

        m = re.search(
            r'Main board Info\s*\n(.*?)(?=\n\s*-{3,}|\Z)',
            section, re.DOTALL
        )
        if not m:
            return components

        for line in m.group(1).splitlines():
            line = line.strip()
            if not line or line.startswith("BoardId") or line.startswith("---"):
                continue

            parts = [p.strip() for p in line.split("|")]
            if len(parts) < 7:
                continue

            name = parts[1]
            partnum = parts[6]

            if not name and not partnum:
                continue

            bom_val = name if (not partnum or partnum == "N/A") else partnum

            components.append({
                "id": "MAINBOARD",
                "name": name,
                "type": "Motherboard",
                "bom": bom_val,
            })

        return components
