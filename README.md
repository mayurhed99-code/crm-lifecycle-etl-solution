# CRM Lifecycle ETL

## Overview

This repository contains an end-to-end implementation of Furnishka Tech Private Limited's CRM Lifecycle ETL assignment.

The solution processes five CRM source extracts—leads, activities, opportunities, orders, and tickets—and produces cleaned datasets, lead scores, lifecycle assignments, team work queues, a relational SQLite warehouse, and business analytics.

The workflow is orchestrated through `src/run_pipeline.py`. It includes data-quality validation, warehouse validation, and repeatable full-refresh execution.

See `ASSIGNMENT.md` for the original assignment requirements.

## Project structure

| Path | Purpose |
|---|---|
| `ASSIGNMENT.md` | Original assignment requirements |
| `data/raw/` | Five supplied CRM CSV extracts |
| `src/explore_data.py` | Source-data exploration |
| `src/investigate_anomalies.py` | Investigation of duplicates, unknown references, and future activities |
| `src/cleaning.py` | Lead validation, normalization, deduplication, and ID mapping |
| `src/cleaning_children.py` | Cleaning and validation of activities, opportunities, orders, and tickets |
| `src/validate_cleaning.py` | Validation of cleaned records and lead relationships |
| `src/scoring_routing.py` | Activity scoring, lifecycle classification, and team routing |
| `src/load_warehouse.py` | SQLite warehouse creation and loading |
| `src/check_warehouse.py` | Warehouse integrity and relationship checks |
| `src/generate_team_queues.py` | Generation of nine team work queues |
| `src/run_analytics.py` | Execution of analytics SQL |
| `src/run_pipeline.py` | End-to-end pipeline orchestration |
| `sql/analytics.sql` | Five required business analytics queries |
| `tests/` | Automated cleaning, scoring, and routing tests |
| `docs/DATA_DICTIONARY.md` | Source fields and data definitions |
| `docs/lifecycle_design.md` | Lifecycle stages, scoring, routing rules, and assumptions |
| `docs/decisions.md` | Implementation decisions, trade-offs, and limitations |
| `docx/` | Original assignment and data dictionary reference documents |
| `output/` | Generated cleaned data, rejects, mappings, assignments, and team queues |
| `database/` | Generated SQLite warehouse |
| `logs/` | ETL execution logs |

Generated outputs, the local database, logs, virtual environments, and caches are excluded from Git through `.gitignore`.

## Requirements and setup

Requirements:

- Python 3
- pandas 3.1.2
- pytest 9.2.0
- SQLite, included with Python through `sqlite3`

From the project root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python check_setup.py
```

## Running the pipeline

Run the complete ETL workflow:

```powershell
python src/run_pipeline.py
```

The orchestrator executes these stages:

1. Clean and deduplicate leads.
2. Clean child records and remap lead references.
3. Validate cleaned records and relationships.
4. Calculate lead scores and assign lifecycle stages and teams.
5. Load the SQLite warehouse.
6. Generate nine team work queues.
7. Execute the five analytics queries.
8. Validate warehouse integrity.

The fixed business date is **2026-11-16**. It is used to make date-dependent scoring and routing reproducible.

The warehouse loader performs a full refresh: existing warehouse rows are cleared and reloaded in dependency order. Repeated successful runs with the same source data and rules produce consistent row counts and assignments. This is a repeatable full-refresh workflow, not incremental loading.

## Validation and tests

Run the automated tests:

```powershell
python -m pytest tests/ -v
```

Validate cleaned data and lead relationships:

```powershell
python src/validate_cleaning.py
```

Validate warehouse tables, keys, relationships, assignments, and SQLite integrity:

```powershell
python src/check_warehouse.py
```

The current automated test suite reports **23 passed**.

The full pipeline was also executed twice successfully with consistent results.

## Implemented behavior

### Data cleaning and relationship handling

- Reads and normalizes the five source extracts.
- Validates and standardizes email addresses, phone numbers, country values, statuses, dates, and monetary amounts.
- Rejects unusable lead records and records rejection reasons.
- Deduplicates leads using normalized email addresses.
- Retains the earliest-created lead as the canonical record and merges selected missing attributes.
- Creates an original-to-canonical lead ID mapping.
- Remaps child records to canonical lead IDs.
- Quarantines child records with unknown lead references, rejected parents, invalid data, or duplicate activity records.
- Tracks raw, clean, and rejected record counts.

### Activity scoring

Activity weights:

| Activity | Points |
|---|---:|
| `web_visit` | 1 |
| `email_open` | 3 |
| `form_submit` | 10 |
| `call` | 15 |
| `meeting` | 20 |
| `demo_request` | 30 |

Scores use activities from the 90 days through the fixed business date. Future activities are excluded, and scores are capped at 100.

### Lifecycle classification and team routing

The implementation supports these lifecycle stages:

- Subscriber
- MQL
- SQL
- Opportunity
- Customer Onboarding
- Customer Service
- Customer Renewal
- Active Customer
- Win-back
- Reactivation
- Disqualified

Every clean lead receives exactly one lifecycle stage, team, priority, and human-readable routing reason.

Customer service, onboarding, renewal, and existing-customer conditions take precedence over prospect routing.

For non-customers, lost or disqualified states and opportunities take precedence over score-based SQL classification, followed by reactivation, MQL, and Subscriber.

Sales accounts with at least 500 employees are routed to Enterprise Sales. Smaller or unknown company sizes are routed to Inside Sales.

Service and renewal priorities reflect ticket severity, escalation status, and renewal timing.

See `docs/lifecycle_design.md` and `docs/decisions.md` for the detailed business rules and implementation trade-offs.

### Warehouse and team queues

The SQLite warehouse contains clean source tables, lifecycle assignments, lead scores and routing, lead ID mappings, and rejected-record tables.

The nine generated work queues are:

1. Inside Sales
2. Enterprise Sales
3. Customer Success (Onboarding)
4. Service
5. Renewals
6. Win-back
7. Account Management
8. Marketing Nurture
9. Reactivation

Queues are generated under `output/team_queues/` and sorted by priority and lead score.

### Analytics

`sql/analytics.sql` implements all five required analytics questions:

1. Lifecycle stage counts.
2. Team workload by priority.
3. Customer value within the 90-day renewal window.
4. Lead-source conversion to SQL or better.
5. High-severity active-ticket customers ranked by customer value.

All five queries have been executed successfully against the SQLite warehouse.

## Results from the current full run

Source record counts:

| Source | Raw records |
|---|---:|
| Leads | 259 |
| Activities | 963 |
| Opportunities | 99 |
| Orders | 68 |
| Tickets | 82 |

Clean and rejected records:

| Output | Clean records | Rejected or merged |
|---|---:|---|
| Leads | 240 | 9 rejected; 10 duplicate leads merged from 250 valid records |
| Activities | 946 | 17 rejected: 6 exact duplicates, 6 unknown lead IDs, 5 rejected-parent references |
| Opportunities | 99 | 0 rejected |
| Orders | 66 | 2 unknown lead IDs rejected |
| Tickets | 81 | 1 unknown lead ID rejected |

All clean child records reference valid clean leads.

The routing process generated 240 lifecycle assignments with no missing stage, team, or reason and no duplicate lead IDs.

Team queue counts:

| Team | Leads |
|---|---:|
| Inside Sales | 38 |
| Enterprise Sales | 11 |
| Customer Success (Onboarding) | 14 |
| Service | 17 |
| Renewals | 8 |
| Win-back | 16 |
| Account Management | 23 |
| Marketing Nurture | 103 |
| Reactivation | 10 |
| **Total** | **240** |

Lifecycle stage distribution:

| Lifecycle stage | Leads |
|---|---:|
| Subscriber | 70 |
| MQL | 31 |
| SQL | 26 |
| Opportunity | 23 |
| Active Customer | 23 |
| Customer Service | 17 |
| Win-back | 16 |
| Customer Onboarding | 14 |
| Reactivation | 10 |
| Customer Renewal | 8 |
| Disqualified | 2 |
| **Total** | **240** |

## Assumptions and limitations

- The fixed business date is used for reproducible date-dependent calculations.
- Lead deduplication uses normalized email addresses and retains the earliest-created valid record as canonical.
- Activity scoring uses the documented activity weights and a 90-day lookback window.
- Order amount is used as a proxy for customer value because the supplied extracts do not provide complete subscription revenue or customer health history.
- The warehouse currently uses full-refresh loading rather than incremental processing.
- The source data is limited to the fields and history supplied in the assignment.

Further implementation decisions and potential improvements are documented in `docs/decisions.md`.

## Data handling

The supplied CRM data is synthetic but belongs with this assignment workspace.

Do not upload the data or solution to a public repository. Use a private repository for submission, and do not commit credentials, tokens, or other secrets.