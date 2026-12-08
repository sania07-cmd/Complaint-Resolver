---
slug: wrong-item-policy
title: Wrong Item Delivered Policy
category: WRONG_ITEM
version: 1
effective_from: 2026-01-01
effective_to: null
visibility: customer
applies_to_intents: [REPLACEMENT_REQUEST, REFUND_REQUEST, RETURN_REQUEST]
related_rules: [R3, R6]
params:
  wrong_item_window_days: 7
  wrong_item_remedies: [CORRECT_ITEM, FULL_REFUND]
  wrong_item_pickup_fee_inr: 0
sources:
  - Consumer Protection (E-Commerce) Rules 2020, Rule 6(3) ("not of the characteristics or features as advertised or as agreed to", cross-referenced)
  - tau-bench retail wiki.md, "Exchange delivered order" (same-product exchange idea adapted)
---

# Wrong Item Delivered Policy

A **wrong item** is one that is different from what you ordered: a different product, colour, size, model or quantity.

## 1. Time window

- Report a wrong item within **7 days of delivery**.
- Day 0 is the delivery date. Reports up to and including day 7 qualify.

## 2. What you can get

- The **correct item**, sent at no extra cost, if it is in stock, **or**
- A **full refund** of the price paid for that item, including its shipping fee.

## 3. Return pickup

- Pickup of the wrong item is **free**.
- Please keep the wrong item unused and in its packaging until it is picked up.

## 4. Conditions

- The order must have the status **Delivered**.
- Wrong items are accepted even in categories that are normally non-returnable, because the mistake is ours.
- If the correct item is out of stock, we will offer a full refund instead.

## 5. Examples

- *Ordered a blue shirt, received a red one, reported 2 days after delivery:* the blue shirt is sent at no cost, and the red one is picked up for free.
- *Ordered size M, received size XL, and size M is out of stock:* full refund for the shirt.
