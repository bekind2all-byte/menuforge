# Contributing to MenuForge

Thanks for your interest! MenuForge aims to stay small, dependable and
genuinely useful for people who publish restaurant menus.

## Getting started

```bash
git clone https://github.com/bekind2all-byte/menuforge.git
cd menuforge
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
menuforge build examples/sample-menu.json -o /tmp/menu.pdf
```

## Guidelines

- **Keep the JSON format backwards compatible.** New fields should be
  optional; validation errors should name the exact JSON path.
- **Design changes need a render.** If you touch layout code, build the
  sample menu and eyeball every page — check thumbnails, dotted leaders,
  variant prices and that every page keeps the same size.
- **Add tests** for new validation rules and rendering behaviour.
- **No client data.** Examples and tests must use fictional restaurants,
  dishes and images only.
- Small, focused pull requests are easier to review than sweeping rewrites.

## Reporting bugs

Please include your menu JSON (or a minimal excerpt), the command you ran,
and what the PDF looked like versus what you expected.
