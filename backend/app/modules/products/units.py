"""Unit normalization and conversion utilities for retail products (piece, kg, g, L, ml, m, box, custom)."""
from __future__ import annotations

from decimal import Decimal
from typing import Dict, Tuple

from app.core.exceptions import ValidationError

UNIT_ALIASES: Dict[str, str] = {
    "pc": "piece",
    "pcs": "piece",
    "piece": "piece",
    "pieces": "piece",
    "unit": "piece",
    "pkt": "packet",
    "pack": "packet",
    "packet": "packet",
    "packets": "packet",
    "kg": "kg",
    "kilo": "kg",
    "kilogram": "kg",
    "kilograms": "kg",
    "g": "g",
    "gm": "g",
    "gms": "g",
    "gram": "g",
    "grams": "g",
    "l": "l",
    "ltr": "l",
    "litre": "l",
    "liter": "l",
    "litres": "l",
    "liters": "l",
    "ml": "ml",
    "millilitre": "ml",
    "milliliter": "ml",
    "m": "m",
    "mtr": "m",
    "metre": "m",
    "meter": "m",
    "cm": "cm",
    "box": "box",
    "boxes": "box",
    "dozen": "dozen",
}

# Maps compatible units to a common base and multiplier to that base.
COMPATIBLE_CONVERSIONS: Dict[str, Tuple[str, Decimal]] = {
    "kg": ("g", Decimal("1000")),
    "g": ("g", Decimal("1")),
    "l": ("ml", Decimal("1000")),
    "ml": ("ml", Decimal("1")),
    "m": ("cm", Decimal("100")),
    "cm": ("cm", Decimal("1")),
    "dozen": ("piece", Decimal("12")),
    "piece": ("piece", Decimal("1")),
}


def normalize_unit(unit: str) -> str:
    cleaned = (unit or "piece").strip().lower()
    return UNIT_ALIASES.get(cleaned, cleaned)


def convert_quantity(quantity: Decimal, from_unit: str, to_unit: str) -> Decimal:
    src = normalize_unit(from_unit)
    dst = normalize_unit(to_unit)
    if src == dst:
        return quantity
    src_info = COMPATIBLE_CONVERSIONS.get(src)
    dst_info = COMPATIBLE_CONVERSIONS.get(dst)
    if src_info and dst_info and src_info[0] == dst_info[0]:
        base_qty = quantity * src_info[1]
        return (base_qty / dst_info[1]).quantize(Decimal("0.001"))
    raise ValidationError(
        f"Cannot convert unit '{from_unit}' to '{to_unit}'.",
        code="incompatible_units",
        details={"from_unit": from_unit, "to_unit": to_unit},
    )
