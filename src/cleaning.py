
from pathlib import Path
from datetime import datetime
import re
import pandas as pd


# --------------------------------------------------
# PROJECT SETTINGS
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "raw"
OUTPUT_DIR = BASE_DIR / "output"

TODAY = pd.Timestamp("2026-11-16")


# --------------------------------------------------
# CSV LOADING
# --------------------------------------------------

def load_csv(filename):
    return pd.read_csv(
        DATA_DIR / filename,
        dtype=str,
        keep_default_na=False
    )


# --------------------------------------------------
# DATE CLEANING
# --------------------------------------------------

def parse_mixed_date(value):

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
# EMAIL CLEANING
# --------------------------------------------------

def clean_email(value):

    if pd.isna(value):
        return ""

    email = str(value).strip().lower()

    if email == "":
        return ""

    email_pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

    if not re.match(email_pattern, email):
        return ""

    return email


# --------------------------------------------------
# PHONE CLEANING
# --------------------------------------------------

def clean_phone(value):

    if pd.isna(value):
        return ""

    phone = str(value).strip()

    if phone == "":
        return ""

    has_plus = phone.startswith("+")
    digits = re.sub(r"\D", "", phone)

    if len(digits) < 7 or len(digits) > 15:
        return ""

    return ("+" if has_plus else "") + digits


# --------------------------------------------------
# COUNTRY STANDARDIZATION
# --------------------------------------------------

def clean_country(value):

    if pd.isna(value):
        return ""

    country = str(value).strip().lower()

    country_mapping = {
        "india": "India",
        "in": "India",
        "usa": "United States",
        "us": "United States",
        "united states": "United States",
        "uk": "United Kingdom",
        "united kingdom": "United Kingdom",
        "germany": "Germany",
        "uae": "United Arab Emirates"
    }

    if country == "":
        return ""

    return country_mapping.get(country, country.title())


# --------------------------------------------------
# STATUS STANDARDIZATION
# --------------------------------------------------

def clean_lead_status(value):

    if pd.isna(value):
        return ""

    status = str(value).strip().lower()

    status_mapping = {
        "new": "New",
        "working": "Working",
        "qualified": "Qualified",
        "converted": "Converted",
        "lost": "Lost",
        "disqualified": "Disqualified"
    }

    return status_mapping.get(status, "")


# --------------------------------------------------
# AMOUNT CLEANING
# --------------------------------------------------

def clean_amount(value):

    if pd.isna(value):
        return None

    amount = str(value).strip()

    if amount == "":
        return None

    amount = amount.replace("$", "")
    amount = amount.replace(",", "")
    amount = amount.replace(" ", "")

    try:
        return float(amount)
    except ValueError:
        return None


# --------------------------------------------------
# COMPANY SIZE CLEANING
# --------------------------------------------------

def clean_company_size(value):

    if pd.isna(value):
        return None

    value = str(value).strip()

    if value == "":
        return None

    try:
        size = int(value)

        if size < 0:
            return None

        return size

    except ValueError:
        return None


# --------------------------------------------------
# CLEAN AND VALIDATE INDIVIDUAL LEADS
# --------------------------------------------------

def clean_lead_records(leads):

    clean_records = []
    rejected_records = []

    for _, row in leads.iterrows():

        record = row.to_dict()
        reasons = []

        # Required identifier
        lead_id = str(row["lead_id"]).strip()

        if lead_id == "":
            reasons.append("missing_lead_id")

        # Required name fields
        first_name = str(row["first_name"]).strip()
        last_name = str(row["last_name"]).strip()

        if first_name == "":
            reasons.append("missing_first_name")

        if last_name == "":
            reasons.append("missing_last_name")

        # Normalize contact information
        email = clean_email(row["email"])
        phone = clean_phone(row["phone"])

        # At least one usable contact method is required
        if email == "" and phone == "":
            reasons.append("missing_valid_email_and_phone")

        # Parse creation date
        created_date = parse_mixed_date(row["created_date"])

        if pd.isna(created_date):
            reasons.append("invalid_or_missing_created_date")

        # Normalize lead status
        lead_status = clean_lead_status(row["lead_status"])

        if lead_status == "":
            reasons.append("invalid_or_missing_lead_status")

        # If any critical validation fails, quarantine the record
        if reasons:

            record["reject_reason"] = ";".join(reasons)
            rejected_records.append(record)

            continue

        # Standardize accepted lead fields
        record["lead_id"] = lead_id
        record["first_name"] = first_name
        record["last_name"] = last_name
        record["email"] = email
        record["phone"] = phone

        record["company"] = str(row["company"]).strip()
        record["company_size"] = clean_company_size(
            row["company_size"]
        )

        record["industry"] = str(row["industry"]).strip()
        record["country"] = clean_country(row["country"])
        record["source"] = str(row["source"]).strip()
        record["lead_status"] = lead_status

        record["created_date"] = created_date.strftime("%Y-%m-%d")
        record["owner"] = str(row["owner"]).strip()

        clean_records.append(record)

    return clean_records, rejected_records


# --------------------------------------------------
# DEDUPLICATE LEADS BY NORMALIZED EMAIL
# --------------------------------------------------

def deduplicate_leads(clean_leads):

    if not clean_leads:
        return [], []

    df = pd.DataFrame(clean_leads)

    # Temporary field used only for matching
    df["normalized_email"] = df["email"].str.strip().str.lower()

    # Parse dates for chronological sorting
    df["parsed_created_date"] = pd.to_datetime(
        df["created_date"],
        format="%Y-%m-%d",
        errors="coerce"
    )

    # Start with every lead mapped to itself
    lead_mapping = {
        lead_id: lead_id
        for lead_id in df["lead_id"]
    }

    canonical_records = []

    # Leads without email cannot be matched by email.
    # Keep them as individual records.
    blank_email_leads = df[
        df["normalized_email"] == ""
    ]

    for _, row in blank_email_leads.iterrows():
        canonical_records.append(row.to_dict())

    # Group leads that have a usable email
    email_groups = df[
        df["normalized_email"] != ""
    ].groupby("normalized_email", sort=True)

    # Fields to fill when the canonical record has missing values
    merge_fields = [
        "phone",
        "company",
        "company_size",
        "industry",
        "country",
        "source",
        "owner"
    ]

    for normalized_email, group in email_groups:

        # Keep the earliest-created record
        group = group.sort_values(
            ["parsed_created_date", "lead_id"],
            ascending=[True, True],
            kind="stable"
        )

        canonical = group.iloc[0].to_dict()

        canonical_id = canonical["lead_id"]

        # Merge useful nonblank values from duplicate records
        for _, duplicate in group.iloc[1:].iterrows():

            duplicate_id = duplicate["lead_id"]

            lead_mapping[duplicate_id] = canonical_id

            for field in merge_fields:

                current_value = canonical[field]
                duplicate_value = duplicate[field]

                if (
                    current_value is None
                    or pd.isna(current_value)
                    or str(current_value).strip() == ""
                ):

                    if (
                        duplicate_value is not None
                        and not pd.isna(duplicate_value)
                        and str(duplicate_value).strip() != ""
                    ):
                        canonical[field] = duplicate_value

        canonical["email"] = normalized_email

        canonical_records.append(canonical)

    # Remove temporary investigation columns
    final_leads = pd.DataFrame(canonical_records)

    final_leads = final_leads.drop(
        columns=[
            "normalized_email",
            "parsed_created_date"
        ],
        errors="ignore"
    )

    # Create the lead ID mapping output
    mapping_records = [
        {
            "original_lead_id": original_id,
            "canonical_lead_id": canonical_id
        }
        for original_id, canonical_id in lead_mapping.items()
    ]

    mapping_df = pd.DataFrame(mapping_records)

    return final_leads.to_dict("records"), mapping_df


# --------------------------------------------------
# MAIN LEAD CLEANING PIPELINE
# --------------------------------------------------

def main():

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("\n========== LEAD CLEANING PIPELINE ==========")

    # Step 1: Extract
    leads = load_csv("leads.csv")

    print("Raw lead records:", len(leads))

    # Step 2: Clean and validate
    clean_records, rejected_records = clean_lead_records(leads)

    print("Valid leads before deduplication:", len(clean_records))
    print("Rejected leads:", len(rejected_records))

    # Step 3: Deduplicate
    final_leads, mapping_df = deduplicate_leads(clean_records)

    print("Clean leads after deduplication:", len(final_leads))

    # Step 4: Save clean leads
    clean_df = pd.DataFrame(final_leads)

    clean_df.to_csv(
        OUTPUT_DIR / "clean_leads.csv",
        index=False
    )

    # Step 5: Save rejected leads
    rejected_df = pd.DataFrame(rejected_records)

    rejected_df.to_csv(
        OUTPUT_DIR / "rejected_leads.csv",
        index=False
    )

    # Step 6: Save lead ID mapping
    mapping_df.to_csv(
        OUTPUT_DIR / "lead_id_mapping.csv",
        index=False
    )

    # Step 7: Log counts
    print("\n========== ROW COUNT SUMMARY ==========")

    print("Raw leads:", len(leads))
    print("Rejected leads:", len(rejected_df))
    print("Valid before deduplication:", len(clean_records))
    print("Final clean leads:", len(clean_df))

    print(
        "Duplicate leads merged:",
        len(clean_records) - len(clean_df)
    )

    print("\nOutput files saved in:", OUTPUT_DIR)

    print("\nLead cleaning completed!")


if __name__ == "__main__":
    main()
