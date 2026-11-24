from custom_components.frank_energie_insights.operations import load_operations
from custom_components.frank_energie_insights.settings import (
    CONF_WRITE_BILLING, CONF_WRITE_SMART, DEFAULTS, INTERVAL_LIMITS, category_of, clean_intervals,
    write_allowed, write_summary,
)


def test_every_mutation_has_a_category():
    # The category is only ever consulted for mutations (see operations.prepare), so queries may share prefixes.
    for name, op in load_operations().items():
        if op["type"] == "mutation":
            assert category_of(name) is not None, name


def test_writes_are_off_by_default_and_per_category():
    assert not write_allowed({}, "ContractPriceResolutionRequestChange")
    assert write_allowed({CONF_WRITE_BILLING: True}, "ContractPriceResolutionRequestChange")
    assert not write_allowed({CONF_WRITE_BILLING: True}, "SmartHvacUpdateSettings")
    assert write_allowed({CONF_WRITE_SMART: True}, "SmartHvacUpdateSettings")
    assert not write_allowed({CONF_WRITE_SMART: True}, "NoSuchOperation")
    assert not write_allowed(None, "InboxMarkMessagesAsRead")


def test_summary_and_interval_clamping():
    assert write_summary({}) == "off"
    assert write_summary({CONF_WRITE_BILLING: True, CONF_WRITE_SMART: True}) == "billing, smart"
    out = clean_intervals({"interval_account": 1, "interval_devices": 9999, "interval_prices": 30})
    assert out == {"interval_account": INTERVAL_LIMITS["interval_account"][0], "interval_devices": INTERVAL_LIMITS["interval_devices"][1], "interval_prices": 30}
    assert all(k in DEFAULTS for k in INTERVAL_LIMITS)


def test_sections_cover_every_option_exactly_once_and_flatten_nest_roundtrip():
    from custom_components.frank_energie_insights.settings import SECTIONS, flatten, nest

    keys = [k for ks in SECTIONS.values() for k in ks]
    assert len(keys) == len(set(keys)) == len(DEFAULTS)
    nested = nest({"write_smart": True, "interval_prices": 45})
    assert nested["changes"]["write_smart"] is True and nested["changes"]["write_billing"] is False and nested["refresh"]["interval_prices"] == 45
    flat = flatten(nested)
    assert flat["write_smart"] is True and set(flat) == set(DEFAULTS) and flatten({"write_billing": True}) == {"write_billing": True}


def test_import_is_due_only_when_switched_on_idle_not_done_today_and_yesterday_is_there():
    from datetime import date

    from custom_components.frank_energie_insights.settings import import_due

    today, yesterday = date(2026, 11, 24), date(2026, 11, 23)
    assert import_due({}, today, None, False, True)  # on by default
    assert not import_due({"import_statistics": False}, today, None, False, True)
    assert not import_due({}, today, today, False, True)  # already ran today
    assert import_due({}, today, yesterday, False, True)
    assert not import_due({}, today, None, True, True)  # already running
    assert not import_due({}, today, None, False, False)  # nothing from yesterday yet
