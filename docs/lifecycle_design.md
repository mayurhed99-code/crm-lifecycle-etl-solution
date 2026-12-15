
# CRM Lifecycle Design

## 1. Objective

The purpose of this lifecycle model is to classify every clean lead into exactly one lifecycle stage and assign it to exactly one responsible team.

The pipeline uses the fixed business date **2026-11-16** so that results remain reproducible.

The classification uses information from leads, activities, opportunities, orders and support tickets.

A lead with at least one valid order is treated as a customer, as specified in the data dictionary.

## 2. Lifecycle stages and entry conditions

| Lifecycle stage | Entry condition | Responsible team |
|---|---|---|
| Subscriber | New or early-stage lead with a score below the MQL threshold and no open opportunity. | Marketing Nurture |
| Marketing Qualified Lead (MQL) | Non-customer with a lead score of 25–59 and no open opportunity. | Marketing Nurture |
| Sales Qualified Lead (SQL) | Non-customer with a score of at least 60, or lead status Qualified, and no open opportunity. | Inside Sales or Enterprise Sales |
| Opportunity | Non-customer with an open opportunity in Qualification, Proposal or Negotiation. | Inside Sales or Enterprise Sales |
| Customer Onboarding | Customer with an order placed within the last 30 days. | Customer Success (Onboarding) |
| Customer Service | Customer with an active support ticket (Open, Pending or Escalated). | Service |
| Customer Renewal | Customer whose contract end date is between the business date and the next 90 days. | Renewals |
| Active Customer | Customer who does not currently meet onboarding, service or renewal conditions. | Account Management |
| Win-back | Non-customer with a Closed Lost opportunity or lead status Lost. | Win-back |
| Reactivation | Non-customer with no recent activity for more than 90 days and no higher-priority lifecycle condition. | Reactivation |
| Disqualified | Non-customer with lead status Disqualified. | Marketing Nurture (suppression handling) |

The Disqualified stage is retained for reporting and traceability. Leads in this stage must be suppressed from normal marketing campaigns rather than actively nurtured.

## 3. Team ownership and rationale

- **Inside Sales:** Handles sales-qualified leads and opportunities from smaller companies.
- **Enterprise Sales:** Handles sales-qualified leads and opportunities from larger companies.
- **Customer Success (Onboarding):** Helps newly acquired customers successfully start using the subscription.
- **Service:** Handles customers who have active support tickets and need assistance.
- **Renewals:** Contacts customers whose subscription contracts are approaching their end date.
- **Win-back:** Follows up with leads or prospects who were previously lost.
- **Account Management:** Maintains relationships with existing customers outside onboarding, active service issues and the renewal window.
- **Marketing Nurture:** Engages early-stage leads and maintains a suppression list for disqualified leads.
- **Reactivation:** Identifies inactive leads who may be ready to engage again.

## 4. Routing precedence

A lead can satisfy multiple conditions. To avoid assigning the same lead to multiple teams, the pipeline applies the following precedence:

1. **Customer Service:** A customer with an active support ticket is routed to Service.
2. **Customer Onboarding:** A customer with an order placed within the last 30 days is routed to Customer Success.
3. **Customer Renewal:** A customer with a contract ending within the next 90 days is routed to Renewals.
4. **Active Customer:** Other customers are routed to Account Management.
5. **Win-back:** Non-customers with a Closed Lost opportunity or Lost lead status are routed to Win-back.
6. **Disqualified:** Non-customers with Disqualified status are routed to the suppression handling queue.
7. **Opportunity:** Non-customers with an open opportunity are routed to the appropriate sales team.
8. **SQL:** Non-customers meeting the SQL condition are routed to the appropriate sales team.
9. **Reactivation:** Non-customers with no activity in the last 90 days are routed to Reactivation.
10. **MQL:** Non-customers with a score from 25 to 59 are routed to Marketing Nurture.
11. **Subscriber:** All remaining clean non-customers are routed to Marketing Nurture.

For sales routing, company size is used as a simple segmentation rule:

- Company size of 500 employees or more: Enterprise Sales.
- Company size below 500 employees: Inside Sales.

If company size is missing, the lead is routed to Inside Sales until the business confirms a better segmentation rule.

This order ensures that existing customer needs take priority over new sales activity.

## 5. Lead scoring approach

The lead score is calculated from valid activity records.

| Activity type | Points |
|---|---:|
| web_visit | 1 |
| email_open | 3 |
| form_submit | 10 |
| call | 15 |
| meeting | 20 |
| demo_request | 30 |

Scoring rules:

- Only activities dated on or before 2026-11-16 are considered.
- Only activities from the previous 90 days are included.
- Exact duplicate activity records are counted once.
- Future activities are excluded.
- The total score is capped at 100.

Score interpretation:

- 0–24: Subscriber
- 25–59: Marketing Qualified Lead (MQL)
- 60–100: Sales Qualified Lead (SQL)

A lead whose CRM status is Qualified is also treated as SQL, even if its calculated activity score is below 60.

An open opportunity takes precedence over the score-based SQL classification.

## 6. Business assumptions and questions

| Assumption | Question to confirm with the business |
|---|---|
| A company with 500 or more employees is considered Enterprise. | What company-size threshold should separate Inside Sales and Enterprise Sales? |
| An SQL score threshold of 60 and MQL threshold of 25 are suitable starting points. | What scoring thresholds best reflect actual sales conversion? |
| A 90-day period is used to identify upcoming renewals. | Should the renewal team receive accounts 30, 60 or 90 days before contract expiry? |
| A customer is in onboarding for 30 days after an order. | How long does the standard customer onboarding process last? |
| An active support ticket takes priority over renewal and sales activity. | Should all active tickets take priority, or only High severity and Escalated tickets? |
| The earliest-created record is retained when duplicate emails are found. | Should duplicate contacts be merged automatically or reviewed by a CRM administrator? |
| Disqualified leads are retained for reporting but suppressed from marketing campaigns. | Which team should own the suppression and requalification process? |

## 7. Limitations

The extracts do not contain actual subscription revenue history, churn reasons, customer health scores or explicit onboarding completion dates.

Order amounts will therefore be used as a proxy for customer value in the initial analytics.

Lifecycle classification is based only on the available CRM fields. The proposed rules should be reviewed with business stakeholders before being used in production.
