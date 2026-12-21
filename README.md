# MenuForge

**Turn a structured restaurant menu (JSON) into an elegant, print-ready menu PDF.**

MenuForge is a small Python tool for restaurant owners, menu designers and
developers who maintain menus as data instead of dragging text boxes around a
design tool every time a price changes. Describe the menu once in JSON —
categories, dishes, descriptions, prices, half/full variants, photos — and
MenuForge renders a consistent, premium-looking PDF with a cover page,
category pages and a back page with clickable ordering links.

## Features

- **Data-driven menus** — one JSON file is the single source of truth for
  items, prices and sequence. Change a price, rebuild, done.
- **Elegant default theme** — deep green, cream and gold with serif titles,
  dotted price leaders and dish thumbnail rows. Colours are configurable.
- **Dish thumbnails with continuity** — items with an `image` get a rounded
  thumbnail; items without one in the same category get a tasteful plate
  placeholder so the column never breaks alignment. Missing image files
  never fail the build.
- **Half / full variants** — or any labelled price variants
  (`Small`/`Large`, `Single`/`Family`, …).
- **Clickable links** — cover and back page link annotations for
  *Order online*, *Events & catering*, website, Google Maps address,
  tap-to-call phone and designer credit.
- **Uniform page size** — every page is exactly the same size
  (default 540×850 pt, configurable), ready for booklet-style printing.
- **Helpful validation** — all problems in your JSON are reported together
  with paths like `categories[1].items[0].price`.
- **Library + CLI** — use it from the terminal or import `build_menu`.

## Installation

```bash
pip install menuforge        # once published
# or, from a clone:
git clone https://github.com/bekind2all-byte/menuforge.git
cd menuforge
pip install -e .
```

Requires Python 3.10+. Dependencies: `reportlab`, `Pillow`.

## Quick start

```bash
menuforge build examples/sample-menu.json -o menu.pdf
```

That renders the fictional *Olive & Ember* sample menu to `menu.pdf`.
Validate a file
without building:

```bash
menuforge build my-menu.json --validate-only
```

Override the page size (points) if your printer wants something else:

```bash
menuforge build my-menu.json -o menu.pdf --page-width 595 --page-height 842  # A4
```

## Menu JSON format

```json
{
  "restaurant": {
    "name": "Olive & Ember",
    "tagline": "Wood-fired kitchen & garden café",
    "city": "Lahore",
    "address": "12 Garden Avenue, Gulberg III, Lahore",
    "phone": "+92 300 1234567",
    "website": "https://example.com/menu",
    "order_url": "https://example.com/menu",
    "catering_url": "https://example.com/catering",
    "maps_url": "https://maps.example.com/olive-and-ember",
    "credit": { "text": "www.example.com", "url": "https://example.com" }
  },
  "currency": "Rs",
  "page": { "width": 540, "height": 850, "margin": 42 },
  "theme": {
    "primary": "#123524",
    "accent": "#c9a227",
    "background": "#f7f1e3",
    "text": "#26221c",
    "muted": "#6f675a"
  },
  "categories": [
    {
      "name": "Mains",
      "subtitle": "From the wood-fired oven",
      "items": [
        {
          "name": "Grilled Salmon",
          "description": "Charred lemon, herb butter, seasonal vegetables",
          "price": 2499,
          "image": "images/grilled-salmon.png"
        },
        {
          "name": "Ember Chicken Karahi",
          "description": "Tomato, green chilli, ginger, fresh coriander",
          "variants": [
            { "label": "Half", "price": 1299 },
            { "label": "Full", "price": 2399 }
          ],
          "tags": ["spicy"]
        }
      ]
    }
  ]
}
```

Notes:

- `image` paths are resolved relative to the JSON file.
- Each item needs either `price` or a `variants` list.
- `tags` (e.g. `vegan`, `gluten-free`) print as a small line under the
  description.
- Everything except `restaurant.name` and `categories` is optional; links
  only appear for URLs you provide.

## Python API

```python
from menuforge import build_menu, load_menu

data = load_menu("my-menu.json")          # validates, raises MenuValidationError
build_menu(data, "menu.pdf", base_dir=".")  # base_dir resolves image paths
```

## Development

```bash
pip install -e ".[dev]"
pytest
```

## Roadmap

- More themes and a theme gallery
- QR code generation for the back page
- Two-column category layout for long menus
- YAML input support

Contributions welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).

## About the author

Created by [Shakir Manzoor](https://shakirmanzoor.com) — a Karachi-based
photographer and filmmaker working in AI product photography & video,
studio product photography, cinemagraphs and campaign imagery. MenuForge
grew out of designing restaurant menus in that work; you can see more of
it at [shakirmanzoor.com](https://shakirmanzoor.com).

## License

[MIT](LICENSE)
