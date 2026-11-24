from custom_components.frank_energie_insights.privacy import REDACTED, scrub


def test_scrub_removes_the_address_id_and_its_parts_everywhere():
    data = {"entry": {"unique_id": "1234AB 10 9999999", "note": "delivered to 1234AB 10", "list": ["x 9999999 y", 7]}, "1234AB": "key", "ok": "fine"}
    out = scrub(data, ["1234AB 10 9999999", "Voorbeeldstraat 10, 1234 AB VOORBEELDSTAD"])
    text = str(out)
    for leaked in ("1234AB", "9999999", "Voorbeeldstraat", "VOORBEELDSTAD"):
        assert leaked not in text, leaked
    assert out["ok"] == "fine" and out["entry"]["list"][1] == 7 and REDACTED in text


def test_scrub_ignores_empty_and_tiny_secrets_and_keeps_non_strings():
    assert scrub({"a": "abc 5", "n": 5, "b": None}, ["", "5", "ab"]) == {"a": "abc 5", "n": 5, "b": None}
