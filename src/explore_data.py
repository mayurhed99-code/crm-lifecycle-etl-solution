
from pathlib import Path
import pandas as pd

# Project folder
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "raw"

# Fixed business date from the assignment
TODAY = pd.Timestamp("2026-11-16")

# Files and their unique record IDs
FILES = {
    "leads": ("leads.csv", "lead_id"),
    "activities": ("activities.csv", "activity_id"),
    "opportunities": ("opportunities.csv", "opp_id"),
    "orders": ("orders.csv", "order_id"),
    "tickets": ("tickets.csv", "ticket_id"),
}


def load_data():
    """Read all five CSV files as text."""
    data = {}

    for name, (filename, id_column) in FILES.items():
        file_path = DATA_DIR / filename

        if not file_path.exists():
            raise FileNotFoundError(
                f"Missing file: {file_path}"
            )

        df = pd.read_csv(
            file_path,
            dtype=str,
            keep_default_na=False
        )

        data[name] = df

    return data


def explore_data(data):
    """Print basic information about every CSV."""

    print("\n========== DATA EXPLORATION ==========")

    for name, df in data.items():

        id_column = FILES[name][1]

        print(f"\n\n========== {name.upper()} ==========")

        # 1. Total records
        print("\nTotal rows:", len(df))

        # 2. Columns
        print("\nColumns:")
        print(list(df.columns))

        # 3. Missing values
        print("\nMissing values:")
        missing = (
            df.astype(str)
            .apply(lambda col: col.str.strip().eq("").sum())
        )

        print(missing[missing > 0].to_string()
              if missing.any() else "No blank values")

        # 4. Duplicate primary IDs
        print("\nDuplicate record IDs:")

        duplicate_count = df[id_column].duplicated().sum()

        print(duplicate_count)

        # 5. Data types
        print("\nData types:")
        print(df.dtypes.to_string())

        # 6. Sample records
        print("\nFirst 3 records:")
        print(df.head(3).to_string(index=False))


def check_relationships(data):
    """Check whether child records reference existing leads."""

    print("\n\n========== RELATIONSHIP CHECK ==========")

    valid_lead_ids = set(data["leads"]["lead_id"].str.strip())

    child_tables = [
        "activities",
        "opportunities",
        "orders",
        "tickets"
    ]

    for table in child_tables:

        df = data[table]

        orphan_records = ~df["lead_id"].str.strip().isin(
            valid_lead_ids
        )

        print(
            f"{table}: {orphan_records.sum()} records "
            "with unknown lead_id"
        )


def explore_categories(data):
    """Inspect important categorical columns."""

    print("\n\n========== CATEGORY EXPLORATION ==========")

    columns_to_check = {
        "leads": [
            "country",
            "source",
            "lead_status"
        ],
        "activities": [
            "activity_type"
        ],
        "opportunities": [
            "stage"
        ],
        "tickets": [
            "status",
            "severity"
        ]
    }

    for table, columns in columns_to_check.items():

        print(f"\n{table.upper()}")

        for column in columns:

            print(f"\n{column}:")

            print(
                data[table][column]
                .str.strip()
                .value_counts(dropna=False)
                .to_string()
            )


def check_future_activities(data):
    """Find activities dated after the fixed business date."""

    activities = data["activities"].copy()

    dates = pd.to_datetime(
    activities["activity_date"],
    format="mixed",
    errors="coerce",
    dayfirst=False
)

    future_count = (dates > TODAY).sum()

    print("\n\n========== DATE CHECK ==========")
    print("Fixed business date:", TODAY.date())
    print("Future activities:", future_count)
    print("Unparseable activity dates:", dates.isna().sum())


def main():

    print("Starting CRM data exploration...")

    data = load_data()

    explore_data(data)
    check_relationships(data)
    explore_categories(data)
    check_future_activities(data)

    print("\n\nData exploration completed!")


if __name__ == "__main__":
    main()
