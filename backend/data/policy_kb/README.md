# NovaBazaar Policy Knowledge Base (synthesized)

This is the RAG "library" for the GenAI Complaint Resolver: 10 customer-facing policies, 1 archived version and 1 internal controls document. NovaBazaar is a fictional Indian e-commerce store.

See **SOURCES.md** for where every part came from, with exact source examples, licences and links.

## Files

| File | Category | Rules |
|---|---|---|
| `policies/refund-policy.md` | REFUNDS | R11, R12, R15, R16 |
| `policies/defective-items-policy.md` (v2) | PRODUCT_DEFECTIVE | R1, R5, R6 |
| `policies/damaged-in-transit-policy.md` | PRODUCT_DAMAGED | R2 |
| `policies/wrong-item-policy.md` | WRONG_ITEM | R3, R6 |
| `policies/returns-policy.md` | RETURNS | R4, R6 |
| `policies/delivery-policy.md` | DELIVERY | R9, R10 |
| `policies/cancellation-policy.md` | CANCELLATION | R8 |
| `policies/payments-policy.md` | PAYMENT | R7, R15 |
| `policies/warranty-policy.md` | PRODUCT_DEFECTIVE | R5 |
| `policies/grievance-and-escalation-policy.md` | OTHER (always retrieved) | R10, R17–R22 |
| `policies/account-and-privacy-policy.md` | ACCOUNT | ownership / identity |
| `policies/archive/defective-items-policy.v1.md` | PRODUCT_DEFECTIVE (2025, 7 days) | version-at-purchase tests |
| `policies/internal/approval-and-risk-controls.md` | INTERNAL (not ingested) | R11–R22 limits |

## How to use

1. `pip install pyyaml` and run `python build_params.py`. It validates every front-matter block, fails if the same param has different values in two active documents, and writes `policy_params.json`.
2. The **rule engine** reads `policy_params.json → active_params` (for example, `defective_window_days`, `auto_refund_cap_inr`). Do not hard-code these numbers in Python.
3. **Ingestion (F5):** for each file with `ingest_into_rag != false`, strip the front-matter, split on `##` headings, and store `section_path` = `title › heading`. Store `category`, `version`, `effective_from` and `effective_to` as chunk metadata.
4. **Version at purchase date:** for order-linked complaints, select the version where `effective_from <= order.placed_at <= effective_to` (or `effective_to` is null). Orders placed in 2025 should retrieve the 7-day v1 defective policy, which gives you a ready-made test case.
5. **Never ingest** `internal/`. Customer-facing bodies contain no rule IDs or outcome codes, so F11's leak check can block any reply that contains `R\d+`, `AUTO_RESOLVE`, and similar.

## Placeholders to tune

`min_retrieval_score` (0.35) and `auto_resolve_confidence` (0.80) in the internal document are starting values. Tune them on your validation split.
