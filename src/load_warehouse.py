
from pathlib import Path
import sqlite3

import pandas as pd


# --------------------------------------------------
# PROJECT PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_ROOT / "output"
DATABASE_DIR = PROJECT_ROOT / "database"
DATABASE_PATH = DATABASE_DIR / "crm_warehouse.db"

DATABASE_DIR.mkdir(exist_ok=True)


# --------------------------------------------------
# INPUT FILES AND EXPECTED COLUMNS
# --------------------------------------------------

FILES = {
    "leads": (
        "clean_leads.csv",
        [
            "lead_id", "first_name", "last_name", "email", "phone",
            "company", "company_size", "industry", "country", "source",
            "lead_status", "created_date", "owner"
        ]
    ),
    "activities": (
        "clean_activities.csv",
        ["activity_id", "lead_id", "activity_type", "activity_date"]
    ),
    "opportunities": (
        "clean_opportunities.csv",
        ["opp_id", "lead_id", "stage", "amount", "close_date"]
    ),
    "orders": (
        "clean_orders.csv",
        ["order_id", "lead_id", "order_date", "amount", "contract_end_date"]
    ),
    "tickets": (
        "clean_tickets.csv",
        ["ticket_id", "lead_id", "opened_date", "status", "severity"]
    ),
    "lifecycle_assignments": (
        "lifecycle_assignments.csv",
        [
            "lead_id", "first_name", "last_name", "email", "phone",
            "company", "company_size", "industry", "country", "source",
            "lead_status", "created_date", "owner", "raw_activity_score",
            "lead_score", "first_order_date", "latest_order_date",
            "total_order_value", "order_count", "next_contract_end_date",
            "open_opportunity_count", "active_ticket_count",
            "has_high_or_escalated_ticket", "last_activity_date",
            "has_closed_lost_opportunity", "lifecycle_stage", "team_owner",
            "priority", "routing_reason"
        ]
    ),
    "lead_scores_and_routing": (
        "lead_scores_and_routing.csv",
        [
            "lead_id", "raw_activity_score", "lead_score",
            "lifecycle_stage", "team_owner", "priority", "routing_reason"
        ]
    ),
    "lead_id_mapping": (
        "lead_id_mapping.csv",
        ["original_lead_id", "canonical_lead_id"]
    ),
}


REJECT_FILES = {
    "rejected_leads": (
        "rejected_leads.csv",
        [
            "lead_id", "first_name", "last_name", "email", "phone",
            "company", "company_size", "industry", "country", "source",
            "lead_status", "created_date", "owner", "reject_reason"
        ]
    ),
    "rejected_activities": (
        "rejected_activities.csv",
        [
            "activity_id", "lead_id", "activity_type",
            "activity_date", "reject_reason"
        ]
    ),
    "rejected_opportunities": (
        "rejected_opportunities.csv",
        ["opp_id", "lead_id", "stage", "amount", "close_date", "reject_reason"]
    ),
    "rejected_orders": (
        "rejected_orders.csv",
        [
            "order_id", "lead_id", "order_date",
            "amount", "contract_end_date", "reject_reason"
        ]
    ),
    "rejected_tickets": (
        "rejected_tickets.csv",
        [
            "ticket_id", "lead_id", "opened_date",
            "status", "severity", "reject_reason"
        ]
    ),
}


# --------------------------------------------------
# READ CSV SAFELY
# --------------------------------------------------


def read_csv_safely(filename, expected_columns):
    file_path = OUTPUT_DIR / filename

    # A missing file is an error, not an empty dataset.
    if not file_path.exists():
        raise FileNotFoundError(
            f"Required ETL output is missing: {file_path}"
        )

    try:
        df = pd.read_csv(file_path)
    except pd.errors.EmptyDataError:
        # An intentionally empty reject file is valid.
        if filename.startswith("rejected_"):
            return pd.DataFrame(columns=expected_columns)

        raise ValueError(
            f"{filename} is empty or has no CSV header."
        )

    missing_columns = set(expected_columns) - set(df.columns)

    if missing_columns:
        raise ValueError(
            f"{filename} is missing columns: "
            f"{sorted(missing_columns)}"
        )

    return df[expected_columns]


# --------------------------------------------------
# CREATE RELATIONAL TABLES
# --------------------------------------------------

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    lead_id TEXT PRIMARY KEY,
    first_name TEXT,
    last_name TEXT,
    email TEXT,
    phone TEXT,
    company TEXT,
    company_size INTEGER,
    industry TEXT,
    country TEXT,
    source TEXT,
    lead_status TEXT,
    created_date TEXT,
    owner TEXT
);

CREATE TABLE IF NOT EXISTS activities (
    activity_id TEXT PRIMARY KEY,
    lead_id TEXT NOT NULL,
    activity_type TEXT,
    activity_date TEXT,
    FOREIGN KEY (lead_id) REFERENCES leads(lead_id)
);

CREATE TABLE IF NOT EXISTS opportunities (
    opp_id TEXT PRIMARY KEY,
    lead_id TEXT NOT NULL,
    stage TEXT,
    amount REAL,
    close_date TEXT,
    FOREIGN KEY (lead_id) REFERENCES leads(lead_id)
);

CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    lead_id TEXT NOT NULL,
    order_date TEXT,
    amount REAL,
    contract_end_date TEXT,
    FOREIGN KEY (lead_id) REFERENCES leads(lead_id)
);

CREATE TABLE IF NOT EXISTS tickets (
    ticket_id TEXT PRIMARY KEY,
    lead_id TEXT NOT NULL,
    opened_date TEXT,
    status TEXT,
    severity TEXT,
    FOREIGN KEY (lead_id) REFERENCES leads(lead_id)
);

CREATE TABLE IF NOT EXISTS lifecycle_assignments (
    lead_id TEXT PRIMARY KEY,
    first_name TEXT,
    last_name TEXT,
    email TEXT,
    phone TEXT,
    company TEXT,
    company_size INTEGER,
    industry TEXT,
    country TEXT,
    source TEXT,
    lead_status TEXT,
    created_date TEXT,
    owner TEXT,
    raw_activity_score REAL,
    lead_score REAL,
    first_order_date TEXT,
    latest_order_date TEXT,
    total_order_value REAL,
    order_count INTEGER,
    next_contract_end_date TEXT,
    open_opportunity_count INTEGER,
    active_ticket_count INTEGER,
    has_high_or_escalated_ticket INTEGER,
    last_activity_date TEXT,
    has_closed_lost_opportunity INTEGER,
    lifecycle_stage TEXT,
    team_owner TEXT,
    priority TEXT,
    routing_reason TEXT,
    FOREIGN KEY (lead_id) REFERENCES leads(lead_id)
);

CREATE TABLE IF NOT EXISTS lead_scores_and_routing (
    lead_id TEXT PRIMARY KEY,
    raw_activity_score REAL,
    lead_score REAL,
    lifecycle_stage TEXT,
    team_owner TEXT,
    priority TEXT,
    routing_reason TEXT,
    FOREIGN KEY (lead_id) REFERENCES leads(lead_id)
);

CREATE TABLE IF NOT EXISTS lead_id_mapping (
    original_lead_id TEXT PRIMARY KEY,
    canonical_lead_id TEXT NOT NULL,
    FOREIGN KEY (canonical_lead_id) REFERENCES leads(lead_id)
);
"""


# --------------------------------------------------
# LOAD DATA INTO SQLITE
# --------------------------------------------------

def load_table(connection, table_name, df):
    if df.empty:
        print(f"{table_name}: 0 rows loaded")
        return

    # Convert pandas missing values to Python None.
    df = df.astype(object).where(pd.notna(df), None)

    df.to_sql(
        table_name,
        connection,
        if_exists="append",
        index=False
    )

    print(f"{table_name}: {len(df)} rows loaded")


def main():

    print("\n========== SQLITE WAREHOUSE LOAD ==========")
    print(f"Database: {DATABASE_PATH}")

    clean_data = {
        table: read_csv_safely(filename, columns)
        for table, (filename, columns) in FILES.items()
    }

    rejected_data = {
        table: read_csv_safely(filename, columns)
        for table, (filename, columns) in REJECT_FILES.items()
    }

    connection = sqlite3.connect(DATABASE_PATH)

    try:
        connection.execute("PRAGMA foreign_keys = ON")

        # Check parent-child relationships before loading.
        valid_lead_ids = set(clean_data["leads"]["lead_id"].dropna())

        for table in ["activities", "opportunities", "orders", "tickets"]:
            child_lead_ids = set(clean_data[table]["lead_id"].dropna())
            unknown_ids = child_lead_ids - valid_lead_ids

            if unknown_ids:
                raise ValueError(
                    f"{table} contains unknown lead IDs: "
                    f"{sorted(unknown_ids)[:10]}"
                )

        assignment_ids = set(
            clean_data["lifecycle_assignments"]["lead_id"].dropna()
        )

        if assignment_ids != valid_lead_ids:
            raise ValueError(
                "Lifecycle assignments do not match clean lead IDs."
            )

        # Create tables.
        connection.executescript(SCHEMA)

        # Clear old data in child-first order.
        # This makes rerunning the loader safe.
        delete_order = [
            "activities",
            "opportunities",
            "orders",
            "tickets",
            "lifecycle_assignments",
            "lead_scores_and_routing",
            "lead_id_mapping",
            "leads",
        ]

        for table in delete_order:
            connection.execute(f"DELETE FROM {table}")

        # Load parent table first.
        load_order = [
            "leads",
            "activities",
            "opportunities",
            "orders",
            "tickets",
            "lifecycle_assignments",
            "lead_scores_and_routing",
            "lead_id_mapping",
        ]

        for table in load_order:
            load_table(connection, table, clean_data[table])

        # Load rejected records separately.
        # These tables intentionally do not have foreign keys,
        # because rejected rows can have unknown parent IDs.
        for table, df in rejected_data.items():
            df.to_sql(
                table,
                connection,
                if_exists="replace",
                index=False
            )
            print(f"{table}: {len(df)} rows loaded")

        connection.commit()

        print("\n========== DATABASE ROW COUNTS ==========")

        all_tables = load_order + list(REJECT_FILES.keys())

        for table in all_tables:
            count = connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            print(f"{table}: {count}")

        print("\nPASS: Warehouse loaded successfully.")

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


if __name__ == "__main__":
    main()
