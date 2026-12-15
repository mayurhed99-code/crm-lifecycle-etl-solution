
from pathlib import Path
import pandas as pd
from datetime import datetime


# --------------------------------------------------
# PROJECT PATHS AND SETTINGS
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "raw"

TODAY = pd.Timestamp("2026-11-16")


# --------------------------------------------------
# LOAD CSV FILES
# --------------------------------------------------

def load_csv(filename):
    return pd.read_csv(
        DATA_DIR / filename,
        dtype=str,
        keep_default_na=False
    )


# --------------------------------------------------
# MIXED DATE PARSER
# --------------------------------------------------

def parse_mixed_date(value):
    """
    Parse the date formats used in the assignment CSV files.

    Supported formats:
    YYYY-MM-DD
    DD/MM/YYYY
    DD-Mon-YYYY

    Return NaT if the value is blank or invalid.
    """

    if pd.isna(value) or str(value).strip() == "":
        return pd.NaT

    value = str(value).strip()

    date_formats = [
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%d-%b-%Y"
    ]

    for date_format in date_formats:
        try:
            return pd.Timestamp(
                datetime.strptime(value, date_format)
            )
        except ValueError:
            continue

    return pd.NaT


# --------------------------------------------------
# INVESTIGATE DUPLICATE ACTIVITIES
# --------------------------------------------------

def investigate_duplicate_activities(activities):

    print("\n========== DUPLICATE ACTIVITIES ==========")

    duplicates = activities[
        activities["activity_id"].duplicated(keep=False)
    ].sort_values("activity_id")

    if duplicates.empty:
        print("No duplicate activities found.")
        return

    print("Rows involved:", len(duplicates))

    # Check whether all rows sharing an ID are identical
    for activity_id, group in duplicates.groupby("activity_id"):

        identical = group.drop(
            columns=["activity_id"]
        ).drop_duplicates().shape[0] == 1

        print(f"\nActivity ID: {activity_id}")
        print("Exact duplicate:", identical)
        print(group.to_string(index=False))


# --------------------------------------------------
# INVESTIGATE DUPLICATE LEADS BY EMAIL
# --------------------------------------------------

def investigate_duplicate_leads(leads):

    print("\n========== DUPLICATE LEADS BY EMAIL ==========")

    leads = leads.copy()

    # Normalize email: remove surrounding spaces and use lowercase
    leads["normalized_email"] = (
        leads["email"]
        .fillna("")
        .astype(str)
        .str.strip()
        .str.lower()
    )

    # Do not consider blank emails as duplicate matches
    email_duplicates = leads[
        (leads["normalized_email"] != "")
        & leads.duplicated(
            subset=["normalized_email"],
            keep=False
        )
    ].sort_values("normalized_email")

    if email_duplicates.empty:
        print("No duplicate email addresses found.")
        print("Rows involved: 0")
        print("Duplicate email groups: 0")
        return

    print("Rows involved:", len(email_duplicates))

    print(
        "Duplicate email groups:",
        email_duplicates["normalized_email"].nunique()
    )

    print("\nDuplicate lead details:")

    print(
        email_duplicates[
            [
                "lead_id",
                "first_name",
                "last_name",
                "email",
                "normalized_email"
            ]
        ].to_string(index=False)
    )


# --------------------------------------------------
# INVESTIGATE UNKNOWN LEAD REFERENCES
# --------------------------------------------------

def investigate_unknown_leads(data):

    print("\n========== UNKNOWN LEAD REFERENCES ==========")

    valid_leads = set(
        data["leads"]["lead_id"].str.strip()
    )

    for table_name in [
        "activities",
        "opportunities",
        "orders",
        "tickets"
    ]:

        df = data[table_name]

        unknown = df[
            ~df["lead_id"].str.strip().isin(valid_leads)
        ]

        print(f"\n{table_name.upper()}")
        print("Unknown lead records:", len(unknown))

        if not unknown.empty:
            print(unknown.to_string(index=False))


# --------------------------------------------------
# INVESTIGATE FUTURE ACTIVITIES
# --------------------------------------------------

def investigate_future_activities(activities):

    print("\n========== FUTURE ACTIVITIES ==========")

    activities = activities.copy()

    # Parse dates using the explicit supported formats
    activities["parsed_date"] = (
        activities["activity_date"].apply(parse_mixed_date)
    )

    # Identify invalid or unrecognized dates
    invalid_dates = activities[
        activities["activity_date"].str.strip().ne("")
        & activities["parsed_date"].isna()
    ]

    print("Invalid activity dates:", len(invalid_dates))

    if not invalid_dates.empty:
        print(
            invalid_dates[
                ["activity_id", "lead_id", "activity_date"]
            ].to_string(index=False)
        )

    # Find activities dated after the fixed business date
    future = activities[
        activities["parsed_date"] > TODAY
    ]

    print("\nFuture activity records:", len(future))

    if not future.empty:
        print(
            future[
                [
                    "activity_id",
                    "lead_id",
                    "activity_type",
                    "activity_date",
                    "parsed_date"
                ]
            ].to_string(index=False)
        )


# --------------------------------------------------
# MAIN FUNCTION
# --------------------------------------------------

def main():

    data = {
        "leads": load_csv("leads.csv"),
        "activities": load_csv("activities.csv"),
        "opportunities": load_csv("opportunities.csv"),
        "orders": load_csv("orders.csv"),
        "tickets": load_csv("tickets.csv")
    }

    investigate_duplicate_activities(
        data["activities"]
    )

    investigate_duplicate_leads(
        data["leads"]
    )

    investigate_unknown_leads(data)

    investigate_future_activities(
        data["activities"]
    )

    print("\nAnomaly investigation completed!")


# --------------------------------------------------
# SCRIPT ENTRY POINT
# --------------------------------------------------

if __name__ == "__main__":
    main()
