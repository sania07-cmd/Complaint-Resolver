---
slug: approval-and-risk-controls
title: Approval Limits and Risk Controls (Internal)
category: INTERNAL
version: 1
effective_from: 2026-01-01
effective_to: null
visibility: internal
ingest_into_rag: false
related_rules: [R11, R12, R13, R14, R17, R18, R19, R20, R21, R22]
params:
  auto_refund_cap_inr: 2000
  agent_approval_cap_inr: 2000
  max_refunds_per_order: 1
  repeat_claim_max_refunds: 3
  repeat_claim_window_days: 90
  escalate_risk_flags: [LEGAL_THREAT, CHARGEBACK_THREAT, SAFETY_ISSUE, ABUSIVE]
  angry_requires_approval_if: [REPEAT_CONTACT, HIGH_VALUE]
  high_value_threshold_inr: 5000
  review_denials: true
  max_extraction_retries: 1
  max_tool_calls: 6
  max_side_effect_tools: 1
  agent_timeout_seconds: 30
  min_retrieval_score: 0.35
  auto_resolve_confidence: 0.80
sources:
  - Project business rules R11–R22 (Complaint_Resolver_Explained_Simply.md §5.2–5.3)
  - Implementation Plan F8, F9 (decision table)
  - tau-bench retail wiki.md ("obtain explicit user confirmation" before consequential actions; adapted)
---

# Approval Limits and Risk Controls (Internal)

> **Internal document.** It is **not** ingested into the retrieval index and must never be quoted to customers. The rule engine and decision engine read the `params` above. The text is for support staff and auditors.

## 1. Money limits

| Rule | Control |
|---|---|
| R11 | One refund per order (or per item in a multi-item order). Enforced in rule code **and** by a partial unique index on refunds. |
| R12 | A refund can never exceed the amount actually paid for the order or item. |
| R13 | Refunds up to **₹2,000** can be auto-resolved. Above ₹2,000 → PENDING_APPROVAL (agent, if within the agent limit). |
| R14 | Agents can approve up to **₹2,000**. Above ₹2,000 → admin approval. |

## 2. Escalation and approval triggers (evaluated in this order; first match wins)

1. Extraction failed twice, agent hit limits, or any tool/system error → **ESCALATE** (R22).
2. Risk flag LEGAL_THREAT, CHARGEBACK_THREAT, SAFETY_ISSUE or ABUSIVE → **ESCALATE** (R18).
3. Intent OTHER or ACCOUNT_ISSUE → **ESCALATE**.
4. Top retrieval score below `min_retrieval_score` → **ESCALATE** (no policy coverage; R19).
5. Composite confidence below `auto_resolve_confidence` → **ESCALATE** (R19).
6. Marked delivered but not received → **ESCALATE** (R10).
7. More than 3 refunds for this customer in the last 90 days → **PENDING_APPROVAL** (R17).
8. Proposed refund above the auto cap → **PENDING_APPROVAL** (R13/R14).
9. Sentiment ANGRY **and** (REPEAT_CONTACT or high value) → **PENDING_APPROVAL** (R20). Anger alone does not escalate.
10. Damage claim (a photo is required for every claim): no photo yet → ask the customer for one (**NEEDS_INFO**, R2, checked right after the rules); photo received → **PENDING_APPROVAL** (R2), so a person checks the photo.
11. Eligible, or information-only request fully answered → **AUTO_RESOLVE**.
12. Ineligible → denial reply; **PENDING_APPROVAL** first if `review_denials` is true (R21).

## 3. Overrides

- Only agents and admins may override a rule outcome, and only with a written justification. Every override is written to the audit log as `AGENT_OVERRIDE`.

## 4. Agent limits on the AI pipeline

- Maximum 6 tool calls, maximum 1 side-effect (proposal) tool, 30-second timeout per run. Exceeding any limit → ESCALATE.
- Customer identity for every tool call comes from the authenticated session, never from model output.
