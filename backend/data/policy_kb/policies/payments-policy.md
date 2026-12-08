---
slug: payments-policy
title: Payments and Duplicate Charges Policy
category: PAYMENT
version: 1
effective_from: 2026-01-01
effective_to: null
visibility: customer
applies_to_intents: [PAYMENT_ISSUE, REFUND_REQUEST, GENERAL_INQUIRY]
related_rules: [R7, R15]
params:
  duplicate_charge_window_minutes: 30
  accepted_payment_methods: [UPI, DEBIT_CARD, CREDIT_CARD, NET_BANKING, GIFT_CARD, COD]
  duplicate_not_in_records: ESCALATE
sources:
  - Consumer Protection (E-Commerce) Rules 2020, Rule 5(3)(d) (quoted)
  - Olist order_payments dataset (multiple payment rows per order pattern; see SOURCES.md)
  - ABCD guidelines.json, "Purchase Dispute" and "Status Mystery Fee" subflows (verify-before-refund pattern adapted)
---

# Payments and Duplicate Charges Policy

## 1. Accepted payment methods

We accept UPI, debit cards, credit cards, net banking, NovaBazaar gift cards and Cash on Delivery (COD). You can see the methods available for each order at checkout.

We never ask for your full card number, CVV, OTP or UPI PIN on chat, phone or email. Please do not share them.

## 2. Duplicate charges

A **duplicate charge** happens when you are charged more than once for the same order, for example because a payment page was refreshed or a payment was retried.

We treat a charge as a confirmed duplicate when **all** of these are true in our payment records:

- there are two (or more) **successful** payments,
- on the **same order**,
- for the **same amount**,
- made within **30 minutes** of each other.

When a duplicate is confirmed, the extra payment is refunded **in full** to the method it was taken from, as described in the Refund Policy. You keep your order.

## 3. If we can see only one payment

- Sometimes your bank shows a charge that has not reached us yet, or a payment that failed but was debited.
- If our records show only one successful payment, we do not refund automatically. Our support team checks with the payment provider and your bank.
- Failed payments that were debited are usually reversed by your bank automatically. If not, our team will help you raise it with the payment provider.

## 4. Other payment issues

| Issue | What happens |
|---|---|
| Payment failed but money was debited | Checked with the payment provider; our support team keeps you updated. |
| Charged a different amount than shown | Checked against the order total; any extra amount is refunded once confirmed. |
| COD order, asked to pay more at the door | Do not pay more than the order total. Report it to us and our support team will follow up with the courier. |

## 5. Regulatory basis

Consumer Protection (E-Commerce) Rules, 2020, Rule 5(3)(d), requires marketplaces to display:

> "(d) information on available payment methods, the security of those payment methods, any fees or charges payable by users, the procedure to cancel regular payments under those methods, charge-back options, if any, and the contact information of the relevant payment service provider;"

## 6. Examples

- *"Charged twice, ₹1,850 two times", records show two successful ₹1,850 payments 4 minutes apart:* confirmed duplicate, so the extra ₹1,850 is refunded.
- *Same message, records show one payment only:* passed to our support team to check with the bank.
- *Two payments of ₹1,850 made 3 hours apart:* not treated as an automatic duplicate (outside 30 minutes). Our support team reviews whether a second order was intended.
