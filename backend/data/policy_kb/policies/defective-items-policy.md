---
slug: defective-items-policy
title: Defective Items Policy
category: PRODUCT_DEFECTIVE
version: 2
effective_from: 2026-01-01
effective_to: null
visibility: customer
applies_to_intents: [REFUND_REQUEST, REPLACEMENT_REQUEST, RETURN_REQUEST]
related_rules: [R1, R5, R6]
params:
  defective_window_days: 10
  defective_remedies: [FULL_REFUND, REPLACEMENT]
sources:
  - Consumer Protection (E-Commerce) Rules 2020, Rule 6(3) (quoted)
  - tau-bench retail wiki.md, "Return delivered order" (status-check wording adapted)
  - ABCD guidelines.json, "Product Defect" flow (verify-purchase-first step adapted)
supersedes: defective-items-policy v1 (7-day window, effective 2025-04-01 to 2025-12-31)
---

# Defective Items Policy

A **defective item** is one that does not work, or stops working, because of a manufacturing fault, when used normally. Examples: earbuds that stop charging, a mixer whose motor does not start, a phone with dead pixels.

Damage caused during delivery (for example, a crushed box or shattered glass) is covered by the Damaged in Transit Policy instead.

## 1. Time window

- You can report a defect within **10 days of delivery**.
- Day 0 is the delivery date shown in your order. A report made on any day up to and including day 10 qualifies.
- Reports made on day 11 or later are outside this window (see Section 4).

## 2. What you can get

- A **full refund** of the price paid for the defective item, **or**
- A **replacement** of the same item, if it is in stock.

Refunds are paid as described in the Refund Policy. Return pickup for a defective item is free.

## 3. Conditions

- The order must have the status **Delivered**. Items that have not been delivered cannot be reported as defective.
- The item must belong to the account making the request.
- Only one refund or replacement is given per item.
- Defective items are accepted even in categories that are normally non-returnable (for example, opened personal-care devices), because the problem is a fault, not a change of mind.

## 4. After the 10-day window

- After 10 days we cannot offer a refund or replacement from NovaBazaar.
- If the product has a manufacturer warranty, you can still get it repaired or replaced through the manufacturer. See the Warranty Policy for the steps.

## 5. Regulatory basis

Consumer Protection (E-Commerce) Rules, 2020, Rule 6(3):

> "No seller offering goods or services through a marketplace e-commerce entity shall refuse to take back goods, or withdraw or discontinue services purchased or agreed to be purchased, or refuse to refund consideration, if paid, if such goods or services are defective, deficient or spurious, or if the goods or services are not of the characteristics or features as advertised or as agreed to, or if such goods or services are delivered late from the stated delivery schedule:
> Provided that in the case of late delivery, this sub-rule shall not be applied if such late delivery was due to force majeure."

## 6. Examples

- *Earbud stopped working, delivered 5 days ago:* eligible for a full refund or replacement.
- *Laptop with dead pixels, delivered 3 days ago:* eligible. Because of the amount, the refund is reviewed by a specialist before it is issued.
- *Blender stopped working, delivered 34 days ago:* not eligible for a refund. Warranty steps are shared instead.
- *Reported exactly on day 10:* eligible. *Reported on day 11:* not eligible.
