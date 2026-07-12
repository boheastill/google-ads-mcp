"""Smoke tests for every MCP tool in mock mode — no credentials required.

Run: MOCK_MODE=true pytest -q
"""
import os

os.environ["MOCK_MODE"] = "true"

import server  # noqa: E402  (must import after forcing mock mode)


def test_runs_in_mock_mode():
    assert server.IS_MOCK_MODE is True


def test_get_campaigns_lists_all_mock_campaigns():
    out = server.get_campaigns()
    assert "[MOCK MODE]" in out
    for c in server.MOCK_CAMPAIGNS.values():
        assert c["name"] in out


def test_update_campaign_status_roundtrip():
    assert "SUCCESS" in server.update_campaign_status("1001", "PAUSED")
    assert server.MOCK_CAMPAIGNS["1001"]["status"] == "PAUSED"
    assert "SUCCESS" in server.update_campaign_status("1001", "ENABLED")
    assert server.MOCK_CAMPAIGNS["1001"]["status"] == "ENABLED"


def test_update_campaign_status_unknown_id_errors():
    assert "ERROR" in server.update_campaign_status("9999", "PAUSED")


def test_set_campaign_budget():
    out = server.set_campaign_budget("1002", 123.45)
    assert "SUCCESS" in out and "123.45" in out
    assert server.MOCK_CAMPAIGNS["1002"]["budget_amount"] == 123.45


def test_get_ad_groups():
    out = server.get_ad_groups()
    for g in server.MOCK_AD_GROUPS.values():
        assert g["name"] in out


def test_get_keywords_filter_by_ad_group():
    out = server.get_keywords("2001")
    assert "summer t-shirts" in out
    assert "saas growth tools" not in out


def test_add_keyword():
    out = server.add_keyword("2002", "beach shorts sale", "PHRASE", 1.2)
    assert "SUCCESS" in out or "beach shorts sale" in out
    assert any(k["text"] == "beach shorts sale" for k in server.MOCK_KEYWORDS.values())


def test_update_keyword_bid():
    out = server.update_keyword_bid("2001", "3001", 2.75)
    assert "2.75" in out
    assert server.MOCK_KEYWORDS["3001"]["cpc_bid"] == 2.75
