"""MenuForge: structured restaurant menus in, print-ready PDFs out."""

from .builder import build_menu
from .diff import MenuDiff, PriceChange, compare_menus, format_diff
from .models import MenuValidationError, load_menu, validate_menu

__version__ = "0.1.0"

__all__ = [
    "MenuValidationError",
    "MenuDiff",
    "PriceChange",
    "build_menu",
    "compare_menus",
    "format_diff",
    "load_menu",
    "validate_menu",
    "__version__",
]
