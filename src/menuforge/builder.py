"""Render a validated menu document to a print-ready PDF.

Design notes
------------
* Every page uses exactly the same size (default 540x850 pt) so the PDF can
  be imposed booklet-style for print without scaling surprises.
* Dish rows show a thumbnail when the item has an ``image``. If a category
  mixes imaged and non-imaged items, missing images get an elegant plate
  placeholder so the column stays aligned (continuity matters on a menu).
  Categories with no images at all render as clean text-led rows.
* Cover and back pages carry invisible clickable link annotations for
  ordering, catering, maps, phone and designer credit when the JSON
  provides them.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from reportlab.lib.colors import HexColor, white
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas as pdf_canvas

from .models import format_price, item_meta_line, validate_menu

DEFAULT_PAGE_WIDTH = 540
DEFAULT_PAGE_HEIGHT = 850
DEFAULT_MARGIN = 42

_DEFAULT_THEME = {
    "primary": "#123524",   # deep green
    "accent": "#c9a227",    # gold
    "background": "#f7f1e3",  # cream
    "text": "#26221c",
    "muted": "#6f675a",
}

_THUMB_W = 76
_THUMB_H = 46
_THUMB_GAP = 14
_PRICE_W = 118


class _MenuRenderer:
    def __init__(
        self,
        data: dict[str, Any],
        output: Path,
        base_dir: Path,
        page_width: float | None = None,
        page_height: float | None = None,
    ):
        self.data = data
        self.base_dir = base_dir
        page = data.get("page", {})
        self.width = float(page_width or page.get("width", DEFAULT_PAGE_WIDTH))
        self.height = float(page_height or page.get("height", DEFAULT_PAGE_HEIGHT))
        self.margin = float(page.get("margin", DEFAULT_MARGIN))
        theme = {**_DEFAULT_THEME, **data.get("theme", {})}
        self.primary = HexColor(theme["primary"])
        self.accent = HexColor(theme["accent"])
        self.background = HexColor(theme["background"])
        self.text = HexColor(theme["text"])
        self.muted = HexColor(theme["muted"])
        self.currency = str(data.get("currency", ""))
        self.restaurant = data["restaurant"]
        self.canvas = pdf_canvas.Canvas(
            str(output), pagesize=(self.width, self.height)
        )
        self.canvas.setTitle(f"{self.restaurant['name']} — Menu")
        self.canvas.setAuthor("MenuForge")
        self.canvas.setSubject("Restaurant menu")

    # -- helpers ---------------------------------------------------------
    def _resolve_image(self, item: dict[str, Any]) -> Path | None:
        image = item.get("image")
        if not image:
            return None
        path = Path(image)
        if not path.is_absolute():
            path = self.base_dir / path
        return path if path.is_file() else None

    def _wrap(self, text: str, font: str, size: float, max_width: float) -> list[str]:
        lines: list[str] = []
        for paragraph in str(text).split("\n"):
            words = paragraph.split()
            if not words:
                continue
            line = words[0]
            for word in words[1:]:
                trial = f"{line} {word}"
                if stringWidth(trial, font, size) <= max_width:
                    line = trial
                else:
                    lines.append(line)
                    line = word
            lines.append(line)
        return lines

    def _spaced(self, text: str, x: float, y: float, font: str, size: float,
                tracking: float = 2.2) -> None:
        """Draw centred, letter-spaced uppercase text (eyebrow labels)."""
        text = text.upper()
        width = stringWidth(text, font, size) + tracking * max(len(text) - 1, 0)
        self.canvas.saveState()
        obj = self.canvas.beginText(x - width / 2, y)
        obj.setFont(font, size)
        obj.setCharSpace(tracking)
        obj.textOut(text)
        self.canvas.drawText(obj)
        self.canvas.restoreState()

    def _link(self, url: str | None, x: float, y: float, w: float, h: float) -> None:
        if url:
            self.canvas.linkURL(url, (x, y, x + w, y + h), relative=0)

    # -- cover / back ----------------------------------------------------
    def _dark_page_frame(self) -> None:
        c = self.canvas
        c.setFillColor(self.primary)
        c.rect(0, 0, self.width, self.height, stroke=0, fill=1)
        c.setStrokeColor(self.accent)
        c.setLineWidth(1.2)
        c.roundRect(22, 22, self.width - 44, self.height - 44, 10, stroke=1, fill=0)
        c.setLineWidth(0.5)
        c.roundRect(28, 28, self.width - 56, self.height - 56, 8, stroke=1, fill=0)

    def draw_cover(self) -> None:
        c = self.canvas
        r = self.restaurant
        self._dark_page_frame()
        cx = self.width / 2

        # Decorative plate motif.
        cy = self.height - 300
        c.setStrokeColor(self.accent)
        for radius, lw in ((86, 1.4), (68, 0.7), (44, 0.7)):
            c.setLineWidth(lw)
            c.circle(cx, cy, radius, stroke=1, fill=0)
        c.setFillColor(self.accent)
        c.setFont("Times-Italic", 15)
        c.drawCentredString(cx, cy - 5, "est. with flavour")

        if r.get("city"):
            c.setFillColor(self.accent)
            self._spaced(str(r["city"]), cx, self.height - 96, "Helvetica", 11)
        c.setFillColor(white)
        name = str(r["name"])
        size = 44
        while stringWidth(name, "Times-Bold", size) > self.width - 110 and size > 20:
            size -= 2
        c.setFont("Times-Bold", size)
        c.drawCentredString(cx, self.height - 150, name)
        if r.get("tagline"):
            c.setFillColor(self.accent)
            c.setFont("Times-Italic", 16)
            c.drawCentredString(cx, self.height - 182, str(r["tagline"]))

        c.setFillColor(white)
        self._spaced("Menu", cx, 250, "Helvetica-Bold", 15, tracking=6)
        c.setStrokeColor(self.accent)
        c.setLineWidth(1)
        c.line(cx - 60, 232, cx + 60, 232)

        # Clickable footer links.
        c.setFont("Helvetica", 12.5)
        links = []
        if r.get("order_url"):
            links.append(("Order online", r["order_url"]))
        if r.get("catering_url"):
            links.append(("Events & catering", r["catering_url"]))
        if links:
            gap = 34
            widths = [stringWidth(t, "Helvetica", 12.5) for t, _ in links]
            total = sum(widths) + gap * (len(links) - 1)
            x = cx - total / 2
            y = 120
            for (label, url), w in zip(links, widths):
                c.setFillColor(white)
                c.drawString(x, y, label)
                c.setStrokeColor(self.accent)
                c.setLineWidth(0.7)
                c.line(x, y - 4, x + w, y - 4)
                self._link(url, x - 4, y - 8, w + 8, 24)
                x += w + gap
        c.showPage()

    def draw_back(self) -> None:
        c = self.canvas
        r = self.restaurant
        self._dark_page_frame()
        cx = self.width / 2
        y = self.height - 170

        c.setFillColor(self.accent)
        self._spaced(str(r["name"]), cx, y + 58, "Helvetica", 11)
        c.setFillColor(white)
        c.setFont("Times-Bold", 36)
        c.drawCentredString(cx, y, "Order online")
        c.setFont("Helvetica", 12.5)
        c.setFillColor(HexColor("#e8e0cd"))
        c.drawCentredString(cx, y - 34, "Tap a link below, or visit us in person.")
        y -= 96

        website = r.get("website") or r.get("order_url")
        if website:
            label = website.replace("https://", "").replace("http://", "").rstrip("/")
            c.setFillColor(self.accent)
            c.setFont("Helvetica-Bold", 16)
            c.drawCentredString(cx, y, label)
            w = stringWidth(label, "Helvetica-Bold", 16)
            self._link(website, cx - w / 2 - 6, y - 8, w + 12, 28)
            y -= 64

        if r.get("address"):
            c.setFillColor(white)
            c.setFont("Helvetica", 12.5)
            lines = self._wrap(str(r["address"]), "Helvetica", 12.5, self.width - 150)
            top = y
            for line in lines:
                c.drawCentredString(cx, y, line)
                y -= 19
            if r.get("maps_url"):
                self._link(r["maps_url"], self.margin, y, self.width - 2 * self.margin,
                           top - y + 16)
            y -= 22

        if r.get("phone"):
            phone = str(r["phone"])
            c.setFillColor(white)
            c.setFont("Helvetica-Bold", 15)
            c.drawCentredString(cx, y, phone)
            w = stringWidth(phone, "Helvetica-Bold", 15)
            digits = "".join(ch for ch in phone if ch.isdigit() or ch == "+")
            self._link(f"tel:{digits}", cx - w / 2 - 6, y - 8, w + 12, 28)
            y -= 40

        if r.get("catering_url"):
            c.setFillColor(HexColor("#e8e0cd"))
            c.setFont("Helvetica", 12.5)
            c.drawCentredString(cx, y, "Events & catering")
            w = stringWidth("Events & catering", "Helvetica", 12.5)
            self._link(r["catering_url"], cx - w / 2 - 6, y - 8, w + 12, 26)

        credit = r.get("credit")
        if credit:
            c.setFillColor(HexColor("#cfc6ae"))
            c.setFont("Helvetica", 10.5)
            c.drawCentredString(cx, 104, "Menu design by")
            c.setFillColor(white)
            c.setFont("Helvetica-Bold", 13)
            label = str(credit["text"])
            c.drawCentredString(cx, 82, label)
            if credit.get("url"):
                w = stringWidth(label, "Helvetica-Bold", 13)
                self._link(credit["url"], cx - w / 2 - 6, 74, w + 12, 26)
        c.showPage()

    # -- category pages --------------------------------------------------
    def _page_background(self) -> None:
        c = self.canvas
        c.setFillColor(self.background)
        c.rect(0, 0, self.width, self.height, stroke=0, fill=1)
        # Footer: restaurant name + page furniture.
        c.setFillColor(self.muted)
        self._spaced(str(self.restaurant["name"]), self.width / 2, 30,
                     "Helvetica", 8, tracking=2.6)

    def _category_header(self, category: dict[str, Any], continued: bool) -> float:
        c = self.canvas
        self._page_background()
        cx = self.width / 2
        c.setFillColor(self.accent)
        self._spaced(str(self.restaurant["name"]), cx, self.height - 54,
                     "Helvetica", 9)
        title = str(category["name"]) + (" (continued)" if continued else "")
        c.setFillColor(self.primary)
        size = 30
        while stringWidth(title, "Times-Bold", size) > self.width - 100 and size > 16:
            size -= 2
        c.setFont("Times-Bold", size)
        c.drawCentredString(cx, self.height - 92, title)
        c.setStrokeColor(self.accent)
        c.setLineWidth(1.1)
        c.line(cx - 46, self.height - 106, cx + 46, self.height - 106)
        y = self.height - 132
        if category.get("subtitle") and not continued:
            c.setFillColor(self.muted)
            c.setFont("Times-Italic", 12)
            c.drawCentredString(cx, y, str(category["subtitle"]))
            y -= 26
        return y

    def _thumbnail(self, item: dict[str, Any], x: float, y_top: float) -> None:
        """Draw a dish thumbnail (or plate placeholder) with top edge y_top."""
        c = self.canvas
        y = y_top - _THUMB_H
        image = self._resolve_image(item)
        c.saveState()
        clip = c.beginPath()
        clip.roundRect(x, y, _THUMB_W, _THUMB_H, 7)
        c.clipPath(clip, stroke=0, fill=0)
        if image is not None:
            reader = ImageReader(str(image))
            iw, ih = reader.getSize()
            scale = max(_THUMB_W / iw, _THUMB_H / ih)
            dw, dh = iw * scale, ih * scale
            c.drawImage(reader, x + (_THUMB_W - dw) / 2, y + (_THUMB_H - dh) / 2,
                        width=dw, height=dh, mask="auto")
        else:
            c.setFillColor(self.primary)
            c.rect(x, y, _THUMB_W, _THUMB_H, stroke=0, fill=1)
            c.setStrokeColor(self.accent)
            c.setLineWidth(1)
            c.circle(x + _THUMB_W / 2, y + _THUMB_H / 2, 15, stroke=1, fill=0)
            c.setLineWidth(0.6)
            c.circle(x + _THUMB_W / 2, y + _THUMB_H / 2, 9, stroke=1, fill=0)
        c.restoreState()
        c.setStrokeColor(self.accent)
        c.setLineWidth(0.6)
        c.roundRect(x, y, _THUMB_W, _THUMB_H, 7, stroke=1, fill=0)

    def _item_layout(self, item: dict[str, Any], text_width: float):
        """Return (name_lines, desc_lines, price_lines, row_height)."""
        name_lines = self._wrap(str(item["name"]), "Helvetica-Bold", 12.5, text_width)
        desc_lines: list[str] = []
        if item.get("description"):
            desc_lines = self._wrap(
                str(item["description"]), "Helvetica", 9.5, text_width
            )
        if item.get("includes"):
            desc_lines.extend(
                self._wrap(
                    "Includes: " + ", ".join(item["includes"]),
                    "Helvetica",
                    9.5,
                    text_width,
                )
            )
        meta = item_meta_line(item)
        if meta:
            desc_lines.extend(self._wrap(meta, "Helvetica", 9.5, text_width))
        if item.get("variants"):
            price_lines = [
                f"{v['label']}  {format_price(v['price'], self.currency)}"
                for v in item["variants"]
            ]
        else:
            price_lines = [format_price(item["price"], self.currency)]
        text_h = len(name_lines) * 16 + len(desc_lines) * 13
        price_h = len(price_lines) * 16
        row_h = max(text_h, price_h, _THUMB_H) + 20
        return name_lines, desc_lines, price_lines, row_h

    def draw_category(self, category: dict[str, Any]) -> None:
        c = self.canvas
        items = category["items"]
        has_images = any(self._resolve_image(i) for i in items)
        text_x = self.margin + (_THUMB_W + _THUMB_GAP if has_images else 0)
        price_x = self.width - self.margin - _PRICE_W
        text_width = price_x - text_x - 12

        y = self._category_header(category, continued=False)
        bottom = self.margin + 26
        for index, item in enumerate(items):
            name_lines, desc_lines, price_lines, row_h = self._item_layout(
                item, text_width
            )
            if y - row_h < bottom:
                c.showPage()
                y = self._category_header(category, continued=True)
            top = y
            if has_images:
                self._thumbnail(item, self.margin, top)
            ty = top - 13
            c.setFillColor(self.text)
            c.setFont("Helvetica-Bold", 12.5)
            for line in name_lines:
                c.drawString(text_x, ty, line)
                ty -= 16
            c.setFillColor(self.muted)
            c.setFont("Helvetica", 9.5)
            for line in desc_lines:
                c.drawString(text_x, ty, line)
                ty -= 13
            # Dotted leader between name and price.
            name_w = stringWidth(name_lines[0], "Helvetica-Bold", 12.5)
            leader_start = text_x + name_w + 8
            if leader_start < price_x - 6:
                c.setStrokeColor(HexColor("#cbbf9f"))
                c.setLineWidth(0.7)
                c.setDash(1, 3)
                c.line(leader_start, top - 13, price_x - 6, top - 13)
                c.setDash()
            py = top - 13
            c.setFillColor(self.primary)
            c.setFont("Helvetica-Bold", 12)
            for line in price_lines:
                c.drawRightString(self.width - self.margin, py, line)
                py -= 16
            y = top - row_h
            if index < len(items) - 1:
                c.setStrokeColor(HexColor("#e2d7bd"))
                c.setLineWidth(0.6)
                c.line(text_x, y + 8, self.width - self.margin, y + 8)
        c.showPage()

    def render(self) -> None:
        self.draw_cover()
        for category in self.data["categories"]:
            self.draw_category(category)
        self.draw_back()
        self.canvas.save()


def build_menu(
    data: dict[str, Any],
    output: str | Path,
    base_dir: str | Path | None = None,
    page_width: float | None = None,
    page_height: float | None = None,
) -> Path:
    """Validate ``data`` and render it to ``output`` (a PDF path).

    Relative dish-image paths are resolved against ``base_dir`` (defaults to
    the current working directory). Missing image files never fail the build:
    the row falls back to a plate placeholder.
    """
    validate_menu(data)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    renderer = _MenuRenderer(
        data,
        output,
        Path(base_dir) if base_dir else Path.cwd(),
        page_width=page_width,
        page_height=page_height,
    )
    renderer.render()
    return output
