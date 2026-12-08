---
slug: delivery-policy
title: Delivery and Delays Policy
category: DELIVERY
version: 1
effective_from: 2026-01-01
effective_to: null
visibility: customer
applies_to_intents: [DELIVERY_STATUS, DELIVERY_DELAY, REFUND_REQUEST]
related_rules: [R9, R10]
params:
  delay_voucher_threshold_days: 3
  delay_voucher_amount_inr: 100
  lost_package_threshold_days: 7
  lost_package_remedies: [FULL_REFUND, RESHIPMENT]
  marked_delivered_not_received: ESCALATE
sources:
  - Olist Brazilian E-Commerce dataset (thresholds derived from delay vs. review-score analysis; see SOURCES.md)
  - Consumer Protection (E-Commerce) Rules 2020, Rule 6(3) late-delivery clause and force-majeure proviso (cross-referenced)
  - Consumer Protection (E-Commerce) Rules 2020, Rule 6(5)(h) (quoted)
  - ABCD guidelines.json, "Shipping Issue" flow (status-check pattern adapted)
---

# Delivery and Delays Policy

## 1. Promised delivery date

- Every order shows a **promised delivery date** at checkout and on the order page.
- A delivery is **late** if it has not reached you by the end of the promised delivery date.
- The number of days late is counted in calendar days after the promised date.

## 2. Tracking your order

- You can check the courier status of your order at any time by asking on your ticket.
- We will share the latest courier status, the last scan location and the time of the last update.

## 3. Compensation for late delivery

| How late | What you get |
|---|---|
| 1 to 2 days late | An apology and updated tracking. No compensation. |
| **3 or more days late** | A **₹100 NovaBazaar voucher**, once per order. |
| **7 or more days late with no tracking update** | The package is treated as **lost**. You get a **full refund** or a **free reshipment**, your choice. |

- The ₹100 voucher is in addition to any refund for a lost package.
- Delays caused by events outside our control (force majeure), such as natural disasters, government lockdowns or curfews, do not qualify for compensation. We will still keep you updated.

## 4. Lost packages

- A package is treated as lost when it is 7 or more days past the promised date **and** the courier tracking has not been updated in that time.
- If tracking is still being updated (for example, the package is moving between hubs), the package is not yet treated as lost. We will keep checking and update you.

## 5. Marked as delivered but not received

- If the tracking says "Delivered" but you did not receive the package, our support team will investigate with the courier.
- These cases are always handled by a person, not automatically. We may ask you to check with neighbours, building security or family members first.

## 6. Regulatory basis

Consumer Protection (E-Commerce) Rules, 2020, Rule 6(5)(h), requires sellers to provide:

> "(h) relevant details related to delivery and shipment of such goods or services; and"

Rule 6(3) also covers goods "delivered late from the stated delivery schedule", with the proviso that it "shall not be applied if such late delivery was due to force majeure."

## 7. Examples

- *Promised Monday, still in transit on Thursday (3 days late), last scan 2 days ago:* tracking shared, ₹100 voucher issued. If it is not delivered within 7 days of the promised date, it is treated as lost.
- *Promised 1 March, no tracking update since 25 February, today is 9 March (8 days late):* treated as lost, so a full refund or reshipment is offered, plus the ₹100 voucher.
- *Tracking says "Delivered" but nothing arrived:* passed to our support team for a courier investigation.
