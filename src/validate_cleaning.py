
from pathlib import Path
import pandas as pd


# --------------------------------------------------
# PROJECT SETTINGS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_ROOT / "output"


CHILD_TABLES = [
    "activities",
    "opportunities",
    "orders",
    "tickets",
]


# --------------------------------------------------
# LOAD CSV SAFELY
# --------------------------------------------------

def read_csv_required(filename):
    path = OUTPUT_DIR / filename

    if not path.exists():
        raise FileNotFoundError(
            f"Required output file is missing: {path}"
        )

    return pd.read_csv(
        path,
        dtype=str,
        keep_default_na=False,
    )


# --------------------------------------------------
# VALIDATE CHILD REFERENCES
# --------------------------------------------------

def main():

    print("\n========== CLEANING VALIDATION ==========")

    errors = []

    clean_leads = read_csv_required("clean_leads.csv")
    mapping = read_csv_required("lead_id_mapping.csv")

    if "lead_id" not in clean_leads.columns:
        raise ValueError("clean_leads.csv is missing lead_id")

    if not {
        "original_lead_id",
        "canonical_lead_id",
    }.issubset(mapping.columns):
        raise ValueError("lead_id_mapping.csv has missing columns")

    valid_lead_ids = set(
        clean_leads["lead_id"].str.strip()
    )

    print("Clean leads:", len(valid_lead_ids))

    total_broken_references = 0

    for table in CHILD_TABLES:

        filename = f"clean_{table}.csv"
        df = read_csv_required(filename)

        if "lead_id" not in df.columns:
            raise ValueError(f"{filename} is missing lead_id")

        child_lead_ids = set(df["lead_id"].str.strip())

        broken_ids = child_lead_ids - valid_lead_ids

        broken_count = sum(
            1
            for lead_id in df["lead_id"].str.strip()
            if lead_id not in valid_lead_ids
        )

        total_broken_references += broken_count

        print(f"\n{table.upper()}")
        print("Clean records:", len(df))
        print("Broken lead references:", broken_count)

        if broken_count:
            errors.append(
                f"{table} has {broken_count} broken lead references"
            )

    # --------------------------------------------------
    # VALIDATE LEAD ID MAPPING
    # --------------------------------------------------

    duplicate_original_ids = mapping[
        mapping["original_lead_id"].duplicated(keep=False)
    ]

    invalid_canonical_ids = mapping[
        ~mapping["canonical_lead_id"].isin(valid_lead_ids)
    ]

    print("\n========== LEAD MAPPING ==========")
    print("Mapping rows:", len(mapping))
    print(
        "Duplicate original IDs:",
        len(duplicate_original_ids),
    )
    print(
        "Invalid canonical IDs:",
        len(invalid_canonical_ids),
    )

    if not duplicate_original_ids.empty:
        errors.append("Duplicate original IDs in lead mapping")

    if not invalid_canonical_ids.empty:
        errors.append("Invalid canonical IDs in lead mapping")

    # --------------------------------------------------
    # FINAL RESULT
    # --------------------------------------------------

    print("\n========== FINAL RESULT ==========")
    print("Total broken references:", total_broken_references)

    if errors:
        print("\nFAIL: Cleaning validation failed.")

        for error in errors:
            print("-", error)

        raise ValueError(
            "Cleaning validation failed. "
            "Review the errors above."
        )

    print("\nPASS: All clean child records reference valid leads.")
    print("PASS: Lead ID mapping is valid.")
    print("PASS: Cleaning validation completed successfully.")


if __name__ == "__main__":
    main()
