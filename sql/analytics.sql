
-- QUERY: 1. Lead counts by lifecycle stage

SELECT
    lifecycle_stage,
    COUNT(*) AS lead_count
FROM lifecycle_assignments
GROUP BY lifecycle_stage
ORDER BY lead_count DESC, lifecycle_stage;


-- QUERY: 2. Team workload by priority

SELECT
    team_owner,
    priority,
    COUNT(*) AS lead_count
FROM lifecycle_assignments
GROUP BY team_owner, priority
ORDER BY team_owner, priority;


-- QUERY: 3. Customers in the 90-day renewal window

SELECT
    lead_id,
    company,
    total_order_value AS customer_value,
    order_count,
    next_contract_end_date
FROM lifecycle_assignments
WHERE order_count > 0
  AND next_contract_end_date IS NOT NULL
  AND date(next_contract_end_date) >= date('2026-11-16')
  AND date(next_contract_end_date) <= date('2026-11-16', '+90 days')
ORDER BY date(next_contract_end_date), customer_value DESC;


-- QUERY: 4. Lead source with the best SQL-or-better conversion share

SELECT
    source,
    COUNT(*) AS total_leads,
    SUM(
        CASE
            WHEN lifecycle_stage IN ('SQL', 'Opportunity')
            THEN 1
            ELSE 0
        END
    ) AS sql_or_better_leads,
    ROUND(
        100.0 * SUM(
            CASE
                WHEN lifecycle_stage IN ('SQL', 'Opportunity')
                THEN 1
                ELSE 0
            END
        ) / COUNT(*),
        2
    ) AS conversion_percentage
FROM lifecycle_assignments
GROUP BY source
ORDER BY conversion_percentage DESC, total_leads DESC;


-- QUERY: 5. High-severity active tickets ranked by customer value

SELECT
    l.lead_id,
    l.company,
    l.email,
    la.total_order_value AS customer_value,
    COUNT(DISTINCT t.ticket_id) AS high_severity_ticket_count
FROM leads AS l
JOIN lifecycle_assignments AS la
    ON l.lead_id = la.lead_id
JOIN tickets AS t
    ON l.lead_id = t.lead_id
WHERE t.severity = 'High'
  AND t.status IN ('Open', 'Pending', 'Escalated')
GROUP BY
    l.lead_id,
    l.company,
    l.email,
    la.total_order_value
ORDER BY
    customer_value DESC,
    high_severity_ticket_count DESC;
