
from pathlib import Path
import sqlite3


PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATABASE_PATH = PROJECT_ROOT / "database" / "crm_warehouse.db"
SQL_PATH = PROJECT_ROOT / "sql" / "analytics.sql"


def main():

    print("\n========== CRM ANALYTICS ==========")

    sql_text = SQL_PATH.read_text(encoding="utf-8")

    # Each query starts with a comment like:
    # -- QUERY: 1. Lead counts by lifecycle stage
    sections = sql_text.split("-- QUERY:")

    with sqlite3.connect(DATABASE_PATH) as connection:

        for section in sections[1:]:

            lines = section.strip().splitlines()

            title = lines[0].strip()
            query = "\n".join(lines[1:]).strip()

            if not query:
                continue

            print(f"\n\n========== {title} ==========")

            cursor = connection.execute(query)

            columns = [
                description[0]
                for description in cursor.description
            ]

            rows = cursor.fetchall()

            print(" | ".join(columns))
            print("-" * 90)

            if not rows:
                print("No matching records.")
                continue

            for row in rows:
                print(" | ".join(
                    str(value) if value is not None else "NULL"
                    for value in row
                ))

            print(f"\nRows returned: {len(rows)}")


if __name__ == "__main__":
    main()
