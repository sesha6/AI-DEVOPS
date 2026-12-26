from app.ai_service import analyze_with_demo_rules


def test_vpn_password_change_is_classified():
    result = analyze_with_demo_rules(
        "VPN login failing",
        "Authentication failed after I changed my password.",
    )
    assert result["category"] == "VPN / Authentication"
    assert result["priority"] == "Medium"
    assert len(result["suggested_steps"]) >= 3
    assert "not generative AI" in result["provider"]


def test_production_outage_is_critical():
    result = analyze_with_demo_rules(
        "Production outage",
        "All users cannot access the business critical portal.",
    )
    assert result["priority"] == "Critical"
