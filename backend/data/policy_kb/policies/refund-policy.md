---
slug: refund-policy
title: Refund Policy
category: REFUNDS
version: 1
effective_from: 2026-01-01
effective_to: null
visibility: customer
applies_to_intents: [REFUND_REQUEST, RETURN_REQUEST, PAYMENT_ISSUE, CANCEL_ORDER, GENERAL_INQUIRY]
related_rules: [R11, R12, R15, R16]
params:
  max_refunds_per_order: 1
  refund_eta_business_days_min: 5
  refund_eta_business_days_max: 7
  gift_card_refund_eta: immediate
  cod_refund_methods: [BANK_TRANSFER, STORE_CREDIT]
sources:
  - tau-bench retail wiki.md (structure; refund-timing wording adapted)
  - Consumer Protection (E-Commerce) Rules 2020, Rule 4(10) (quoted)
  - ABCD guidelines.json, "Initiate Refund" subflow (refund-method options adapted)
---

# Refund Policy

This policy explains how NovaBazaar pays refunds once a refund has been approved under one of our other policies (Defective Items, Damaged in Transit, Wrong Item, Returns, Cancellation, Delivery, or Payments). It does not decide *whether* you are eligible. Each of those policies does that.

## 1. When a refund is issued

- A refund is issued only after the refund request has been accepted under the policy that applies to your issue.
- A refund request is "accepted" when it has been approved automatically or approved by a member of our support team.
- Until then, the refund is **pending** and no money has been sent.

## 2. How much is refunded

- The refund can never be more than the amount you actually paid for the order or the item.
- For an order with several items, the refund covers only the affected item(s), at the price you paid for each (a **partial refund**).
- Shipping fees are refunded when the problem is our fault (defective, damaged, wrong item, lost package, duplicate charge, or cancellation before shipping). Shipping fees are not refunded for change-of-mind returns (see the Returns Policy).

## 3. One refund per order or item

- Each order (or each item in a multi-item order) can be refunded only once.
- If you ask about a refund that has already been started, we will give you its current status instead of starting a new one.

## 4. Where the refund goes

| How you paid | Where the refund goes | Expected time |
|---|---|---|
| UPI, debit card, credit card, net banking | The original payment method | 5 to 7 business days |
| NovaBazaar gift card | Back to the same gift card | Immediately |
| Cash on Delivery (COD) | Bank transfer to an account you provide, or NovaBazaar store credit | 5 to 7 business days (bank transfer); immediately (store credit) |

- Refunds must go to the original payment method, except for COD orders as shown above.
- We cannot send a refund to a different person's account or to a different card.
- Timelines are counted from the day the refund is approved. Your bank may take additional time to show the credit.

## 5. Refund reference and tracking

- Every refund has a reference number (for example, RF-889). Keep it to track the refund or to raise it with your bank.
- You can ask for the refund status at any time by replying on the same ticket.

## 6. Regulatory basis

NovaBazaar follows the Consumer Protection (E-Commerce) Rules, 2020. Rule 4(10) states:

> "Every e-commerce entity shall effect all payments towards accepted refund requests of the consumers as prescribed by the Reserve Bank of India or any other competent authority under any law for the time being in force, within a reasonable period of time, or as prescribed under applicable laws."

## 7. Examples

- *Earbuds costing ₹2,499 paid by UPI, defect accepted:* ₹2,499 refunded to the same UPI account within 5 to 7 business days.
- *One of three items in an order is defective (₹799):* only ₹799 is refunded; the other two items are unaffected.
- *Customer asks "has my refund gone through?" after RF-889 was created:* we share the status of RF-889. No new refund is created.
