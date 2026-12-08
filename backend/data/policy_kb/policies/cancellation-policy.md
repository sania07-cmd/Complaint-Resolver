---
slug: cancellation-policy
title: Order Cancellation Policy
category: CANCELLATION
version: 1
effective_from: 2026-01-01
effective_to: null
visibility: customer
applies_to_intents: [CANCEL_ORDER, REFUND_REQUEST]
related_rules: [R8]
params:
  cancellable_statuses: [PLACED, PACKED]
  non_cancellable_statuses: [SHIPPED, OUT_FOR_DELIVERY, DELIVERED]
  cancellation_fee_inr: 0
  cancellation_reasons: [NO_LONGER_NEEDED, ORDERED_BY_MISTAKE, WRONG_SIZE_OR_VARIANT, FOUND_BETTER_PRICE, DELIVERY_TOO_SLOW, OTHER]
sources:
  - tau-bench retail wiki.md, "Cancel pending order" (structure and wording adapted; quoted in SOURCES.md)
  - Consumer Protection (E-Commerce) Rules 2020, Rule 4(8) (quoted)
  - ABCD guidelines.json, "Manage Account > cancel" (reason-capture step adapted)
---

# Order Cancellation Policy

## 1. When you can cancel

- You can cancel an order **free of charge** as long as it has **not been shipped**.
- Orders with the status **Placed** or **Packed** can be cancelled.
- Orders with the status **Shipped**, **Out for delivery** or **Delivered** cannot be cancelled. See Section 4.

We check the order status before cancelling.

## 2. What we need from you

- The order you want to cancel.
- The reason for cancelling, for example "no longer needed", "ordered by mistake" or "wrong size".

We confirm these details with you before cancelling.

## 3. Refund after cancellation

- After cancellation, the order status changes to **Cancelled** and the **full amount**, including any delivery fee, is refunded.
- The refund goes to the original payment method (see the Refund Policy). Gift card payments are refunded immediately; other methods take 5 to 7 business days.
- Cash on Delivery orders that are cancelled before shipping have nothing to refund.

## 4. If the order has already shipped

- A shipped order cannot be cancelled.
- You can refuse the delivery at the door, or accept it and request a return under the Returns Policy (change of mind, within 7 days of delivery).
- If you refuse a prepaid order at the door, the full amount is refunded once the package is back with us.
- If the item turns out to be defective, damaged or wrong, those policies apply instead.

## 5. No cancellation charges

Consumer Protection (E-Commerce) Rules, 2020, Rule 4(8):

> "No e-commerce entity shall impose cancellation charges on consumers cancelling after confirming purchase unless similar charges are also borne by the e- commerce entity, if they cancel the purchase order unilaterally for any reason."

NovaBazaar does not charge any cancellation fee.

## 6. Examples

- *"Please cancel my order, I ordered the wrong size", status Packed:* cancelled, full refund.
- *Same request, status Shipped:* cannot be cancelled. The customer is told they can refuse delivery or return it after delivery.
