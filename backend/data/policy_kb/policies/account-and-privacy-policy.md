---
slug: account-and-privacy-policy
title: Account Security and Privacy Policy
category: ACCOUNT
version: 1
effective_from: 2026-01-01
effective_to: null
visibility: customer
applies_to_intents: [ACCOUNT_ISSUE, GENERAL_INQUIRY]
related_rules: [R19]
params:
  account_issues_automated: false
  one_customer_per_conversation: true
sources:
  - tau-bench retail wiki.md (authentication-first and one-user-per-conversation rules adapted; quoted in SOURCES.md)
  - ABCD guidelines.json, "Account Access" flow (recover username/password flows referenced)
---

# Account Security and Privacy Policy

## 1. Who we can help in a conversation

- We can only help with orders, refunds and details that belong to **the account you are logged in with**.
- We cannot share or change information about another person's account or orders, even if you give us their order number.
- If you mention an order that is not in your account, we will tell you we could not find it in your account, without sharing anything about it.

## 2. Information we will never ask for

- Your password, OTP, full card number, CVV or UPI PIN.
- If you include such details in a message, we automatically hide them before processing your request.

## 3. Account problems

Account issues (cannot log in, password reset, changing your registered phone number or email, closing your account) are handled by our support team, not automatically.

- **Forgot password:** use "Forgot password" on the login page.
- **Suspicious activity on your account:** change your password immediately and tell us on a ticket; a specialist will review it.

## 4. How we use your complaint

- Your complaint text, order details and our replies are stored with your ticket so that we can resolve it and follow up.
- Every decision on your ticket is recorded so that we can explain it later if you ask.

## 5. Examples

- *"Refund order ORD-2201", but ORD-2201 is not in the customer's account:* "We couldn't find that order in your account." No other details are shared.
- *"I can't log in to my account":* passed to our support team.
