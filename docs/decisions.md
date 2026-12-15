
# Engineering and Business Decisions

## 1. Lead Deduplication

**Decision:** Normalize email addresses and use them to identify duplicate leads.

**Reason:** Email is the most reliable person-level identifier available in the supplied dataset.

**Implementation:** Keep the earliest created lead as the canonical record. Merge useful missing values from duplicate records and maintain a mapping from original lead IDs to canonical lead IDs.

**Trade-off:** Different people may share an email address, while the same person may use multiple email addresses. This assumption should be reviewed with the CRM business owner.

## 2. Contact Information Validation

**Decision:** A lead must have at least one valid contact method: email or phone.

**Reason:** Records without either contact method cannot be reliably used for sales or marketing follow-up.

**Implementation:** Reject leads with neither a valid email nor a valid phone number and preserve the rejection reason.

## 3. Date Parsing

**Decision:** Support three explicit date formats.

- YYYY-MM-DD
- DD/MM/YYYY
- DD-Mon-YYYY

**Reason:** The source files contain mixed date formats.

**Implementation:** Parse day-first dates explicitly to avoid confusing day and month values.

## 4. Activity Scoring

**Decision:** Use weighted activity scoring over the previous 90 days.

| Activity | Weight |
|---|---:|
| web_visit | 1 |
| email_open | 3 |
| form_submit | 10 |
| call | 15 |
| meeting | 20 |
| demo_request | 30 |

**Reason:** High-intent actions such as demo requests and meetings indicate stronger buying interest.

**Implementation:** Exclude future activities and cap the final score at 100.

## 5. Lifecycle Thresholds

**Decision:**

- MQL threshold: 25
- SQL threshold: 60
- Enterprise threshold: company size of 500 or more
- Renewal window: 90 days
- Onboarding window: 30 days

**Reason:** These are initial business rules chosen to produce actionable segments.

**Trade-off:** Thresholds should be reviewed with sales and marketing teams using conversion outcomes.

## 6. Routing Precedence

**Decision:** Customer service receives priority over onboarding, renewal, and general account management.

**Reason:** Active customer issues require attention before routine customer engagement.

**Decision:** Open opportunities take precedence over score-based SQL classification.

**Reason:** An existing opportunity already represents an active sales process.

## 7. Reactivation

**Decision:** Use the most recent historical activity date rather than lead creation date.

**Reason:** An old lead can still be actively engaging with the business.

**Implementation:** Exclude future activities when calculating the last activity date.

## 8. Customer Value

**Decision:** Use the sum of order amounts as a customer value proxy.

**Reason:** The supplied data does not contain sufficient subscription revenue history, margin, or churn information for a complete CLV calculation.

**Limitation:** This is not true lifetime value.

## 9. Warehouse Design

**Decision:** Use SQLite with separate relational tables.

**Reason:** SQLite meets the assignment requirements without requiring a database server.

**Implementation:** Use lead_id as the parent key for activities, opportunities, orders, tickets, and lifecycle assignments.

## 10. Idempotency

**Decision:** Refresh warehouse tables from the current cleaned CSV outputs on each run.

**Reason:** Repeated execution should not append duplicate records.

**Implementation:** Clear existing warehouse rows and reload them in a transaction.

**Limitation:** This is a full refresh, not an incremental ETL implementation.

## 11. Rejected Records

**Decision:** Preserve rejected records in separate files and warehouse audit tables.

**Reason:** No source record should disappear without an explanation.

## 12. Future Improvements

- Incremental loading.
- Configurable lifecycle rules.
- Daily lifecycle snapshots.
- Automated failure alerts.
- More complete CLV calculation.
- Business review of scoring and routing thresholds.

## 13. Operational Execution and Monitoring

**Execution:** The pipeline is run through `src/run_pipeline.py`, which executes the ETL scripts in dependency order.

**Logging:** Each run creates a timestamped log file under `logs/`. The log captures script output, row counts, execution status, and errors.

**Failure handling:** The runner stops when a stage returns a non-zero exit code. The log records the failed stage and preserves its error output.

**Bad-run detection:** A run should be considered unsuccessful if a stage fails, clean/rejected counts do not reconcile with raw input counts, referential integrity checks fail, or lifecycle assignments do not cover all clean leads.

**Scheduling:** In production, this script can be scheduled nightly using Windows Task Scheduler or an orchestration platform. A scheduled run should trigger an alert when the process exits unsuccessfully.

**Rule changes:** Lifecycle thresholds and routing rules should be versioned with an effective date. Historical assignments should be preserved in daily snapshots or versioned assignment tables rather than overwritten when business rules change.

**Current limitation:** The current warehouse uses a full refresh of the latest clean data. It does not yet maintain historical daily lifecycle snapshots or implement incremental loading.
