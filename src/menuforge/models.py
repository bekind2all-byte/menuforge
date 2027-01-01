"""Loading and validation of MenuForge menu documents.

A menu document is plain JSON (see ``examples/sample-menu.json``). Validation
collects every problem it can find and reports them together with JSON-style
paths such as ``categories[1].items[0].price`` so menu authors can fix their
file in one pass instead of playing whack-a-mole.
"""

from __future__ import annotations

import difflib
import json
import re
from pathlib import Path
from typing import Any

_HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
_URL = re.compile(r"^(https?://|tel:|mailto:)")

#: Accepted ``spice_level`` values, mildest first.
SPICE_LEVELS = ("none", "mild", "medium", "hot", "extra-hot")
#: Accepted ``item_type`` values. ``combo``/``deal`` items may list what
#: they bundle in ``includes``.
ITEM_TYPES = ("regular", "combo", "deal")

#: Every key MenuForge understands, per object. Anything else is almost
#: certainly a typo (``prcie``, ``spice_levl``, ``order-url``) that would
#: otherwise be silently ignored, dropping a price or a link from the
#: printed menu without any warning.
_KNOWN_KEYS = {
    "document": {"restaurant", "currency", "page", "theme", "categories"},
    "restaurant": {
        "name", "tagline", "city", "address", "phone", "website",
        "order_url", "catering_url", "maps_url", "credit",
    },
    "credit": {"text", "url"},
    "page": {"width", "height", "margin"},
    "theme": {"primary", "accent", "background", "text", "muted"},
    "category": {"name", "subtitle", "items"},
    "item": {
        "name", "description", "price", "variants", "image", "tags",
        "spice_level", "serving_size", "allergens", "item_type", "includes",
    },
    "variant": {"label", "price"},
}


def _unknown_key_errors(
    errors: list[str], obj: dict[str, Any], kind: str, path: str
) -> None:
    known = _KNOWN_KEYS[kind]
    for key in obj:
        if key not in known:
            close = difflib.get_close_matches(str(key), sorted(known), n=1)
            hint = f" — did you mean '{close[0]}'?" if close else ""
            where = f"{path}.{key}" if path else str(key)
            errors.append(f"{where}: unknown field{hint}")


class MenuValidationError(ValueError):
    """Raised when a menu document is structurally invalid."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__(
            "Invalid menu document:\n" + "\n".join(f"  - {e}" for e in errors)
        )


def load_menu(path: str | Path) -> dict[str, Any]:
    """Read a menu JSON file and return the validated document."""
    path = Path(path)
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise MenuValidationError([f"menu file not found: {path}"]) from None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise MenuValidationError(
            [f"{path}: not valid JSON ({exc.msg} at line {exc.lineno})"]
        ) from None
    return validate_menu(data)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_menu(data: Any) -> dict[str, Any]:
    """Validate a parsed menu document, returning it unchanged if valid."""
    errors: list[str] = []

    if not isinstance(data, dict):
        raise MenuValidationError(["document root must be a JSON object"])

    _unknown_key_errors(errors, data, "document", "")
    restaurant = data.get("restaurant")
    if not isinstance(restaurant, dict):
        errors.append("restaurant: required object with at least a 'name'")
        restaurant = {}
    elif not str(restaurant.get("name", "")).strip():
        errors.append("restaurant.name: required non-empty string")
    if isinstance(restaurant, dict):
        _unknown_key_errors(errors, restaurant, "restaurant", "restaurant")

    for key in ("order_url", "catering_url", "maps_url", "website"):
        value = restaurant.get(key)
        if value is not None and not (isinstance(value, str) and _URL.match(value)):
            errors.append(f"restaurant.{key}: must be an http(s) URL")

    credit = restaurant.get("credit")
    if credit is not None:
        if not isinstance(credit, dict) or not str(credit.get("text", "")).strip():
            errors.append("restaurant.credit: object with a 'text' field")
        elif credit.get("url") and not _URL.match(str(credit["url"])):
            errors.append("restaurant.credit.url: must be an http(s) URL")
        if isinstance(credit, dict):
            _unknown_key_errors(errors, credit, "credit", "restaurant.credit")

    page = data.get("page", {})
    if not isinstance(page, dict):
        errors.append("page: must be an object")
    else:
        _unknown_key_errors(errors, page, "page", "page")
        for key in ("width", "height", "margin"):
            if key in page and not (_is_number(page[key]) and page[key] > 0):
                errors.append(f"page.{key}: must be a positive number")

    theme = data.get("theme", {})
    if not isinstance(theme, dict):
        errors.append("theme: must be an object")
    else:
        _unknown_key_errors(errors, theme, "theme", "theme")
        for key, value in theme.items():
            if key in _KNOWN_KEYS["theme"] and not (
                isinstance(value, str) and _HEX_COLOR.match(value)
            ):
                errors.append(f"theme.{key}: must be a #rrggbb hex color")

    categories = data.get("categories")
    if not isinstance(categories, list) or not categories:
        errors.append("categories: required non-empty list")
        categories = []

    # Duplicate names are rejected (case-insensitively): the price-change
    # preview keys items by category + item name, so a duplicate would
    # silently shadow the earlier entry instead of being previewed.
    seen_categories: dict[str, int] = {}
    for ci, category in enumerate(categories):
        cpath = f"categories[{ci}]"
        if not isinstance(category, dict):
            errors.append(f"{cpath}: must be an object")
            continue
        _unknown_key_errors(errors, category, "category", cpath)
        category_name = str(category.get("name", "")).strip()
        if not category_name:
            errors.append(f"{cpath}.name: required non-empty string")
        elif category_name.lower() in seen_categories:
            errors.append(
                f"{cpath}.name: duplicate category '{category_name}' "
                f"(already used at categories[{seen_categories[category_name.lower()]}])"
            )
        else:
            seen_categories[category_name.lower()] = ci
        items = category.get("items")
        if not isinstance(items, list) or not items:
            errors.append(f"{cpath}.items: required non-empty list")
            continue
        seen_items: dict[str, int] = {}
        for ii, item in enumerate(items):
            ipath = f"{cpath}.items[{ii}]"
            if not isinstance(item, dict):
                errors.append(f"{ipath}: must be an object")
                continue
            _unknown_key_errors(errors, item, "item", ipath)
            item_name = str(item.get("name", "")).strip()
            if not item_name:
                errors.append(f"{ipath}.name: required non-empty string")
            elif item_name.lower() in seen_items:
                errors.append(
                    f"{ipath}.name: duplicate item '{item_name}' in this "
                    f"category (already used at "
                    f"{cpath}.items[{seen_items[item_name.lower()]}])"
                )
            else:
                seen_items[item_name.lower()] = ii
            has_price = "price" in item
            variants = item.get("variants")
            if has_price and variants:
                errors.append(f"{ipath}: use either 'price' or 'variants', not both")
            if has_price and not (_is_number(item["price"]) and item["price"] >= 0):
                errors.append(f"{ipath}.price: must be a non-negative number")
            if variants is not None:
                if not isinstance(variants, list) or not variants:
                    errors.append(f"{ipath}.variants: must be a non-empty list")
                else:
                    seen_labels: dict[str, int] = {}
                    for vi, variant in enumerate(variants):
                        vpath = f"{ipath}.variants[{vi}]"
                        if not isinstance(variant, dict):
                            errors.append(f"{vpath}: must be an object")
                            continue
                        _unknown_key_errors(errors, variant, "variant", vpath)
                        label = str(variant.get("label", "")).strip()
                        if not label:
                            errors.append(f"{vpath}.label: required (e.g. 'Half')")
                        elif label.lower() in seen_labels:
                            errors.append(
                                f"{vpath}.label: duplicate variant label "
                                f"'{label}' (already used at "
                                f"{ipath}.variants[{seen_labels[label.lower()]}])"
                            )
                        else:
                            seen_labels[label.lower()] = vi
                        if not (
                            _is_number(variant.get("price"))
                            and variant["price"] >= 0
                        ):
                            errors.append(
                                f"{vpath}.price: must be a non-negative number"
                            )
            if not has_price and not variants:
                errors.append(
                    f"{ipath}: needs a 'price' or a 'variants' list "
                    "(e.g. Half/Full)"
                )
            tags = item.get("tags")
            if tags is not None and not (
                isinstance(tags, list) and all(isinstance(t, str) for t in tags)
            ):
                errors.append(f"{ipath}.tags: must be a list of strings")
            spice = item.get("spice_level")
            if spice is not None and spice not in SPICE_LEVELS:
                errors.append(
                    f"{ipath}.spice_level: must be one of "
                    + ", ".join(SPICE_LEVELS)
                )
            serving = item.get("serving_size")
            if serving is not None and not str(serving).strip():
                errors.append(
                    f"{ipath}.serving_size: must be a non-empty string "
                    "(e.g. 'Serves 2-3')"
                )
            for key in ("allergens", "includes"):
                value = item.get(key)
                if value is not None and not (
                    isinstance(value, list)
                    and value
                    and all(isinstance(v, str) and v.strip() for v in value)
                ):
                    errors.append(
                        f"{ipath}.{key}: must be a non-empty list of strings"
                    )
            item_type = item.get("item_type", "regular")
            if item_type not in ITEM_TYPES:
                errors.append(
                    f"{ipath}.item_type: must be one of " + ", ".join(ITEM_TYPES)
                )
            elif item_type == "regular" and item.get("includes"):
                errors.append(
                    f"{ipath}.includes: only combo/deal items bundle other "
                    "items; set item_type to 'combo' or 'deal'"
                )

    if errors:
        raise MenuValidationError(errors)
    return data


def item_meta_line(item: dict[str, Any]) -> str:
    """One printable line from an item's structured fields, or ``""``.

    Combines ``item_type`` (combo/deal only), ``spice_level``,
    ``serving_size``, ``allergens`` and ``tags`` so the same JSON can drive
    a printed booklet and a mobile menu without free-text tags carrying
    structured facts.
    """
    parts: list[str] = []
    item_type = item.get("item_type", "regular")
    if item_type in ("combo", "deal"):
        parts.append(item_type.upper())
    spice = item.get("spice_level")
    if spice and spice != "none":
        parts.append(f"Spice: {spice.replace('-', ' ')}")
    if item.get("serving_size"):
        parts.append(str(item["serving_size"]).strip())
    if item.get("allergens"):
        parts.append("Contains: " + ", ".join(item["allergens"]))
    if item.get("tags"):
        parts.extend(str(t).upper() for t in item["tags"])
    return "  ·  ".join(parts)


def format_price(amount: float, currency: str = "") -> str:
    """Format a price with thousands separators, e.g. ``Rs 1,299``."""
    if float(amount).is_integer():
        text = f"{int(amount):,}"
    else:
        text = f"{amount:,.2f}"
    return f"{currency} {text}".strip()
