
import pandas as pd

from src.cleaning import (
    parse_mixed_date,
    clean_email,
    clean_phone,
    clean_amount
)

from src.scoring_routing import (
    calculate_lead_scores,
    classify_lead,
    determine_sales_team,
    TODAY
)


# --------------------------------------------------
# CLEANING TESTS
# --------------------------------------------------

def test_parse_iso_date():
    result = parse_mixed_date("2026-11-16")
    assert result == pd.Timestamp("2026-11-16")


def test_parse_day_first_date():
    result = parse_mixed_date("16/11/2026")
    assert result == pd.Timestamp("2026-11-16")


def test_parse_month_name_date():
    result = parse_mixed_date("16-Nov-2026")
    assert result == pd.Timestamp("2026-11-16")


def test_invalid_date():
    result = parse_mixed_date("invalid-date")
    assert pd.isna(result)


def test_clean_email():
    assert clean_email(" USER@Example.COM ") == "user@example.com"


def test_invalid_email():
    assert clean_email("invalid-email") == ""


def test_clean_phone():
    assert clean_phone("+91 98765-43210") == "+919876543210"


def test_clean_amount():
    assert clean_amount("$9,000") == 9000.0


# --------------------------------------------------
# LEAD SCORING TESTS
# --------------------------------------------------

def test_activity_score_calculation():

    leads = pd.DataFrame({
        "lead_id": ["L001", "L002"]
    })

    activities = pd.DataFrame({
        "lead_id": ["L001", "L001", "L001", "L002"],
        "activity_type": [
            "web_visit",
            "email_open",
            "demo_request",
            "meeting"
        ],
        "activity_date": [
            "2026-11-10",
            "2026-11-11",
            "2026-11-12",
            "2026-11-13"
        ]
    })

    scores = calculate_lead_scores(leads, activities)

    score_l001 = scores.loc[
        scores["lead_id"] == "L001",
        "lead_score"
    ].iloc[0]

    score_l002 = scores.loc[
        scores["lead_id"] == "L002",
        "lead_score"
    ].iloc[0]

    assert score_l001 == 34
    assert score_l002 == 20


def test_future_activity_is_not_scored():

    leads = pd.DataFrame({
        "lead_id": ["L001"]
    })

    activities = pd.DataFrame({
        "lead_id": ["L001"],
        "activity_type": ["demo_request"],
        "activity_date": ["2026-12-01"]
    })

    scores = calculate_lead_scores(leads, activities)

    assert scores.iloc[0]["lead_score"] == 0


def test_activity_score_is_capped_at_100():

    leads = pd.DataFrame({
        "lead_id": ["L001"]
    })

    activities = pd.DataFrame({
        "lead_id": ["L001", "L001", "L001", "L001"],
        "activity_type": [
            "demo_request",
            "demo_request",
            "demo_request",
            "demo_request"
        ],
        "activity_date": [
            "2026-11-10",
            "2026-11-11",
            "2026-11-12",
            "2026-11-13"
        ]
    })

    scores = calculate_lead_scores(leads, activities)

    assert scores.iloc[0]["raw_activity_score"] == 120
    assert scores.iloc[0]["lead_score"] == 100


# --------------------------------------------------
# TEST DATA FOR LIFECYCLE ROUTING
# --------------------------------------------------

def make_lead(**overrides):

    row = {
        "order_count": 0,
        "lead_status": "New",
        "lead_score": 0,
        "company_size": 100,
        "active_ticket_count": 0,
        "has_high_or_escalated_ticket": False,
        "latest_order_date": pd.NaT,
        "next_contract_end_date": pd.NaT,
        "has_closed_lost_opportunity": False,
        "open_opportunity_count": 0,
        "created_date": TODAY - pd.Timedelta(days=10),
        "last_activity_date": TODAY - pd.Timedelta(days=5)
    }

    row.update(overrides)

    return pd.Series(row)


# --------------------------------------------------
# ROUTING TESTS
# --------------------------------------------------

def test_customer_service_has_highest_customer_priority():

    row = make_lead(
        order_count=1,
        active_ticket_count=1,
        has_high_or_escalated_ticket=True,
        next_contract_end_date=TODAY + pd.Timedelta(days=20)
    )

    result = classify_lead(row)

    assert result["lifecycle_stage"] == "Customer Service"
    assert result["team_owner"] == "Service"
    assert result["priority"] == "P1"


def test_customer_onboarding():

    row = make_lead(
        order_count=1,
        latest_order_date=TODAY - pd.Timedelta(days=10)
    )

    result = classify_lead(row)

    assert result["lifecycle_stage"] == "Customer Onboarding"
    assert result["team_owner"] == "Customer Success (Onboarding)"


def test_customer_renewal():

    row = make_lead(
        order_count=1,
        latest_order_date=TODAY - pd.Timedelta(days=60),
        next_contract_end_date=TODAY + pd.Timedelta(days=20)
    )

    result = classify_lead(row)

    assert result["lifecycle_stage"] == "Customer Renewal"
    assert result["team_owner"] == "Renewals"
    assert result["priority"] == "P1"


def test_customer_without_other_conditions():

    row = make_lead(
        order_count=1,
        latest_order_date=TODAY - pd.Timedelta(days=60)
    )

    result = classify_lead(row)

    assert result["lifecycle_stage"] == "Active Customer"
    assert result["team_owner"] == "Account Management"


def test_open_opportunity_precedes_sql():

    row = make_lead(
        lead_score=90,
        open_opportunity_count=1
    )

    result = classify_lead(row)

    assert result["lifecycle_stage"] == "Opportunity"


def test_enterprise_sql_routing():

    row = make_lead(
        lead_score=70,
        company_size=1000
    )

    result = classify_lead(row)

    assert result["lifecycle_stage"] == "SQL"
    assert result["team_owner"] == "Enterprise Sales"


def test_inside_sales_routing():

    row = make_lead(
        lead_score=70,
        company_size=100
    )

    result = classify_lead(row)

    assert result["team_owner"] == "Inside Sales"


def test_lost_lead_goes_to_win_back():

    row = make_lead(
        lead_status="Lost"
    )

    result = classify_lead(row)

    assert result["lifecycle_stage"] == "Win-back"
    assert result["team_owner"] == "Win-back"


def test_disqualified_lead():

    row = make_lead(
        lead_status="Disqualified"
    )

    result = classify_lead(row)

    assert result["lifecycle_stage"] == "Disqualified"


def test_reactivation_uses_last_activity_date():

    row = make_lead(
        created_date=TODAY - pd.Timedelta(days=200),
        last_activity_date=TODAY - pd.Timedelta(days=120)
    )

    result = classify_lead(row)

    assert result["lifecycle_stage"] == "Reactivation"


def test_recently_active_old_lead_is_not_reactivated():

    row = make_lead(
        created_date=TODAY - pd.Timedelta(days=200),
        last_activity_date=TODAY - pd.Timedelta(days=5)
    )

    result = classify_lead(row)

    assert result["lifecycle_stage"] == "Subscriber"


def test_sales_team_threshold():

    assert determine_sales_team(500) == "Enterprise Sales"
    assert determine_sales_team(499) == "Inside Sales"
    assert determine_sales_team("") == "Inside Sales"
