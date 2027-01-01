import copy
import re

import pytest

from menuforge import MenuValidationError, build_menu, validate_menu
from menuforge.cli import main
from menuforge.models import format_price

SAMPLE = {
    "restaurant": {
        "name": "Test Kitchen",
        "city": "Karachi",
        "address": "1 Test Street, Karachi",
        "phone": "+92 300 0000000",
        "website": "https://example.com/menu",
        "order_url": "https://example.com/menu",
        "catering_url": "https://example.com/catering",
        "maps_url": "https://maps.example.com/test",
        "credit": {"text": "www.example.com", "url": "https://example.com"},
    },
    "currency": "Rs",
    "categories": [
        {
            "name": "Mains",
            "items": [
                {"name": "Soup", "description": "Hot and sour", "price": 249},
                {
                    "name": "Karahi",
                    "variants": [
                        {"label": "Half", "price": 1200},
                        {"label": "Full", "price": 2200},
                    ],
                    "image": "images/does-not-exist.png",
                },
            ],
        }
    ],
}


def test_format_price():
    assert format_price(1299, "Rs") == "Rs 1,299"
    assert format_price(99) == "99"
    assert format_price(10.5, "$") == "$ 10.50"


def test_valid_menu_passes():
    assert validate_menu(copy.deepcopy(SAMPLE))["restaurant"]["name"] == "Test Kitchen"


def test_validation_collects_helpful_errors():
    bad = copy.deepcopy(SAMPLE)
    del bad["restaurant"]["name"]
    bad["categories"][0]["items"][0]["price"] = -5
    bad["categories"][0]["items"][1]["variants"][0].pop("label")
    with pytest.raises(MenuValidationError) as excinfo:
        validate_menu(bad)
    message = str(excinfo.value)
    assert "restaurant.name" in message
    assert "categories[0].items[0].price" in message
    assert "categories[0].items[1].variants[0].label" in message


def test_item_needs_price_or_variants():
    bad = copy.deepcopy(SAMPLE)
    del bad["categories"][0]["items"][0]["price"]
    with pytest.raises(MenuValidationError, match="price.*variants"):
        validate_menu(bad)


def test_build_pdf_uniform_pages_and_links(tmp_path):
    output = tmp_path / "menu.pdf"
    build_menu(copy.deepcopy(SAMPLE), output, base_dir=tmp_path)
    raw = output.read_bytes()
    assert raw.startswith(b"%PDF")
    boxes = re.findall(rb"/MediaBox \[ 0 0 ([\d.]+) ([\d.]+) \]", raw)
    assert len(boxes) == 3  # cover + 1 category + back
    assert len(set(boxes)) == 1  # uniform page size for booklet printing
    assert boxes[0] == (b"540", b"850")
    for uri in (
        b"https://example.com/menu",
        b"https://example.com/catering",
        b"https://maps.example.com/test",
        b"tel:+923000000000",
    ):
        assert uri in raw


def test_build_custom_page_size(tmp_path):
    output = tmp_path / "a4.pdf"
    build_menu(copy.deepcopy(SAMPLE), output, page_width=595, page_height=842)
    boxes = re.findall(rb"/MediaBox \[ 0 0 ([\d.]+) ([\d.]+) \]", output.read_bytes())
    assert set(boxes) == {(b"595", b"842")}


def test_missing_image_is_graceful(tmp_path):
    # SAMPLE references a non-existent image; build must still succeed.
    output = build_menu(copy.deepcopy(SAMPLE), tmp_path / "menu.pdf", base_dir=tmp_path)
    assert output.is_file() and output.stat().st_size > 1000


def test_cli_build_and_validate(tmp_path, capsys):
    import json

    source = tmp_path / "menu.json"
    source.write_text(json.dumps(SAMPLE), encoding="utf-8")
    assert main(["build", str(source), "--validate-only"]) == 0
    output = tmp_path / "out.pdf"
    assert main(["build", str(source), "-o", str(output)]) == 0
    assert output.is_file()
    assert "Wrote" in capsys.readouterr().out


def test_cli_invalid_input_exit_code(tmp_path):
    source = tmp_path / "bad.json"
    source.write_text('{"restaurant": {}}', encoding="utf-8")
    assert main(["build", str(source)]) == 2


def test_structured_fields_and_combo_item():
    from menuforge.models import item_meta_line

    data = copy.deepcopy(SAMPLE)
    karahi = data["categories"][0]["items"][1]
    karahi.update(
        spice_level="hot",
        serving_size="Serves 2-3",
        allergens=["dairy"],
        tags=["chef-special"],
    )
    data["categories"][0]["items"].append(
        {
            "name": "Family Deal",
            "item_type": "deal",
            "includes": ["Karahi (Full)", "4 Naan", "1.5L Drink"],
            "price": 2999,
        }
    )
    validate_menu(data)
    assert item_meta_line(karahi) == (
        "Spice: hot  ·  Serves 2-3  ·  Contains: dairy  ·  CHEF-SPECIAL"
    )
    assert item_meta_line(data["categories"][0]["items"][2]) == "DEAL"


def test_structured_field_validation_errors():
    bad = copy.deepcopy(SAMPLE)
    item = bad["categories"][0]["items"][0]
    item.update(
        spice_level="volcano",
        serving_size="  ",
        allergens="peanuts",
        item_type="regular",
        includes=["Naan"],
    )
    with pytest.raises(MenuValidationError) as excinfo:
        validate_menu(bad)
    message = str(excinfo.value)
    for field in ("spice_level", "serving_size", "allergens", "includes"):
        assert field in message


def test_diff_previews_price_changes():
    from menuforge import compare_menus, format_diff

    new = copy.deepcopy(SAMPLE)
    new["categories"][0]["items"][0]["price"] = 299          # Soup 249 -> 299
    new["categories"][0]["items"][1]["variants"][1]["price"] = 2420  # Full
    new["categories"][0]["items"].append({"name": "Naan", "price": 60})
    result = compare_menus(copy.deepcopy(SAMPLE), new)
    assert result.added == ["Mains / Naan"]
    assert result.removed == []
    by_label = {(c.item, c.variant): c for c in result.price_changes}
    assert by_label[("Soup", None)].percent == pytest.approx(20.08, abs=0.01)
    assert by_label[("Karahi", "Full")].new_price == 2420
    text = format_diff(result, "Rs")
    assert "Soup: Rs 249 -> Rs 299 (+20.1%)" in text
    assert "Karahi (Full): Rs 2,200 -> Rs 2,420 (+10.0%)" in text
    assert "**Mains / Soup**" in format_diff(result, "Rs", markdown=True)


def test_diff_no_changes_and_cli(tmp_path, capsys):
    import json

    from menuforge import compare_menus, format_diff

    assert not compare_menus(copy.deepcopy(SAMPLE), copy.deepcopy(SAMPLE)).has_changes
    assert format_diff(compare_menus(SAMPLE, SAMPLE)) == "No item or price changes."
    old, new = tmp_path / "old.json", tmp_path / "new.json"
    old.write_text(json.dumps(SAMPLE), encoding="utf-8")
    changed = copy.deepcopy(SAMPLE)
    changed["categories"][0]["items"][0]["price"] = 349
    new.write_text(json.dumps(changed), encoding="utf-8")
    assert main(["diff", str(old), str(new)]) == 0
    assert "Rs 249 -> Rs 349" in capsys.readouterr().out
    assert main(["diff", str(old), str(new), "--check"]) == 1
    assert main(["diff", str(old), str(old), "--check"]) == 0


def test_duplicate_names_are_rejected():
    # Duplicates would silently shadow each other in `menuforge diff`,
    # which keys items by category + item name (case-insensitively).
    bad = copy.deepcopy(SAMPLE)
    bad["categories"].append(
        {"name": "mains", "items": [{"name": "Naan", "price": 60}]}
    )
    bad["categories"][0]["items"].append({"name": "SOUP", "price": 299})
    bad["categories"][0]["items"][1]["variants"].append(
        {"label": "half", "price": 1300}
    )
    with pytest.raises(MenuValidationError) as excinfo:
        validate_menu(bad)
    message = str(excinfo.value)
    assert "duplicate category 'mains'" in message
    assert "duplicate item 'SOUP'" in message
    assert "duplicate variant label 'half'" in message
    # The same item name in a different category is fine.
    ok = copy.deepcopy(SAMPLE)
    ok["categories"].append(
        {"name": "Sides", "items": [{"name": "Soup", "price": 199}]}
    )
    validate_menu(ok)


def test_unknown_fields_are_rejected_with_suggestions():
    # A misspelled key used to be silently ignored, dropping a price or a
    # link from the printed menu. Every object level now reports it, with
    # a did-you-mean hint when a known field is close.
    bad = copy.deepcopy(SAMPLE)
    bad["currancy"] = "Rs"
    bad["restaurant"]["order-url"] = "https://example.com/menu"
    bad["theme"] = {"primery": "#123524"}
    item = bad["categories"][0]["items"][0]
    item["prcie"] = item.pop("price")
    item["spice_levl"] = "hot"
    bad["categories"][0]["items"][1]["variants"][0]["prise"] = 1200
    with pytest.raises(MenuValidationError) as excinfo:
        validate_menu(bad)
    message = str(excinfo.value)
    assert "currancy: unknown field — did you mean 'currency'?" in message
    assert "restaurant.order-url: unknown field" in message
    assert "theme.primery: unknown field — did you mean 'primary'?" in message
    assert "categories[0].items[0].prcie: unknown field" in message
    assert "did you mean 'price'?" in message
    assert "spice_levl: unknown field — did you mean 'spice_level'?" in message
    assert "variants[0].prise: unknown field" in message
    # The untouched sample (all known fields) still passes.
    validate_menu(copy.deepcopy(SAMPLE))
