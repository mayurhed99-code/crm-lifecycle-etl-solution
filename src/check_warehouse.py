from pathlib import Path
import sqlite3
import sys


# --------------------------------------------------
# PROJECT SETTINGS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATABASE_PATH = PROJECT_ROOT / "database" / "crm_warehouse.db"

EXPECTED_TABLES = [
    "leads",
    "activities",
    "opportunities",
    "orders",
    "tickets",
    "lifecycle_assignments",
    "lead_scores_and_routing",
    "lead_id_mapping",
    "rejected_leads",
    "rejected_activities",
    "rejected_opportunities",
    "rejected_orders",
    "rejected_tickets",
]

# Child table -> its unique primary/business key.
CHILD_PRIMARY_KEYS = {
    "activities": "activity_id",
    "opportunities": "opp_id",
    "orders": "order_id",
    "tickets": "ticket_id",
}

REQUIRED_COLUMNS = {
    "leads": {"lead_id"},
    "activities": {"activity_id", "lead_id"},
    "opportunities": {"opp_id", "lead_id"},
    "orders": {"order_id", "lead_id"},
    "tickets": {"ticket_id", "lead_id"},
    "lifecycle_assignments": {
        "lead_id", "lifecycle_stage", "team_owner", "priority",
        "routing_reason",
    },
    "lead_scores_and_routing": {"lead_id"},
    "lead_id_mapping": {"original_lead_id", "canonical_lead_id"},
}


# --------------------------------------------------
# DATABASE HELPERS
# --------------------------------------------------

def get_table_names(connection):
    rows = connection.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
          AND name NOT LIKE 'sqlite_%'
    """).fetchall()

    return {row[0] for row in rows}


def get_columns(connection, table_name):
    # Table names are checked against sqlite_master before use.
    rows = connection.execute(
        f'PRAGMA table_info("{table_name}")'
    ).fetchall()

    return {row[1] for row in rows}


def count_rows(connection, table_name):
    # Table names originate from the fixed EXPECTED_TABLES list.
    return connection.execute(
        f'SELECT COUNT(*) FROM "{table_name}"'
    ).fetchone()[0]


def count_duplicate_keys(connection, table_name, key_column):
    query = f"""
        SELECT COUNT(*)
        FROM (
            SELECT "{key_column}"
            FROM "{table_name}"
            GROUP BY "{key_column}"
            HAVING COUNT(*) > 1
        )
    """
    return connection.execute(query).fetchone()[0]


def count_null_keys(connection, table_name, key_column):
    query = f"""
        SELECT COUNT(*)
        FROM "{table_name}"
        WHERE "{key_column}" IS NULL
           OR TRIM(CAST("{key_column}" AS TEXT)) = ''
    """
    return connection.execute(query).fetchone()[0]


def count_broken_references(connection, child_table):
    query = f"""
        SELECT COUNT(*)
        FROM "{child_table}" AS child
        LEFT JOIN leads AS parent
            ON child.lead_id = parent.lead_id
        WHERE parent.lead_id IS NULL
    """
    return connection.execute(query).fetchone()[0]


# --------------------------------------------------
# VALIDATION
# --------------------------------------------------

def main():
    print("\n========== WAREHOUSE VALIDATION ==========")
    print(f"Database: {DATABASE_PATH}")

    if not DATABASE_PATH.exists():
        raise FileNotFoundError(
            f"Warehouse database does not exist: {DATABASE_PATH}. "
            "Run src/load_warehouse.py first."
        )

    errors = []

    # Open in read-only mode so validation cannot modify the warehouse.
    database_uri = DATABASE_PATH.resolve().as_uri() + "?mode=ro"

    with sqlite3.connect(database_uri, uri=True) as connection:
        connection.execute("PRAGMA foreign_keys = ON")

        # 1. Check that all expected tables exist.
        existing_tables = get_table_names(connection)
        missing_tables = sorted(set(EXPECTED_TABLES) - existing_tables)

        print("\n--- Table existence and row counts ---")

        if missing_tables:
            errors.append(
                f"Missing warehouse tables: {', '.join(missing_tables)}"
            )

        for table in EXPECTED_TABLES:
            if table not in existing_tables:
                print(f"{table}: MISSING")
                continue

            print(f"{table}: {count_rows(connection, table)}")

        # 2. Check required columns.
        print("\n--- Required column checks ---")

        for table, required_columns in REQUIRED_COLUMNS.items():
            if table not in existing_tables:
                continue

            actual_columns = get_columns(connection, table)
            missing_columns = sorted(required_columns - actual_columns)

            if missing_columns:
                errors.append(
                    f"{table} is missing columns: {missing_columns}"
                )
                print(f"{table}: FAIL - missing {missing_columns}")
            else:
                print(f"{table}: PASS")

        # Stop further SQL checks if required tables/columns are absent.
        if errors:
            raise ValueError("; ".join(errors))

        # 3. Check unique and nonblank lead IDs.
        print("\n--- Lead primary-key checks ---")

        duplicate_leads = count_duplicate_keys(
            connection, "leads", "lead_id"
        )
        null_leads = count_null_keys(
            connection, "leads", "lead_id"
        )

        print(f"Duplicate lead IDs: {duplicate_leads}")
        print(f"Blank/null lead IDs: {null_leads}")

        if duplicate_leads:
            errors.append(f"Found {duplicate_leads} duplicate lead IDs")

        if null_leads:
            errors.append(f"Found {null_leads} blank/null lead IDs")

        # 4. Check child table keys.
        print("\n--- Child primary-key checks ---")

        for table, key_column in CHILD_PRIMARY_KEYS.items():
            duplicates = count_duplicate_keys(
                connection, table, key_column
            )
            null_keys = count_null_keys(
                connection, table, key_column
            )

            print(
                f"{table}.{key_column}: "
                f"duplicates={duplicates}, blank/null={null_keys}"
            )

            if duplicates:
                errors.append(
                    f"{table} has {duplicates} duplicate {key_column} values"
                )

            if null_keys:
                errors.append(
                    f"{table} has {null_keys} blank/null {key_column} values"
                )

        # 5. Check child-to-lead references in every child table.
        print("\n--- Child-to-lead referential integrity ---")

        for table in CHILD_PRIMARY_KEYS:
            broken = count_broken_references(connection, table)
            print(f"Broken {table} references: {broken}")

            if broken:
                errors.append(
                    f"{table} has {broken} references to missing leads"
                )

        # 6. Check exactly one assignment for every clean lead.
        print("\n--- Lifecycle assignment coverage ---")

        lead_count = count_rows(connection, "leads")
        assignment_count = count_rows(
            connection, "lifecycle_assignments"
        )

        duplicate_assignments = count_duplicate_keys(
            connection, "lifecycle_assignments", "lead_id"
        )

        missing_assignments = connection.execute("""
            SELECT COUNT(*)
            FROM leads AS l
            LEFT JOIN lifecycle_assignments AS a
                ON l.lead_id = a.lead_id
            WHERE a.lead_id IS NULL
        """).fetchone()[0]

        orphan_assignments = connection.execute("""
            SELECT COUNT(*)
            FROM lifecycle_assignments AS a
            LEFT JOIN leads AS l
                ON a.lead_id = l.lead_id
            WHERE l.lead_id IS NULL
        """).fetchone()[0]

        print(f"Clean leads: {lead_count}")
        print(f"Lifecycle assignments: {assignment_count}")
        print(f"Duplicate assignments: {duplicate_assignments}")
        print(f"Leads without assignments: {missing_assignments}")
        print(f"Assignments without leads: {orphan_assignments}")

        if assignment_count != lead_count:
            errors.append(
                f"Assignment count ({assignment_count}) does not match "
                f"clean lead count ({lead_count})"
            )

        if duplicate_assignments:
            errors.append(
                f"Found {duplicate_assignments} duplicate lifecycle assignments"
            )

        if missing_assignments:
            errors.append(
                f"Found {missing_assignments} leads without assignments"
            )

        if orphan_assignments:
            errors.append(
                f"Found {orphan_assignments} assignments without clean leads"
            )

        # 7. Check assignment fields are populated.
        print("\n--- Assignment field checks ---")

        incomplete_assignments = connection.execute("""
            SELECT COUNT(*)
            FROM lifecycle_assignments
            WHERE lifecycle_stage IS NULL
               OR TRIM(CAST(lifecycle_stage AS TEXT)) = ''
               OR team_owner IS NULL
               OR TRIM(CAST(team_owner AS TEXT)) = ''
               OR priority IS NULL
               OR TRIM(CAST(priority AS TEXT)) = ''
               OR routing_reason IS NULL
               OR TRIM(CAST(routing_reason AS TEXT)) = ''
        """).fetchone()[0]

        print(f"Incomplete assignments: {incomplete_assignments}")

        if incomplete_assignments:
            errors.append(
                f"Found {incomplete_assignments} incomplete assignments"
            )

        # 8. Check lead mapping targets.
        print("\n--- Lead ID mapping checks ---")

        broken_mapping_targets = connection.execute("""
            SELECT COUNT(*)
            FROM lead_id_mapping AS m
            LEFT JOIN leads AS l
                ON m.canonical_lead_id = l.lead_id
            WHERE l.lead_id IS NULL
        """).fetchone()[0]

        duplicate_original_mappings = count_duplicate_keys(
            connection, "lead_id_mapping", "original_lead_id"
        )

        print(f"Invalid canonical mapping targets: {broken_mapping_targets}")
        print(f"Duplicate original lead mappings: {duplicate_original_mappings}")

        if broken_mapping_targets:
            errors.append(
                f"Found {broken_mapping_targets} invalid canonical mapping targets"
            )

        if duplicate_original_mappings:
            errors.append(
                f"Found {duplicate_original_mappings} duplicate original lead mappings"
            )

        # 9. Check SQLite's declared foreign-key constraints.
        print("\n--- SQLite foreign-key check ---")

        foreign_key_errors = []

        for row in connection.execute("PRAGMA foreign_key_check").fetchall():
            foreign_key_errors.append(row)

        print(f"Foreign-key violations: {len(foreign_key_errors)}")

        if foreign_key_errors:
            errors.append(
                f"SQLite reports {len(foreign_key_errors)} foreign-key violations"
            )

    # 10. Final result.
    print("\n========== FINAL VALIDATION RESULT ==========")

    if errors:
        print("FAIL: Warehouse integrity validation failed.")

        for error in errors:
            print(f" - {error}")

        raise ValueError(
            f"Warehouse validation failed with {len(errors)} issue(s)."
        )

    print("PASS: All warehouse integrity checks passed.")
    print("PASS: All clean leads have exactly one complete assignment.")
    print("PASS: All child records reference valid leads.")
    print("PASS: All child business IDs are unique and populated.")
    print("PASS: Lead mapping targets are valid.")
    print("PASS: SQLite foreign-key integrity is valid.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\nWAREHOUSE VALIDATION ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
