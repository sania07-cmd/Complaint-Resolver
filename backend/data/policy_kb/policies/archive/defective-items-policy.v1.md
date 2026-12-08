---
slug: defective-items-policy
title: Defective Items Policy
category: PRODUCT_DEFECTIVE
version: 1
effective_from: 2025-04-01
effective_to: 2025-12-31
visibility: customer
applies_to_intents: [REFUND_REQUEST, REPLACEMENT_REQUEST, RETURN_REQUEST]
related_rules: [R1, R5, R6]
params:
  defective_window_days: 7
  defective_remedies: [FULL_REFUND, REPLACEMENT]
sources:
  - Same as v2. Kept only to test "policy version in force at purchase date" (Implementation Plan F5).
---

# Defective Items Policy (archived version 1)

> **Archived.** This version applied to orders placed between 1 April 2025 and 31 December 2025. Orders placed from 1 January 2026 follow version 2 (10-day window).

## 1. Time window

- You can report a defect within **7 days of delivery**.
- Day 0 is the delivery date shown in your order. A report made on any day up to and including day 7 qualifies.

## 2. What you can get

- A full refund of the price paid for the defective item, or a replacement of the same item if it is in stock.

## 3. After the window

- After 7 days, NovaBazaar cannot offer a refund or replacement. Manufacturer warranty may still apply.
