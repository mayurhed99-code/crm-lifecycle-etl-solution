from pathlib import Path
from collections import defaultdict

import pandas as pd

from cleaning import load_csv, parse_mixed_date, clean_amount


# --------------------------------------------------
# PROJECT SETTINGS
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"

TABLE_CONFIG = {
    "activities": {
        "id_column": "activity_id",
        "required_columns": [
            "activity_id", "lead_id", "activity_type", "activity_date"
        ],
    },
    "opportunities": {
        "id_column": "opp_id",
        "required_columns": [
            "opp_id", "lead_id", "stage", "amount", "close_date"
        ],
    },
    "orders": {
        "id_column": "order_id",
        "required_columns": [
            "order_id", "lead_id", "order_date",
            "amount", "contract_end_date"
        ],
    },
    "tickets": {
        "id_column": "ticket_id",
        "required_columns": [
            "ticket_id", "lead_id", "opened_date", "status", "severity"
        ],
    },
}


# --------------------------------------------------
# GENERAL HELPERS
# --------------------------------------------------

def text_value(value):
    """Convert a source value to trimmed text; treat nulls as blank."""
    if value is None or pd.isna(value):
        return ""
    return str(value).strip()


def normalize_value(value):
    """Normalize text for case-insensitive comparisons."""
    return text_value(value).lower()


def require_columns(df, required_columns, filename):
    """Fail early if a source file does not contain required columns."""
    missing = sorted(set(required_columns) - set(df.columns))
    if missing:
        raise ValueError(
            f"{filename} is missing required columns: {missing}"
        )


def load_raw_table(table_name):
    """Load a required raw child table and validate its schema."""
    filename = f"{table_name}.csv"

    try:
        df = load_csv(filename)
    except FileNotFoundError:
        raise FileNotFoundError(
            f"Required raw input file is missing: data/raw/{filename}"
        )

    require_columns(
        df,
        TABLE_CONFIG[table_name]["required_columns"],
        filename,
    )

    return df


def normalize_opportunity_stage(value):
    mapping = {
        "qualification": "Qualification",
        "proposal": "Proposal",
        "negotiation": "Negotiation",
        "closed won": "Closed Won",
        "closed lost": "Closed Lost",
    }
    return mapping.get(normalize_value(value), "")


def normalize_activity_type(value):
    mapping = {
        "web_visit": "web_visit",
        "email_open": "email_open",
        "form_submit": "form_submit",
        "call": "call",
        "meeting": "meeting",
        "demo_request": "demo_request",
    }
    return mapping.get(normalize_value(value), "")


def normalize_ticket_status(value):
    mapping = {
        "open": "Open",
        "pending": "Pending",
        "escalated": "Escalated",
        "closed": "Closed",
    }
    return mapping.get(normalize_value(value), "")


def normalize_ticket_severity(value):
    mapping = {
        "low": "Low",
        "medium": "Medium",
        "high": "High",
    }
    return mapping.get(normalize_value(value), "")


# --------------------------------------------------
# DATE AND AMOUNT VALIDATION
# --------------------------------------------------

def clean_date_field(record, field_name, required=True):
    original_value = text_value(record.get(field_name, ""))

    if not original_value:
        if required:
            return None, f"missing_{field_name}"
        return "", None

    parsed_date = parse_mixed_date(original_value)

    if pd.isna(parsed_date):
        return None, f"invalid_{field_name}"

    return parsed_date.strftime("%Y-%m-%d"), None


def clean_amount_field(record, field_name):
    original_value = text_value(record.get(field_name, ""))

    if not original_value:
        return None, f"missing_{field_name}"

    amount = clean_amount(original_value)

    if amount is None or pd.isna(amount):
        return None, f"invalid_{field_name}"

    try:
        amount = float(amount)
    except (TypeError, ValueError):
        return None, f"invalid_{field_name}"

    if amount < 0:
        return None, f"negative_{field_name}"

    return amount, None


# --------------------------------------------------
# LOAD AND VALIDATE LEAD MAPPING
# --------------------------------------------------

def load_lead_information():
    """Load original IDs, valid canonical IDs, and original-to-canonical map."""
    original_leads = load_csv("leads.csv")

    clean_leads_path = OUTPUT_DIR / "clean_leads.csv"
    mapping_path = OUTPUT_DIR / "lead_id_mapping.csv"

    if not clean_leads_path.exists():
        raise FileNotFoundError(
            "Required file is missing: output/clean_leads.csv. "
            "Run src/cleaning.py first."
        )

    if not mapping_path.exists():
        raise FileNotFoundError(
            "Required file is missing: output/lead_id_mapping.csv. "
            "Run src/cleaning.py first."
        )

    clean_leads = pd.read_csv(
        clean_leads_path,
        dtype=str,
        keep_default_na=False,
    )
    mapping = pd.read_csv(
        mapping_path,
        dtype=str,
        keep_default_na=False,
    )

    require_columns(original_leads, ["lead_id"], "leads.csv")
    require_columns(clean_leads, ["lead_id"], "clean_leads.csv")
    require_columns(
        mapping,
        ["original_lead_id", "canonical_lead_id"],
        "lead_id_mapping.csv",
    )

    original_lead_ids = {
        text_value(value)
        for value in original_leads["lead_id"]
        if text_value(value)
    }

    valid_lead_ids = {
        text_value(value)
        for value in clean_leads["lead_id"]
        if text_value(value)
    }

    if mapping["original_lead_id"].duplicated().any():
        duplicates = mapping.loc[
            mapping["original_lead_id"].duplicated(keep=False),
            "original_lead_id",
        ].tolist()
        raise ValueError(
            "lead_id_mapping.csv contains duplicate original IDs: "
            f"{duplicates[:10]}"
        )

    lead_id_mapping = {
        text_value(original): text_value(canonical)
        for original, canonical in zip(
            mapping["original_lead_id"],
            mapping["canonical_lead_id"],
        )
    }

    if not original_lead_ids:
        raise ValueError("The original leads file contains no usable lead IDs.")

    if not valid_lead_ids:
        raise ValueError("clean_leads.csv contains no valid lead IDs.")

    invalid_mapping_targets = {
        original: canonical
        for original, canonical in lead_id_mapping.items()
        if not canonical or canonical not in valid_lead_ids
    }

    if invalid_mapping_targets:
        raise ValueError(
            "Lead mapping points to missing canonical leads: "
            f"{list(invalid_mapping_targets.items())[:10]}"
        )

    return original_lead_ids, valid_lead_ids, lead_id_mapping


def remap_lead_id(
    record,
    original_lead_ids,
    valid_lead_ids,
    lead_id_mapping,
):
    original_id = text_value(record.get("lead_id", ""))

    if not original_id:
        return None, "missing_lead_id"

    if original_id not in original_lead_ids:
        return None, "unknown_lead_id"

    if original_id not in lead_id_mapping:
        return None, "parent_lead_rejected"

    canonical_id = lead_id_mapping[original_id]

    if canonical_id not in valid_lead_ids:
        return None, "canonical_lead_not_found"

    return canonical_id, None


# --------------------------------------------------
# CHILD ID DUPLICATE HANDLING
# --------------------------------------------------

def row_signature(record, columns):
    """Create a stable signature for detecting exact duplicate source rows."""
    return tuple(text_value(record.get(column, "")) for column in columns)


def classify_duplicate_ids(df, id_column):
    """
    Return duplicate decisions by row index.

    - Exact repeated rows: keep the first, reject later copies.
    - Same ID with different row contents: reject every row in that ID group.
    - Blank IDs: leave for normal missing-ID validation.
    """
    grouped_indices = defaultdict(list)

    for index, value in df[id_column].items():
        record_id = text_value(value)
        if record_id:
            grouped_indices[record_id].append(index)

    decisions = {}

    for record_id, indices in grouped_indices.items():
        if len(indices) < 2:
            continue

        signatures = {
            row_signature(df.loc[index].to_dict(), list(df.columns))
            for index in indices
        }

        if len(signatures) > 1:
            for index in indices:
                decisions[index] = "conflicting_duplicate_id"
        else:
            # Identical copies: keep the first and quarantine the rest.
            for index in indices[1:]:
                decisions[index] = "duplicate_record"

    return decisions


# --------------------------------------------------
# GENERIC TABLE PROCESSOR
# --------------------------------------------------

def process_table(
    table_name,
    original_lead_ids,
    valid_lead_ids,
    lead_id_mapping,
):
    df = load_raw_table(table_name)
    id_column = TABLE_CONFIG[table_name]["id_column"]

    print(f"\n========== CLEANING {table_name.upper()} ==========")
    print("Raw records:", len(df))

    duplicate_decisions = classify_duplicate_ids(df, id_column)

    clean_records = []
    rejected_records = []

    for index, row in df.iterrows():
        record = row.to_dict()
        reasons = []

        # Do not choose an arbitrary winner when an ID has conflicting data.
        duplicate_reason = duplicate_decisions.get(index)

        if duplicate_reason == "conflicting_duplicate_id":
            record["reject_reason"] = (
                f"conflicting_duplicate_{id_column}"
            )
            rejected_records.append(record)
            continue

        if duplicate_reason == "duplicate_record":
            duplicate_labels = {
                "activities": "activity",
                "opportunities": "opportunity",
                "orders": "order",
                "tickets": "ticket",
            }
            record["reject_reason"] = (
                f"duplicate_{duplicate_labels[table_name]}_record"
            )
            rejected_records.append(record)
            continue

        record_id = text_value(record.get(id_column, ""))

        if not record_id:
            reasons.append(f"missing_{id_column}")

        canonical_id, parent_error = remap_lead_id(
            record,
            original_lead_ids,
            valid_lead_ids,
            lead_id_mapping,
        )

        if parent_error:
            reasons.append(parent_error)

        # Table-specific field cleaning.
        if table_name == "activities":
            activity_type = normalize_activity_type(
                record.get("activity_type", "")
            )
            if not activity_type:
                reasons.append("invalid_activity_type")

            activity_date, date_error = clean_date_field(
                record, "activity_date"
            )
            if date_error:
                reasons.append(date_error)

            record["activity_type"] = activity_type
            record["activity_date"] = activity_date

        elif table_name == "opportunities":
            stage = normalize_opportunity_stage(
                record.get("stage", "")
            )
            if not stage:
                reasons.append("invalid_opportunity_stage")

            amount, amount_error = clean_amount_field(record, "amount")
            if amount_error:
                reasons.append(amount_error)

            # Close date may be blank while an opportunity is open.
            close_date, date_error = clean_date_field(
                record, "close_date", required=False
            )
            if date_error:
                reasons.append(date_error)

            record["stage"] = stage
            record["amount"] = amount
            record["close_date"] = close_date

        elif table_name == "orders":
            order_date, order_date_error = clean_date_field(
                record, "order_date"
            )
            if order_date_error:
                reasons.append(order_date_error)

            contract_end_date, contract_error = clean_date_field(
                record, "contract_end_date", required=False
            )
            if contract_error:
                reasons.append(contract_error)

            amount, amount_error = clean_amount_field(record, "amount")
            if amount_error:
                reasons.append(amount_error)

            record["order_date"] = order_date
            record["contract_end_date"] = contract_end_date
            record["amount"] = amount

        elif table_name == "tickets":
            opened_date, date_error = clean_date_field(
                record, "opened_date"
            )
            if date_error:
                reasons.append(date_error)

            status = normalize_ticket_status(record.get("status", ""))
            if not status:
                reasons.append("invalid_ticket_status")

            severity = normalize_ticket_severity(
                record.get("severity", "")
            )
            if not severity:
                reasons.append("invalid_ticket_severity")

            record["opened_date"] = opened_date
            record["status"] = status
            record["severity"] = severity

        if reasons:
            record["reject_reason"] = ";".join(reasons)
            rejected_records.append(record)
            continue

        record[id_column] = record_id
        record["lead_id"] = canonical_id
        clean_records.append(record)

    return df, clean_records, rejected_records


# --------------------------------------------------
# SAVE OUTPUTS AND RECONCILE COUNTS
# --------------------------------------------------

def save_results(
    table_name,
    raw_count,
    clean_records,
    rejected_records,
    source_columns,
):
    clean_columns = list(source_columns)
    rejected_columns = list(source_columns) + ["reject_reason"]

    clean_df = pd.DataFrame(clean_records, columns=clean_columns)
    rejected_df = pd.DataFrame(rejected_records, columns=rejected_columns)

    clean_count = len(clean_df)
    rejected_count = len(rejected_df)
    reconciled_count = clean_count + rejected_count

    print(f"\n{table_name.upper()} ROW COUNTS")
    print("Raw:", raw_count)
    print("Clean:", clean_count)
    print("Rejected:", rejected_count)
    print("Clean + rejected:", reconciled_count)

    if reconciled_count != raw_count:
        raise ValueError(
            f"{table_name}: row counts do not reconcile. "
            f"Raw={raw_count}, clean={clean_count}, "
            f"rejected={rejected_count}."
        )

    clean_path = OUTPUT_DIR / f"clean_{table_name}.csv"
    rejected_path = OUTPUT_DIR / f"rejected_{table_name}.csv"

    clean_df.to_csv(clean_path, index=False)
    rejected_df.to_csv(rejected_path, index=False)

    if not rejected_df.empty:
        print("\nRejection reasons:")
        print(
            rejected_df["reject_reason"]
            .value_counts()
            .to_string()
        )

    print(f"Saved: {clean_path}")
    print(f"Saved: {rejected_path}")


# --------------------------------------------------
# MAIN PIPELINE
# --------------------------------------------------

def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("\n========== CHILD TABLE CLEANING PIPELINE ==========")

    (
        original_lead_ids,
        valid_lead_ids,
        lead_id_mapping,
    ) = load_lead_information()

    for table_name in (
        "activities",
        "opportunities",
        "orders",
        "tickets",
    ):
        raw_df, clean_records, rejected_records = process_table(
            table_name,
            original_lead_ids,
            valid_lead_ids,
            lead_id_mapping,
        )

        save_results(
            table_name=table_name,
            raw_count=len(raw_df),
            clean_records=clean_records,
            rejected_records=rejected_records,
            source_columns=list(raw_df.columns),
        )

    print("\nAll child tables cleaned successfully.")
    print("All raw row counts reconciled against clean and rejected rows.")


if __name__ == "__main__":
    main()
