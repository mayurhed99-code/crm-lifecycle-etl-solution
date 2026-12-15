
from pathlib import Path
import pandas as pd


# --------------------------------------------------
# PROJECT SETTINGS
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"

TODAY = pd.Timestamp("2026-11-16")

ACTIVITY_WEIGHTS = {
    "web_visit": 1,
    "email_open": 3,
    "form_submit": 10,
    "call": 15,
    "meeting": 20,
    "demo_request": 30
}

ACTIVITY_WINDOW_DAYS = 90
ONBOARDING_DAYS = 30
RENEWAL_WINDOW_DAYS = 90
ENTERPRISE_SIZE = 500

ACTIVITY_WINDOW_START = (
    TODAY - pd.Timedelta(days=ACTIVITY_WINDOW_DAYS)
)


# --------------------------------------------------
# LOAD CLEANED DATA
# --------------------------------------------------

def load_output(filename):

    return pd.read_csv(
        OUTPUT_DIR / filename,
        dtype=str,
        keep_default_na=False
    )


# --------------------------------------------------
# DATE CONVERSION
# --------------------------------------------------

def convert_date_column(df, column):

    df = df.copy()

    df[column] = pd.to_datetime(
        df[column],
        format="%Y-%m-%d",
        errors="coerce"
    )

    return df


# --------------------------------------------------
# CALCULATE ACTIVITY SCORES
# --------------------------------------------------

def calculate_lead_scores(leads, activities):

    print("\n========== LEAD SCORING ==========")

    activities = convert_date_column(
        activities,
        "activity_date"
    )

    # Include only activities within the 90-day window.
    # Exclude future activities.
    eligible_activities = activities[
        (activities["activity_date"] >= ACTIVITY_WINDOW_START)
        & (activities["activity_date"] <= TODAY)
    ].copy()

    print("All clean activities:", len(activities))
    print("Activities in scoring window:", len(eligible_activities))

    eligible_activities["points"] = (
        eligible_activities["activity_type"]
        .map(ACTIVITY_WEIGHTS)
        .fillna(0)
        .astype(int)
    )

    # Sum activity points for each lead.
    scores = (
        eligible_activities
        .groupby("lead_id")["points"]
        .sum()
        .reset_index()
    )

    scores = scores.rename(
        columns={"points": "raw_activity_score"}
    )

    # Include leads that have no activities.
    result = leads[["lead_id"]].merge(
        scores,
        on="lead_id",
        how="left"
    )

    result["raw_activity_score"] = (
        result["raw_activity_score"]
        .fillna(0)
        .astype(int)
    )

    # Cap the final score at 100.
    result["lead_score"] = (
        result["raw_activity_score"]
        .clip(upper=100)
    )

    print("Leads scored:", len(result))

    return result


# --------------------------------------------------
# PREPARE LAST ACTIVITY INFORMATION
# --------------------------------------------------

def prepare_last_activity_information(activities):

    activities = convert_date_column(
        activities,
        "activity_date"
    )

    # Future activities must not count as the last
    # completed activity.
    historical_activities = activities[
        activities["activity_date"] <= TODAY
    ].copy()

    last_activities = (
        historical_activities.groupby("lead_id")
        .agg(
            last_activity_date=("activity_date", "max")
        )
        .reset_index()
    )

    return last_activities


# --------------------------------------------------
# PREPARE CUSTOMER INFORMATION
# --------------------------------------------------

def prepare_customer_information(orders):

    orders = convert_date_column(
        orders,
        "order_date"
    )

    orders = convert_date_column(
        orders,
        "contract_end_date"
    )

    # Convert order amounts into numeric values.
    orders["amount"] = pd.to_numeric(
        orders["amount"],
        errors="coerce"
    )

    # Find the nearest upcoming contract end date
    # for each customer.
    upcoming_contracts = orders[
        orders["contract_end_date"] >= TODAY
    ].copy()

    if upcoming_contracts.empty:

        next_contract_dates = pd.DataFrame(
            columns=["lead_id", "next_contract_end_date"]
        )

    else:

        next_contract_dates = (
            upcoming_contracts.groupby("lead_id")
            .agg(
                next_contract_end_date=(
                    "contract_end_date",
                    "min"
                )
            )
            .reset_index()
        )

    # Aggregate customer order information.
    customers = (
        orders.groupby("lead_id")
        .agg(
            first_order_date=("order_date", "min"),
            latest_order_date=("order_date", "max"),
            total_order_value=("amount", "sum"),
            order_count=("order_id", "count")
        )
        .reset_index()
    )

    # Attach nearest upcoming contract date.
    customers = customers.merge(
        next_contract_dates,
        on="lead_id",
        how="left"
    )

    return customers


# --------------------------------------------------
# PREPARE OPPORTUNITY INFORMATION
# --------------------------------------------------

def prepare_opportunity_information(opportunities):

    open_stages = [
        "Qualification",
        "Proposal",
        "Negotiation"
    ]

    open_opportunities = opportunities[
        opportunities["stage"].isin(open_stages)
    ].copy()

    if open_opportunities.empty:

        return pd.DataFrame(
            columns=["lead_id", "open_opportunity_count"]
        )

    return (
        open_opportunities.groupby("lead_id")
        .agg(
            open_opportunity_count=("opp_id", "count")
        )
        .reset_index()
    )


# --------------------------------------------------
# PREPARE ACTIVE TICKET INFORMATION
# --------------------------------------------------

def prepare_ticket_information(tickets):

    active_statuses = [
        "Open",
        "Pending",
        "Escalated"
    ]

    active_tickets = tickets[
        tickets["status"].isin(active_statuses)
    ].copy()

    if active_tickets.empty:

        return pd.DataFrame(
            columns=[
                "lead_id",
                "active_ticket_count",
                "has_high_or_escalated_ticket"
            ]
        )

    active_tickets["urgent_ticket"] = (
        (active_tickets["severity"] == "High")
        | (active_tickets["status"] == "Escalated")
    )

    return (
        active_tickets.groupby("lead_id")
        .agg(
            active_ticket_count=("ticket_id", "count"),
            has_high_or_escalated_ticket=(
                "urgent_ticket",
                "max"
            )
        )
        .reset_index()
    )


# --------------------------------------------------
# DETERMINE SALES TEAM
# --------------------------------------------------

def determine_sales_team(company_size):

    try:
        size = int(company_size)
    except (ValueError, TypeError):
        return "Inside Sales"

    if size >= ENTERPRISE_SIZE:
        return "Enterprise Sales"

    return "Inside Sales"


# --------------------------------------------------
# LIFECYCLE CLASSIFICATION
# --------------------------------------------------

def classify_lead(row):

    today = TODAY

    is_customer = row["order_count"] > 0

    lead_status = row["lead_status"]

    lead_score = row["lead_score"]

    company_size = row["company_size"]

    # --------------------------------------------------
    # 1. CUSTOMER SERVICE
    # --------------------------------------------------

    if is_customer and row["active_ticket_count"] > 0:

        priority = (
            "P1"
            if row["has_high_or_escalated_ticket"]
            else "P2"
        )

        return pd.Series({
            "lifecycle_stage": "Customer Service",
            "team_owner": "Service",
            "priority": priority,
            "routing_reason": (
                f"Existing customer has "
                f"{row['active_ticket_count']} active support ticket(s)."
            )
        })

    # --------------------------------------------------
    # 2. CUSTOMER ONBOARDING
    # --------------------------------------------------

    if is_customer:

        latest_order = row["latest_order_date"]

        if pd.notna(latest_order):

            days_since_order = (
                today - latest_order
            ).days

            if 0 <= days_since_order <= ONBOARDING_DAYS:

                return pd.Series({
                    "lifecycle_stage": "Customer Onboarding",
                    "team_owner": "Customer Success (Onboarding)",
                    "priority": "P2",
                    "routing_reason": (
                        f"Customer placed an order "
                        f"{days_since_order} day(s) ago."
                    )
                })

    # --------------------------------------------------
    # 3. CUSTOMER RENEWAL
    # --------------------------------------------------

    if is_customer:

        contract_end = row["next_contract_end_date"]

        if pd.notna(contract_end):

            days_to_renewal = (
                contract_end - today
            ).days

            if 0 <= days_to_renewal <= RENEWAL_WINDOW_DAYS:

                priority = (
                    "P1"
                    if days_to_renewal <= 30
                    else "P2"
                )

                return pd.Series({
                    "lifecycle_stage": "Customer Renewal",
                    "team_owner": "Renewals",
                    "priority": priority,
                    "routing_reason": (
                        f"Customer's next contract ends in "
                        f"{days_to_renewal} day(s)."
                    )
                })

    # --------------------------------------------------
    # 4. ACTIVE CUSTOMER
    # --------------------------------------------------

    if is_customer:

        return pd.Series({
            "lifecycle_stage": "Active Customer",
            "team_owner": "Account Management",
            "priority": "P3",
            "routing_reason": (
                "Existing customer with no higher-priority "
                "support, onboarding or renewal condition."
            )
        })

    # --------------------------------------------------
    # 5. WIN-BACK
    # --------------------------------------------------

    if (
        lead_status == "Lost"
        or row["has_closed_lost_opportunity"]
    ):

        return pd.Series({
            "lifecycle_stage": "Win-back",
            "team_owner": "Win-back",
            "priority": "P2",
            "routing_reason": (
                "Non-customer has a Lost CRM status "
                "or a Closed Lost opportunity."
            )
        })

    # --------------------------------------------------
    # 6. DISQUALIFIED
    # --------------------------------------------------

    if lead_status == "Disqualified":

        return pd.Series({
            "lifecycle_stage": "Disqualified",
            "team_owner": "Marketing Nurture",
            "priority": "P3",
            "routing_reason": (
                "Lead is marked Disqualified and should be "
                "suppressed from normal marketing campaigns."
            )
        })

    # --------------------------------------------------
    # 7. OPEN OPPORTUNITY
    # --------------------------------------------------

    if row["open_opportunity_count"] > 0:

        team = determine_sales_team(company_size)

        return pd.Series({
            "lifecycle_stage": "Opportunity",
            "team_owner": team,
            "priority": "P1",
            "routing_reason": (
                f"Lead has {row['open_opportunity_count']} "
                f"open opportunity/opportunities."
            )
        })

    # --------------------------------------------------
    # 8. SALES QUALIFIED LEAD
    # --------------------------------------------------

    if lead_score >= 60 or lead_status == "Qualified":

        team = determine_sales_team(company_size)

        return pd.Series({
            "lifecycle_stage": "SQL",
            "team_owner": team,
            "priority": "P1",
            "routing_reason": (
                f"Lead meets SQL qualification: "
                f"score={lead_score}, status={lead_status}."
            )
        })

    # --------------------------------------------------
    # 9. REACTIVATION
    # --------------------------------------------------

    last_activity = row["last_activity_date"]

    # If there are no historical activities,
    # use the lead creation date as a fallback.
    if pd.isna(last_activity):
        last_activity = row["created_date"]

    if pd.notna(last_activity):

        days_since_activity = (
            today - last_activity
        ).days

        if days_since_activity > 90:

            return pd.Series({
                "lifecycle_stage": "Reactivation",
                "team_owner": "Reactivation",
                "priority": "P2",
                "routing_reason": (
                    f"No activity for "
                    f"{days_since_activity} day(s)."
                )
            })

    # --------------------------------------------------
    # 10. MARKETING QUALIFIED LEAD
    # --------------------------------------------------

    if lead_score >= 25:

        return pd.Series({
            "lifecycle_stage": "MQL",
            "team_owner": "Marketing Nurture",
            "priority": "P2",
            "routing_reason": (
                f"Lead has activity score {lead_score}, "
                f"meeting the MQL threshold of 25."
            )
        })

    # --------------------------------------------------
    # 11. SUBSCRIBER
    # --------------------------------------------------

    return pd.Series({
        "lifecycle_stage": "Subscriber",
        "team_owner": "Marketing Nurture",
        "priority": "P3",
        "routing_reason": (
            f"Lead has activity score {lead_score} "
            f"and does not meet a higher-priority condition."
        )
    })


# --------------------------------------------------
# MAIN ROUTING PIPELINE
# --------------------------------------------------

def main():

    print("\n========== LIFECYCLE SCORING AND ROUTING ==========")

    # Load cleaned datasets.
    leads = load_output("clean_leads.csv")
    activities = load_output("clean_activities.csv")
    opportunities = load_output("clean_opportunities.csv")
    orders = load_output("clean_orders.csv")
    tickets = load_output("clean_tickets.csv")

    # Calculate activity scores.
    scores = calculate_lead_scores(
        leads,
        activities
    )

    # Prepare supporting information.
    customers = prepare_customer_information(orders)

    open_opportunities = prepare_opportunity_information(
        opportunities
    )

    active_tickets = prepare_ticket_information(tickets)

    last_activities = prepare_last_activity_information(
        activities
    )

    # Start with one row per clean lead.
    result = leads.copy()

    result["company_size"] = pd.to_numeric(
        result["company_size"],
        errors="coerce"
    )

    result["created_date"] = pd.to_datetime(
        result["created_date"],
        format="%Y-%m-%d",
        errors="coerce"
    )

    # Merge activity scores.
    result = result.merge(
        scores[["lead_id", "raw_activity_score", "lead_score"]],
        on="lead_id",
        how="left"
    )

    # Merge customer information.
    result = result.merge(
        customers,
        on="lead_id",
        how="left"
    )

    # Merge open opportunities.
    result = result.merge(
        open_opportunities,
        on="lead_id",
        how="left"
    )

    # Merge active support tickets.
    result = result.merge(
        active_tickets,
        on="lead_id",
        how="left"
    )

    # Merge most recent historical activity date.
    result = result.merge(
        last_activities,
        on="lead_id",
        how="left"
    )

    # Default values for leads without related records.
    result["order_count"] = (
        result["order_count"]
        .fillna(0)
        .astype(int)
    )

    result["total_order_value"] = (
        result["total_order_value"]
        .fillna(0)
    )

    result["open_opportunity_count"] = (
        result["open_opportunity_count"]
        .fillna(0)
        .astype(int)
    )

    result["active_ticket_count"] = (
        result["active_ticket_count"]
        .fillna(0)
        .astype(int)
    )

    result["has_high_or_escalated_ticket"] = (
        result["has_high_or_escalated_ticket"]
        .fillna(False)
        .astype(bool)
    )

    # Identify leads with Closed Lost opportunities.
    result["has_closed_lost_opportunity"] = (
        result["lead_id"].isin(
            opportunities.loc[
                opportunities["stage"] == "Closed Lost",
                "lead_id"
            ]
        )
    )

    # Apply lifecycle classification.
    routing_columns = result.apply(
        classify_lead,
        axis=1
    )

    result = pd.concat(
        [result, routing_columns],
        axis=1
    )

    # Save complete lifecycle assignments.
    result.to_csv(
        OUTPUT_DIR / "lifecycle_assignments.csv",
        index=False
    )

    # Save compact scoring and routing output.
    result[
        [
            "lead_id",
            "raw_activity_score",
            "lead_score",
            "lifecycle_stage",
            "team_owner",
            "priority",
            "routing_reason"
        ]
    ].to_csv(
        OUTPUT_DIR / "lead_scores_and_routing.csv",
        index=False
    )

    # --------------------------------------------------
    # SUMMARY
    # --------------------------------------------------

    print("\n========== LIFECYCLE STAGE COUNTS ==========")

    print(
        result["lifecycle_stage"]
        .value_counts()
        .to_string()
    )

    print("\n========== TEAM WORKLOAD ==========")

    print(
        result.groupby(
            ["team_owner", "priority"]
        ).size().to_string()
    )

    # --------------------------------------------------
    # VALIDATION
    # --------------------------------------------------

    print("\n========== FINAL VALIDATION ==========")

    print("Clean leads:", len(leads))
    print("Routed leads:", len(result))

    print(
        "Missing lifecycle stages:",
        result["lifecycle_stage"].isna().sum()
    )

    print(
        "Missing team owners:",
        result["team_owner"].isna().sum()
    )

    print(
        "Missing routing reasons:",
        result["routing_reason"].isna().sum()
    )

    print(
        "Duplicate routed lead IDs:",
        result["lead_id"].duplicated().sum()
    )

    if len(leads) == len(result) and result["lead_id"].is_unique:
        print("\nPASS: Every clean lead has exactly one routing record.")
    else:
        print("\nFAIL: Lead routing validation failed.")

    print("\nLifecycle scoring and routing completed!")


if __name__ == "__main__":
    main()
