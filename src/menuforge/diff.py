"""Price-change preview: compare two menu documents before reprinting.

Suggested by zubairSEO12 in Discussion #1: when prices change, a restaurant
wants to see exactly what changed before paying for a reprint. ``diff``
compares the old and new JSON and lists added/removed items plus every
price move (single prices and Half/Full-style variants), with the
percentage change so a typo like 249 -> 2499 stands out immediately.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .models import format_price


@dataclass
class PriceChange:
    category: str
    item: str
    variant: str | None  # None for a single-price item
    old_price: float
    new_price: float

    @property
    def percent(self) -> float | None:
        if self.old_price == 0:
            return None
        return (self.new_price - self.old_price) / self.old_price * 100


@dataclass
class MenuDiff:
    added: list[str] = field(default_factory=list)    # "Category / Item"
    removed: list[str] = field(default_factory=list)  # "Category / Item"
    price_changes: list[PriceChange] = field(default_factory=list)

    @property
    def has_changes(self) -> bool:
        return bool(self.added or self.removed or self.price_changes)


def _index(menu: dict[str, Any]) -> dict[tuple[str, str], tuple[str, str, dict]]:
    """Map (category, item) case-insensitively to display names + item."""
    indexed: dict[tuple[str, str], tuple[str, str, dict]] = {}
    for category in menu.get("categories", []):
        cat_name = str(category.get("name", "")).strip()
        for item in category.get("items", []):
            item_name = str(item.get("name", "")).strip()
            indexed[(cat_name.lower(), item_name.lower())] = (
                cat_name,
                item_name,
                item,
            )
    return indexed


def _prices(item: dict[str, Any]) -> dict[str | None, float]:
    if item.get("variants"):
        return {
            str(v.get("label", "")).strip(): float(v["price"])
            for v in item["variants"]
        }
    if "price" in item:
        return {None: float(item["price"])}
    return {}


def compare_menus(old: dict[str, Any], new: dict[str, Any]) -> MenuDiff:
    """Compare two validated menu documents, item by item."""
    old_index, new_index = _index(old), _index(new)
    diff = MenuDiff()
    for key in sorted(new_index.keys() - old_index.keys()):
        cat, name, _ = new_index[key]
        diff.added.append(f"{cat} / {name}")
    for key in sorted(old_index.keys() - new_index.keys()):
        cat, name, _ = old_index[key]
        diff.removed.append(f"{cat} / {name}")
    for key in sorted(old_index.keys() & new_index.keys()):
        cat, name, new_item = new_index[key]
        old_prices = _prices(old_index[key][2])
        new_prices = _prices(new_item)
        for variant in sorted(
            set(old_prices) | set(new_prices), key=lambda v: (v is not None, v or "")
        ):
            old_price, new_price = old_prices.get(variant), new_prices.get(variant)
            if old_price is None or new_price is None or old_price == new_price:
                # A variant appearing/disappearing is a menu restructure,
                # not a price move; only same-variant moves are previewed.
                continue
            diff.price_changes.append(
                PriceChange(cat, name, variant, old_price, new_price)
            )
    return diff


def format_diff(diff: MenuDiff, currency: str = "", *, markdown: bool = False) -> str:
    """Render a MenuDiff as plain text (default) or Markdown for sharing."""
    if not diff.has_changes:
        return "No item or price changes."
    lines: list[str] = []
    if markdown:
        lines.append("## Menu changes")
    if diff.price_changes:
        lines.append("### Price changes" if markdown else "Price changes:")
        for change in diff.price_changes:
            label = change.item + (f" ({change.variant})" if change.variant else "")
            pct = (
                f" ({change.percent:+.1f}%)" if change.percent is not None else ""
            )
            arrow = (
                f"{format_price(change.old_price, currency)} -> "
                f"{format_price(change.new_price, currency)}{pct}"
            )
            lines.append(
                f"- **{change.category} / {label}**: {arrow}"
                if markdown
                else f"  {change.category} / {label}: {arrow}"
            )
    for title, entries in (("Added items", diff.added), ("Removed items", diff.removed)):
        if entries:
            lines.append(f"### {title}" if markdown else f"{title}:")
            lines.extend(f"- {e}" if markdown else f"  {e}" for e in entries)
    return "\n".join(lines)
