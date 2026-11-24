import pytest

from custom_components.frank_energie_insights.operations import (
    OperationError,
    load_operations,
    operation_names,
    prepare,
)

BLOCKED = {"Login", "Logout", "RenewToken", "CreatePassword", "UpdatePassword", "RequestEmailChange",
           "UpdatePhoneNumber", "UpdateMailingAddress", "AddPushNotificationToken", "TermsAccept",
           "RequestResetPassword", "SubscriptionEndSubscription"}


def test_dangerous_operations_are_not_available():
    assert not BLOCKED & set(load_operations())


def test_every_operation_is_well_formed():
    for name, op in load_operations().items():
        assert op["type"] in ("query", "mutation", "subscription"), name
        assert f" {name}" in op["document"].split("{", 1)[0], name
        for var, typ in op["variables"].items():
            assert f"${var}: {typ}" in op["document"], (name, var)


def test_site_reference_is_filled_in_and_query_runs_without_confirm():
    name, doc, variables = prepare("MonthSummary", {}, site_reference="site-1")
    assert variables == {"siteReference": "site-1"} and "monthSummary" in doc


def test_mutations_need_confirmation_and_an_enabled_category():
    on = {"write_messages": True}
    with pytest.raises(OperationError, match="confirm"):
        prepare("InboxMarkMessagesAsRead", {"ids": ["a"]}, options=on)
    with pytest.raises(OperationError, match="switched off"):
        prepare("InboxMarkMessagesAsRead", {"ids": ["a"]}, allow_mutation=True)
    with pytest.raises(OperationError, match="switched off"):
        prepare("InboxMarkMessagesAsRead", {"ids": ["a"]}, allow_mutation=True, options={"write_billing": True})
    assert prepare("InboxMarkMessagesAsRead", {"ids": ["a"]}, allow_mutation=True, options=on)[2] == {"ids": ["a"]}
    # reading never needs a category
    assert prepare("MonthSummary", {}, site_reference="s")[2] == {"siteReference": "s"}


def test_unknown_missing_and_blocked_are_rejected():
    with pytest.raises(OperationError, match="Unknown"):
        prepare("Login", {})
    with pytest.raises(OperationError, match="unknown variables"):
        prepare("MonthSummary", {"nope": 1}, site_reference="s")
    with pytest.raises(OperationError, match="missing required"):
        prepare("InvoicePdfUrl", {})


def test_names_split_by_kind():
    q, m = operation_names("query"), operation_names("mutation")
    assert q and m and not set(q) & set(m)
