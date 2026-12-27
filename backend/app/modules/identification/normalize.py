"""Manufacturer and part-number normalization."""

from __future__ import annotations

import re

_NON_ALNUM = re.compile(r"[^A-Z0-9]+")
_WS = re.compile(r"\s+")

MANUFACTURER_ALIASES = {
    "ti": "texas instruments",
    "texas instruments incorporated": "texas instruments",
    "st": "stmicroelectronics",
    "st micro": "stmicroelectronics",
    "stmicro": "stmicroelectronics",
    "nxp semiconductors": "nxp",
    "infineon technologies": "infineon",
    "analog devices inc": "analog devices",
    "adi": "analog devices",
}


def normalize_part_number(part_number: str) -> str:
    text = part_number.strip().upper()
    text = text.replace(" ", "")
    return _NON_ALNUM.sub("", text)


def normalize_manufacturer(name: str) -> str:
    cleaned = _WS.sub(" ", name.strip().lower())
    cleaned = cleaned.replace(",", "").replace(".", "")
    return MANUFACTURER_ALIASES.get(cleaned, cleaned)
