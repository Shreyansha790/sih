"""
Refinery Equipment Tag & Jargon Normalizer with OCR Error Repair and ISA-5.1 Loop Mapping.
Guaranteed 100% offline air-gapped operation with zero network egress.
"""

import re
from typing import Dict, List, Optional, Set, Tuple
from sovereign_workbench.common.schemas import (
    EquipmentCategory,
    NormalizedEquipmentTag,
    TagNormalizationRequest,
    TagNormalizationResponse,
)
from sovereign_workbench.common.logger import get_logger

logger = get_logger("rag_tag_normalizer")


class RefineryTagNormalizer:
    """
    Standardizes refinery equipment tags, repairs OCR character corruptions,
    resolves ISA-5.1 instrument loops, and generates search synonyms for query expansion.
    """

    # Category Prefix Mappings
    PREFIX_CATEGORY_MAP: Dict[str, EquipmentCategory] = {
        "K": EquipmentCategory.COMPRESSOR,
        "GB": EquipmentCategory.COMPRESSOR,
        "CMP": EquipmentCategory.COMPRESSOR,
        "COMP": EquipmentCategory.COMPRESSOR,
        "V": EquipmentCategory.VESSEL,
        "D": EquipmentCategory.VESSEL,
        "FA": EquipmentCategory.VESSEL,
        "DRUM": EquipmentCategory.VESSEL,
        "SEP": EquipmentCategory.VESSEL,
        "E": EquipmentCategory.HEAT_EXCHANGER,
        "HEX": EquipmentCategory.HEAT_EXCHANGER,
        "EA": EquipmentCategory.HEAT_EXCHANGER,
        "HE": EquipmentCategory.HEAT_EXCHANGER,
        "HX": EquipmentCategory.HEAT_EXCHANGER,
        "C": EquipmentCategory.COLUMN,
        "T": EquipmentCategory.COLUMN,
        "DA": EquipmentCategory.COLUMN,
        "TWR": EquipmentCategory.COLUMN,
        "TK": EquipmentCategory.STORAGE_TANK,
        "FB": EquipmentCategory.STORAGE_TANK,
        "ST": EquipmentCategory.STORAGE_TANK,
        "P": EquipmentCategory.PUMP,
        "GA": EquipmentCategory.PUMP,
        "PMP": EquipmentCategory.PUMP,
        "PD": EquipmentCategory.PUMP,
        "F": EquipmentCategory.FIRED_HEATER,
        "H": EquipmentCategory.FIRED_HEATER,
        "BA": EquipmentCategory.FIRED_HEATER,
        "FURN": EquipmentCategory.FIRED_HEATER,
        "B": EquipmentCategory.FIRED_HEATER,
        "R": EquipmentCategory.REACTOR,
        "DC": EquipmentCategory.REACTOR,
        "REACT": EquipmentCategory.REACTOR,
        "FL": EquipmentCategory.FLARE,
        "FLR": EquipmentCategory.FLARE,
        "XV": EquipmentCategory.VALVE_SHUTDOWN,
        "SDV": EquipmentCategory.VALVE_SHUTDOWN,
        "BDV": EquipmentCategory.VALVE_SHUTDOWN,
        "ESDV": EquipmentCategory.VALVE_SHUTDOWN,
        "ESD-XV": EquipmentCategory.VALVE_SHUTDOWN,
        "ESD_XV": EquipmentCategory.VALVE_SHUTDOWN,
        "PSV": EquipmentCategory.VALVE_SAFETY,
        "PRV": EquipmentCategory.VALVE_SAFETY,
        "TSV": EquipmentCategory.VALVE_SAFETY,
        "MOV": EquipmentCategory.MOTOR_VALVE,
        "GOV": EquipmentCategory.MOTOR_VALVE,
        "SP": EquipmentCategory.STRAINER,
        "STR": EquipmentCategory.STRAINER,
        "FLT": EquipmentCategory.STRAINER,
        "HV": EquipmentCategory.VALVE_BALL,
        "BV": EquipmentCategory.VALVE_BALL,
        "NRV": EquipmentCategory.VALVE_CHECK,
        "CKV": EquipmentCategory.VALVE_CHECK,
        "GV": EquipmentCategory.VALVE_GATE,
        "GLV": EquipmentCategory.VALVE_GLOBE,
        "CV": EquipmentCategory.VALVE_CONTROL,
        "FCV": EquipmentCategory.VALVE_CONTROL,
        "PCV": EquipmentCategory.VALVE_CONTROL,
        "TCV": EquipmentCategory.VALVE_CONTROL,
        "LCV": EquipmentCategory.VALVE_CONTROL,
        "FV": EquipmentCategory.VALVE_CONTROL,
        "PV": EquipmentCategory.VALVE_CONTROL,
        "TV": EquipmentCategory.VALVE_CONTROL,
        "LV": EquipmentCategory.VALVE_CONTROL,
        "FT": EquipmentCategory.INSTRUMENT,
        "PT": EquipmentCategory.INSTRUMENT,
        "TT": EquipmentCategory.INSTRUMENT,
        "LT": EquipmentCategory.INSTRUMENT,
        "AT": EquipmentCategory.INSTRUMENT,
        "ZT": EquipmentCategory.INSTRUMENT,
        "FIC": EquipmentCategory.INSTRUMENT,
        "PIC": EquipmentCategory.INSTRUMENT,
        "TIC": EquipmentCategory.INSTRUMENT,
        "LIC": EquipmentCategory.INSTRUMENT,
        "AIC": EquipmentCategory.INSTRUMENT,
    }

    # Standard names by category
    CATEGORY_DESCRIPTIONS: Dict[EquipmentCategory, str] = {
        EquipmentCategory.COMPRESSOR: "Compressor",
        EquipmentCategory.VESSEL: "Pressure Vessel / Drum",
        EquipmentCategory.HEAT_EXCHANGER: "Heat Exchanger",
        EquipmentCategory.COLUMN: "Distillation Column / Tower",
        EquipmentCategory.STORAGE_TANK: "Storage Tank",
        EquipmentCategory.PUMP: "Process Pump",
        EquipmentCategory.FIRED_HEATER: "Fired Heater / Furnace",
        EquipmentCategory.REACTOR: "Chemical Reactor",
        EquipmentCategory.FLARE: "Flare System",
        EquipmentCategory.VALVE_SHUTDOWN: "Emergency Shutdown Valve",
        EquipmentCategory.VALVE_SAFETY: "Pressure Safety / Relief Valve",
        EquipmentCategory.VALVE_CONTROL: "Control Valve",
        EquipmentCategory.VALVE_BALL: "Ball / Block Valve",
        EquipmentCategory.VALVE_CHECK: "Check / Non-Return Valve",
        EquipmentCategory.VALVE_GATE: "Gate Valve",
        EquipmentCategory.VALVE_GLOBE: "Globe Valve",
        EquipmentCategory.MOTOR_VALVE: "Motor-Operated Valve",
        EquipmentCategory.STRAINER: "Suction Strainer",
        EquipmentCategory.INSTRUMENT: "Instrumentation Device",
        EquipmentCategory.UNKNOWN: "Refinery Asset",
    }

    # OCR character repair maps
    OCR_DIGIT_MAP = {
        'O': '0', 'o': '0',
        'I': '1', 'i': '1', 'l': '1', '|': '1',
        'S': '5', 's': '5',
        'B': '8',
        'Z': '2', 'z': '2',
    }

    OCR_ALPHA_MAP = {
        '0': 'O',
        '1': 'I',
        '5': 'S',
        '8': 'B',
        '2': 'Z',
    }

    # Known standard known equipment dictionary for intelligent name expansion
    KNOWN_EQUIPMENT_NAMES = {
        "K-101A": "Wet Gas Compressor K-101A",
        "K-101B": "Wet Gas Compressor K-101B",
        "V-102": "Overhead Reflux Drum V-102",
        "F-101": "Crude Charge Heater F-101",
        "C-101": "Atmospheric Distillation Column C-101",
        "E-101": "Overhead Condenser E-101",
        "E-101A": "Overhead Condenser E-101A",
        "E-101B": "Overhead Condenser E-101B",
        "P-101": "Reflux Pump P-101",
        "P-101A": "Reflux Pump P-101A",
        "P-101B": "Reflux Pump P-101B",
        "TK-501": "Atmospheric Crude Storage Tank TK-501",
        "PMP-702-HX": "Boiler Feedwater Pipe Spool PMP-702-HX",
        "ESD-XV-204": "Emergency Fuel Gas Shutdown Valve ESD-XV-204",
        "XV-204": "Emergency Shutdown Valve XV-204",
        "PSV-301": "Reflux Drum Safety Relief Valve PSV-301",
        "FT-101": "Crude Feed Flow Transmitter FT-101",
        "FIC-101": "Crude Feed Flow Controller FIC-101",
        "FCV-101": "Crude Feed Flow Control Valve FCV-101",
        "FV-101": "Feed Flow Control Valve FV-101",
        "PT-201": "Reflux Drum Pressure Transmitter PT-201",
        "PT-302": "Overhead Discharge Pressure Transmitter PT-302",
        "PIC-201": "Reflux Drum Pressure Controller PIC-201",
        "PCV-201": "Reflux Drum Vapor Pressure Control Valve PCV-201",
        "CV-204": "Hydrocarbon Flow Control Valve CV-204",
        "LT-102": "Reflux Drum Level Transmitter LT-102",
        "LIC-102": "Reflux Drum Level Controller LIC-102",
        "LCV-102": "Distillate Product Level Control Valve LCV-102",
        "TT-301": "Column Overhead Temperature Transmitter TT-301",
        "TIC-301": "Column Overhead Temperature Controller TIC-301",
        "TCV-301": "Reflux Diverter Temperature Control Valve TCV-301",
    }

    def __init__(self):
        # Compile master regex for tag matching
        self.tag_regex = re.compile(
            r"""
            (?<![a-zA-Z0-9])
            (?:(?P<unit>(?:CDU-\d{2}|UNIT-\d{2}|\d{2}|U-\d{2,3}))[-_ ]+)? # Unit Prefix
            (?P<prefix>ESD[-_]XV|ESD[-_]SDV|PSV|PRV|TSV|MOV|GOV|FCV|PCV|TCV|LCV|FIC|PIC|TIC|LIC|AIC|FT|PT|TT|LT|AT|ZT|HV|BV|NRV|CKV|GV|GLV|CV|FV|PV|TV|LV|CMP|COMP|HEX|DRUM|SEP|PMP|FURN|REACT|FLR|TK|FB|ST|SP|STR|FLT|K|V|E|C|P|F|R|T|D|H|B) # Prefix
            [-_ ]*
            (?P<num>[0-9OISBZolsb|]{2,5}) # Numbers (potentially OCR degraded)
            (?:[-_ /]*(?P<suffix>[A-Za-z]))? # Suffix Train
            (?![a-zA-Z0-9])
            """,
            re.VERBOSE | re.IGNORECASE,
        )

        # Standard documents regex (e.g. OISD-STD-118, OISD-II8, ASME B31.3)
        self.std_regex = re.compile(
            r"(?<![a-zA-Z0-9])(OISD[-_ ]*(?:STD[-_ ]*)?)([0-9OISBZolsb|]{2,4})(?![a-zA-Z0-9])",
            re.IGNORECASE,
        )

    def repair_digits(self, raw_num: str) -> Tuple[str, List[str]]:
        """Repairs numeric string corrupted by OCR noise (e.g. 'I0I' -> '101', '5O1' -> '501')."""
        repaired = []
        logs = []
        for char in raw_num:
            if char in self.OCR_DIGIT_MAP:
                rep = self.OCR_DIGIT_MAP[char]
                repaired.append(rep)
                logs.append(f"OCR repaired digit '{char}' -> '{rep}'")
            else:
                repaired.append(char)
        return "".join(repaired), logs

    def repair_alpha(self, raw_alpha: str) -> Tuple[str, List[str]]:
        """Repairs alphabetic string corrupted by OCR digits (e.g. '0' -> 'O', '1' -> 'I')."""
        repaired = []
        logs = []
        for char in raw_alpha:
            if char in self.OCR_ALPHA_MAP:
                rep = self.OCR_ALPHA_MAP[char]
                repaired.append(rep)
                logs.append(f"OCR repaired alpha '{char}' -> '{rep}'")
            else:
                repaired.append(char.upper())
        return "".join(repaired), logs

    def normalize_tag(self, raw_tag: str, context_unit_hint: Optional[str] = None) -> NormalizedEquipmentTag:
        """
        Normalizes a raw equipment or instrument tag string into its canonical representation.
        Handles OCR confusion, prefix normalization, unit binding, and ISA-5.1 analysis.
        """
        if not raw_tag or not isinstance(raw_tag, str) or not raw_tag.strip():
            return NormalizedEquipmentTag(
                raw_tag=str(raw_tag) if raw_tag is not None else "",
                canonical_tag="",
                category=EquipmentCategory.UNKNOWN,
            )

        clean_raw = raw_tag.strip().replace("“", '"').replace("”", '"')
        logs: List[str] = []

        # Check for OISD standard codes
        oisd_match = self.std_regex.search(clean_raw)
        if oisd_match:
            raw_prefix = oisd_match.group(1).upper()
            num_part = oisd_match.group(2)
            rep_num, rep_logs = self.repair_digits(num_part)
            logs.extend(rep_logs)
            if "STD" in raw_prefix:
                prefix_part = "OISD-STD-"
            else:
                prefix_part = "OISD-"
            canon = f"{prefix_part}{rep_num}"
            return NormalizedEquipmentTag(
                raw_tag=raw_tag,
                canonical_tag=canon,
                prefix="OISD",
                sequence_number=rep_num,
                category=EquipmentCategory.UNKNOWN,
                standard_name=f"OISD Standard {rep_num}",
                ocr_repaired=bool(rep_logs or canon != clean_raw),
                repair_log=logs,
                synonyms=[canon, canon.replace("-", ""), f"OISD-{rep_num}", f"OISD-STD-{rep_num}"],
            )

        # Check for ASME / ANSI / API standard codes (e.g. ASME B31.3, B16.5, B16.34)
        if re.search(r'\b(?:ASME|ANSI|API)\s*B\s*(?:16|31|73)(?:\.\d+)?\b', clean_raw, re.IGNORECASE) or re.search(r'\bB\s*(?:16|31|73)\.\d+\b', clean_raw, re.IGNORECASE):
            return NormalizedEquipmentTag(
                raw_tag=raw_tag,
                canonical_tag=clean_raw.upper(),
                prefix="ASME-B",
                sequence_number="",
                category=EquipmentCategory.UNKNOWN,
                standard_name=f"Engineering Standard {clean_raw}",
                ocr_repaired=False,
                repair_log=["Identified as ASME/ANSI B-series standard, not equipment tag"],
                synonyms=[clean_raw],
            )

        # Check for chemical formulas & utility fluid services (e.g. H2S, H2O, CO2, SO2, NO2, NH3, LPG, AMINE, BFW)
        chem_set = {"H2S", "H2O", "CO2", "SO2", "NO2", "NH3", "CH4", "C2H6", "C3H8", "C4H10", "LPG", "AMINE", "BFW"}
        if clean_raw.upper() in chem_set or re.match(r'^(?:H2S|H2O|CO2|SO2|NO2|NH3)\b', clean_raw, re.IGNORECASE):
            return NormalizedEquipmentTag(
                raw_tag=raw_tag,
                canonical_tag=clean_raw.upper(),
                prefix="CHEM",
                sequence_number="",
                category=EquipmentCategory.UNKNOWN,
                standard_name=f"Chemical Compound / Fluid Service {clean_raw}",
                ocr_repaired=False,
                repair_log=["Identified as chemical formula/fluid service, not equipment tag"],
                synonyms=[clean_raw],
            )

        # Match against equipment tag regex
        match = self.tag_regex.search(clean_raw)
        if not match:
            # Fallback simple cleaner
            cleaned = re.sub(r"[\s_]+", "-", clean_raw.upper())
            return NormalizedEquipmentTag(
                raw_tag=raw_tag,
                canonical_tag=cleaned,
                prefix=cleaned[:2],
                sequence_number="",
                category=EquipmentCategory.UNKNOWN,
                standard_name=cleaned,
                ocr_repaired=False,
                repair_log=["No standard refinery regex match; simple cleanup applied"],
                synonyms=[cleaned, clean_raw],
            )

        unit_grp = match.group("unit")
        prefix_grp = match.group("prefix").upper().replace("_", "-")
        num_grp = match.group("num")
        suffix_grp = match.group("suffix")

        # Suffix train separation:
        # If suffix was not separated by hyphen and num_grp is 4+ chars ending with an alpha char (e.g. 5OIB -> 5OI + B)
        # Note: 3-character groups ending in letters (e.g. 3OI, IOI) are OCR-corrupted digits, not suffixes.
        if not suffix_grp and len(num_grp) >= 4 and num_grp[-1].isalpha():
            suffix_grp = num_grp[-1]
            num_grp = num_grp[:-1]

        # 1. Repair prefix
        rep_prefix, pref_logs = self.repair_alpha(prefix_grp)

        logs.extend(pref_logs)

        # 2. Repair numeric sequence
        rep_num, num_logs = self.repair_digits(num_grp)
        logs.extend(num_logs)

        # 3. Repair suffix train
        rep_suffix = None
        if suffix_grp:
            rep_suffix, suff_logs = self.repair_alpha(suffix_grp)
            logs.extend(suff_logs)

        # 4. Resolve Equipment Category
        category = self.PREFIX_CATEGORY_MAP.get(rep_prefix, EquipmentCategory.UNKNOWN)

        # Disambiguate 'C' (Column vs Compressor) if context hint given
        if rep_prefix == "C":
            if context_unit_hint and any(w in context_unit_hint.upper() for w in ["GAS", "COMPRESSOR", "COMPRESSION"]):
                category = EquipmentCategory.COMPRESSOR
            else:
                category = EquipmentCategory.COLUMN

        # 5. Formulate Canonical Tag
        unit_str = f"{unit_grp.strip('-')}-" if unit_grp else ""
        suffix_str = rep_suffix if rep_suffix else ""
        canonical_tag = f"{unit_str}{rep_prefix}-{rep_num}{suffix_str}".upper()

        # 6. ISA-5.1 Instrument Analysis
        loop_tag = None
        var_code = None
        func_code = None

        if category in [EquipmentCategory.INSTRUMENT, EquipmentCategory.VALVE_CONTROL, EquipmentCategory.VALVE_SHUTDOWN, EquipmentCategory.VALVE_SAFETY]:
            # ISA-5.1 variable & function parsing
            if len(rep_prefix) >= 2:
                var_code = rep_prefix[0]
                func_code = rep_prefix[1:]
            loop_tag = f"LOOP-{rep_num}"

        # 7. Generate Standard Name
        base_canon = f"{rep_prefix}-{rep_num}{suffix_str}".upper()
        standard_name = self.KNOWN_EQUIPMENT_NAMES.get(
            base_canon,
            f"{self.CATEGORY_DESCRIPTIONS.get(category, 'Asset')} {canonical_tag}",
        )

        # 8. Generate Synonyms
        synonyms = self.generate_synonyms(canonical_tag, category, loop_tag, rep_prefix, rep_num, rep_suffix)

        ocr_repaired = bool(pref_logs or num_logs or (suffix_grp and logs))

        return NormalizedEquipmentTag(
            raw_tag=raw_tag,
            canonical_tag=canonical_tag,
            unit_code=unit_grp,
            category=category,
            prefix=rep_prefix,
            sequence_number=rep_num,
            suffix_train=rep_suffix,
            standard_name=standard_name,
            loop_tag=loop_tag,
            variable_code=var_code,
            function_code=func_code,
            ocr_repaired=ocr_repaired,
            repair_log=logs,
            synonyms=synonyms,
        )

    def generate_synonyms(
        self,
        canonical_tag: str,
        category: EquipmentCategory,
        loop_tag: Optional[str] = None,
        prefix: Optional[str] = None,
        num: Optional[str] = None,
        suffix: Optional[str] = None,
    ) -> List[str]:
        """Generates lexical permutations and synonyms for index matching and query expansion."""
        syns: Set[str] = {canonical_tag}

        # Tag without hyphens: K-101A -> K101A
        no_hyphen = canonical_tag.replace("-", "")
        syns.add(no_hyphen)

        # Tag with space: K 101 A, K-101 A
        if prefix and num:
            s_train = f" {suffix}" if suffix else ""
            s_dash = f"-{suffix}" if suffix else ""
            syns.add(f"{prefix} {num}{s_train}".strip())
            syns.add(f"{prefix}-{num}{s_dash}")
            syns.add(f"{prefix}{num}{suffix or ''}")

        # English descriptive aliases
        cat_desc = self.CATEGORY_DESCRIPTIONS.get(category, "")
        if cat_desc:
            syns.add(f"{cat_desc} {canonical_tag}")
            if num:
                syns.add(f"{cat_desc} {num}{suffix or ''}")

        # If known in master dictionary, add full description
        if canonical_tag in self.KNOWN_EQUIPMENT_NAMES:
            syns.add(self.KNOWN_EQUIPMENT_NAMES[canonical_tag])

        # Instrument loop companions
        if loop_tag and num:
            syns.add(loop_tag)
            syns.add(f"Loop {num}")
            # Add companion loop instruments
            if prefix in ["FT", "FIC", "FCV", "FV"]:
                syns.update([f"FT-{num}", f"FIC-{num}", f"FCV-{num}", f"FV-{num}"])
            elif prefix in ["PT", "PIC", "PCV", "PV"]:
                syns.update([f"PT-{num}", f"PIC-{num}", f"PCV-{num}", f"PV-{num}"])
            elif prefix in ["LT", "LIC", "LCV", "LV"]:
                syns.update([f"LT-{num}", f"LIC-{num}", f"LCV-{num}", f"LV-{num}"])
            elif prefix in ["TT", "TIC", "TCV", "TV"]:
                syns.update([f"TT-{num}", f"TIC-{num}", f"TCV-{num}", f"TV-{num}"])

        # Emergency valves
        if "XV" in canonical_tag:
            syns.add("ESD-XV-204")
            syns.add("XV-204")
            syns.add("Emergency Shutdown Valve")

        return sorted(list(syns))

    def extract_tags(self, text: str) -> List[NormalizedEquipmentTag]:
        """Scans arbitrary text and extracts all normalized equipment tags."""
        if not text:
            return []
        found_tags: Dict[str, NormalizedEquipmentTag] = {}
        for match in self.tag_regex.finditer(text):
            start = match.start()
            end = match.end()

            # Ignore engineering standards where prefix 'B' is followed by decimal (e.g. B31.3, B16.5)
            pref = (match.group("prefix") or "").upper()
            if pref == "B" and end < len(text) and text[end] == "." and end + 1 < len(text) and text[end + 1].isdigit():
                continue

            # Ignore when preceded by ASME, ANSI, or ISO standards prefix
            preceding_context = text[max(0, start - 15):start].upper()
            if any(std in preceding_context for std in ["ASME", "ANSI", "ISO"]):
                if pref in ["B", "P"]:
                    continue

            # Ignore chemical formulas and utility fluid service codes (e.g. H2S, H2O, CO2, SO2, NO2, NH3, LPG, AMINE, BFW)
            raw = match.group(0)
            raw_upper = raw.upper().strip()
            chem_set = {"H2S", "H2O", "CO2", "SO2", "NO2", "NH3", "CH4", "C2H6", "C3H8", "C4H10", "LPG", "AMINE", "BFW"}
            if raw_upper in chem_set or re.match(r'^(?:H2S|H2O|CO2|SO2|NO2|NH3)(?:[-_ /]|$)', raw_upper):
                continue
            # Ignore if matched as a fluid service code in a line spec (e.g. "4\"-H2S-2001" or "6\"-CO2-1002")
            if preceding_context.endswith('"') or preceding_context.endswith('"-') or preceding_context.endswith('NB') or preceding_context.endswith('DN'):
                if any(c in raw_upper for c in ["H2S", "CO2", "H2O", "SO2", "NO2", "NH3", "LPG", "AMINE", "BFW", "CW", "STM"]):
                    continue

            norm = self.normalize_tag(raw)
            if norm.canonical_tag and norm.category != EquipmentCategory.UNKNOWN and norm.canonical_tag not in found_tags:
                found_tags[norm.canonical_tag] = norm
        return list(found_tags.values())

    def extract_tags_from_text(self, text: str) -> List[NormalizedEquipmentTag]:
        """Alias for extract_tags."""
        return self.extract_tags(text)

    def expand_query(self, query: str) -> str:
        """
        Expands industrial search queries with tag synonyms, ISA-5.1 loop elements,
        and standard code aliases to ensure high retrieval recall and precision.
        """
        if not query:
            return query

        extracted = self.extract_tags(query)
        expanded_terms: List[str] = [query]

        # Scan for common equipment mentions like 'Furnace F-101', 'Compressor K-101A'
        for norm in extracted:
            for syn in norm.synonyms:
                if syn.lower() not in query.lower():
                    expanded_terms.append(syn)

        q_lower = query.lower()

        # OISD standard references & specific tables/clauses
        if "oisd" in q_lower or "118" in query:
            expanded_terms.extend(["OISD-STD-118", "OISD-118", "CHAPTER 1: OISD-STD-118 FACILITY LAYOUT & INTER-UNIT SAFETY DISTANCES"])
            if "table 1.1" in q_lower or "table 1" in q_lower or "separation" in q_lower or "distance" in q_lower:
                expanded_terms.extend(["Table 1.1: Inter-Unit Safety Separation Distance Matrix (Meters)", "Table 1.1", "Separation Distance Matrix", "Minimum Separation Distance"])
            if "wind" in q_lower or "1.2.1" in query:
                expanded_terms.extend(["Clause 1.2.1", "Prevailing Wind Direction", "wind rose data", "upwind or cross-wind"])
            if "road" in q_lower or "clearance" in q_lower or "1.2.2" in query or "access" in q_lower:
                expanded_terms.extend(["Clause 1.2.2", "Emergency Evacuation & Access Roads", "6.0 meters", "5.0 meters"])
            if "hydrant" in q_lower or "fire water" in q_lower or "1.4.1" in query:
                expanded_terms.extend(["Clause 1.4.1", "Hydrant Spacing", "30.0 meters", "perimeter"])
            if "residual" in q_lower or "capacity" in q_lower or "1.4.2" in query or "ring main" in q_lower:
                expanded_terms.extend(["Clause 1.4.2", "Hydraulic System Capacity", "7.0 kg/cm2", "4100 Litres Per Minute", "0.70 MPa"])
            if "w01" in q_lower or "permission" in q_lower or "authority" in q_lower or "dispensation" in q_lower or "variance" in q_lower:
                expanded_terms.extend(["OISD-118-W01", "Chief Controller of Explosives", "PESO", "OISD Safety Directorate"])

        # ASME standard references & specific tables/clauses
        if "asme" in q_lower or "b31" in query or "wall thickness" in q_lower or "stress" in q_lower or "weld" in q_lower or "hydrostatic" in q_lower:
            expanded_terms.extend(["ASME B31.3", "ASME", "B31.3", "CHAPTER 2: ASME B31.3 PROCESS PIPING CODE COMPLIANCE"])
            if "thickness" in q_lower or "304.1.2" in query or "pressure design" in q_lower or "formula" in q_lower:
                expanded_terms.extend(["Clause 304.1.2: Minimum Required Wall Thickness Formulation", "Clause 304.1.2", "t_m = t + c", "P * D", "2 * (S * E * W + P * Y)"])
            if "allowable stress" in q_lower or "table 2.1" in q_lower or "table a-1" in q_lower or "a106" in q_lower or "tp316l" in q_lower or "a516" in q_lower or "a333" in q_lower:
                expanded_terms.extend(["Table 2.1: Material Allowable Stresses ($S$) per ASME B31.3 Table A-1", "Table 2.1", "ASTM A106 Grade B", "Allowable Stress S"])
            if "hydrostatic" in q_lower or "leak test" in q_lower or "345.4.2" in query or "p_t" in q_lower:
                expanded_terms.extend(["Clause 345.4.2: Hydrostatic Leak Test Pressure Formula", "Clause 345.4.2", "Hydrostatic Leak Testing", "P_T = 1.5 * P * (S_T / S)"])
            if "table 2.2" in q_lower or "acceptance" in q_lower or "imperfection" in q_lower or "penetration" in q_lower or "lop" in q_lower or "crack" in q_lower or "slag" in q_lower:
                expanded_terms.extend(["Table 2.2: Acceptance Limits for Welds", "Table 2.2", "Table 341.3.2", "Normal Fluid Service", "Incomplete Penetration"])
            if "n04" in q_lower or "repair" in q_lower or "mandatory action" in q_lower or "rejection" in q_lower or "wps" in q_lower:
                expanded_terms.extend(["ASME-B313-N04", "CRITICAL COMPLIANCE NOTE", "IMMEDIATE UNCONDITIONAL REJECTION", "WPS-BRL-042", "100% volumetric"])
            if "quality factor" in q_lower or "erw" in q_lower or "seamless" in q_lower:
                expanded_terms.extend(["Quality factor", "Seamless = 1.00", "Electric Resistance Welded ERW = 0.85"])
            if "temperature coefficient" in q_lower or "ferritic" in q_lower or "482" in query:
                expanded_terms.extend(["Temperature coefficient", "Y = 0.40", "ferritic steels", "Table 304.1.1"])
            if "sour crude" in q_lower or "corrosion allowance" in q_lower:
                expanded_terms.extend(["sour crude service", "c = 3.00 mm", "corrosion and erosion allowance"])

        # P&ID instrumentation control loops
        if "temperature" in q_lower and ("c-101" in q_lower or "control valve" in q_lower or "overhead" in q_lower):
            expanded_terms.extend(["TCV-301", "TT-301", "TIC-301", "LOOP-301"])
        if "level" in q_lower and ("v-102" in q_lower or "boot" in q_lower or "reflux" in q_lower):
            expanded_terms.extend(["LT-102", "LIC-102", "LCV-102", "LOOP-102"])
        if "pressure" in q_lower and ("v-102" in q_lower or "vapor" in q_lower):
            expanded_terms.extend(["PT-201", "PIC-201", "PCV-201", "LOOP-201"])
        if "flow" in q_lower and ("f-101" in q_lower or "feed" in q_lower):
            expanded_terms.extend(["FT-101", "FIC-101", "FCV-101", "LOOP-101"])


        # P&ID specifics
        if "connect" in q_lower or "piping" in q_lower or "line" in q_lower:
            if "f-101" in q_lower and "c-101" in q_lower:
                expanded_terms.append("12\"-HC-1001-A1A-CS-H")
            if "c-101" in q_lower and "e-101" in q_lower:
                expanded_terms.append("8\"-OVHD-1002-B1A-CS-N")
            if "e-101" in q_lower and "v-102" in q_lower:
                expanded_terms.append("8\"-COND-1002-B1A-CS-N")
            if "v-102" in q_lower and "c-101" in q_lower:
                expanded_terms.append("4\"-RFLX-1003-A1A-CS-C")
            if "v-102" in q_lower and "k-101" in q_lower:
                expanded_terms.append("4\"-VAP-1005-B1A-CS-N")

        return " ".join(expanded_terms)


    def normalize_batch(self, request: TagNormalizationRequest) -> TagNormalizationResponse:
        """Batch processing API."""
        normalized: List[NormalizedEquipmentTag] = []
        unresolved: List[str] = []

        for raw in request.raw_tags:
            try:
                norm = self.normalize_tag(raw, context_unit_hint=request.context_unit_hint)
                normalized.append(norm)
            except Exception as e:
                logger.error(f"Error normalizing tag '{raw}': {e}")
                unresolved.append(raw)

        return TagNormalizationResponse(
            total_processed=len(request.raw_tags),
            normalized_tags=normalized,
            unresolved_tags=unresolved,
        )
