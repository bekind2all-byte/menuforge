# Changelog

All notable changes to MenuForge are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### Fixed

- Validation now rejects unknown or misspelled fields at every level
  (document, restaurant, credit, page, theme, category, item, variant),
  with a did-you-mean hint such as `prcie` → “did you mean 'price'?”.
  A typo previously passed validation and was silently ignored, dropping
  a price, a spice level or an ordering link from the printed menu.
- Validation now rejects duplicate category names, duplicate item names
  within a category and duplicate variant labels (case-insensitively).
  Duplicates previously passed validation and silently shadowed each
  other in `menuforge diff`, which keys items by category + item name,
  so a price change on the shadowed entry would never be previewed.

### Added

- Structured item fields — `spice_level`, `serving_size` and `allergens` —
  validated and printed as one meta line, so the same JSON can drive a
  printed booklet and a mobile menu. Suggested by zubairSEO12 in
  Discussion #1.
- `item_type` (`regular`/`combo`/`deal`) with an `includes` bundle list
  for combo and deal items.
- Price-change preview: `menuforge diff old.json new.json` (plus
  `--markdown` / `--check`) and `compare_menus` / `format_diff` in the
  Python API — added/removed items and every price move with its
  percentage change, before reprinting. Suggested by zubairSEO12 in
  Discussion #1.

## [0.1.0] - 2026-12-22

### Added

- JSON menu format with categories, items, descriptions, tags, single prices
  and labelled price variants (Half/Full, Small/Large, …).
- Elegant deep-green/cream/gold PDF theme with cover page, category pages
  and back page.
- Dish thumbnail rows with plate placeholders for missing images, so mixed
  categories keep a consistent column.
- Clickable link annotations: order online, events & catering, website,
  maps address, tap-to-call phone and designer credit.
- Uniform, configurable page size (default 540×850 pt) for booklet printing.
- `menuforge build` CLI with `--validate-only` and page-size overrides.
- Validation that reports every problem with its JSON path.
- Fictional *Olive & Ember* example menu with sample PDF and screenshot.
