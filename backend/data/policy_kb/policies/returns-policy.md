---
slug: returns-policy
title: Returns Policy (Change of Mind)
category: RETURNS
version: 1
effective_from: 2026-01-01
effective_to: null
visibility: customer
applies_to_intents: [RETURN_REQUEST, REFUND_REQUEST, GENERAL_INQUIRY]
related_rules: [R4, R6]
params:
  return_window_days: 7
  return_shipping_fee_inr: 49
  return_condition: UNUSED_WITH_TAGS
  non_returnable_categories:
    - PERISHABLES
    - INNERWEAR
    - PERSONAL_CARE_OPENED
    - DIGITAL_GOODS
    - GIFT_CARDS
sources:
  - Consumer Protection (E-Commerce) Rules 2020, Rule 6(5)(g) (quoted; return-shipping cost disclosure)
  - tau-bench retail wiki.md, "Return delivered order" (wording adapted)
  - ABCD guidelines.json, "Return Due to Size/Color" subflows (return-method options adapted)
---

# Returns Policy (Change of Mind)

This policy covers returns when there is nothing wrong with the item, for example if you no longer want it, or the colour, fit or style is not what you expected.

If the item is defective, damaged or wrong, see those policies instead. Those cases are not "change of mind" and are not subject to the conditions below.

## 1. Time window

- You can request a change-of-mind return within **7 days of delivery**.
- Day 0 is the delivery date. Requests up to and including day 7 qualify.

## 2. Condition of the item

- The item must be **unused**, with all **original tags and packaging**.
- Items that have been used, washed, altered or damaged by the customer cannot be returned.

## 3. Refund amount

- You receive the item price you paid **minus a return shipping fee of ₹49**.
- The original delivery fee, if any, is not refunded for change-of-mind returns.
- Refunds are paid as described in the Refund Policy, after the item is picked up and passes a quality check.

## 4. Non-returnable categories

The following cannot be returned for a change of mind:

| Category | Examples |
|---|---|
| Perishables | Fresh food, flowers, groceries with a short shelf life |
| Innerwear | Underwear, lingerie, swimwear |
| Personal-care items once opened | Face cream, perfume, trimmers, toothbrushes with the seal broken |
| Digital goods | Software keys, e-books, game codes |
| Gift cards | NovaBazaar and third-party gift cards |

**Exception:** items in these categories *can* be returned if they are defective, damaged in transit, or the wrong item.

## 5. How the return works

1. You request the return on your order or by replying to your ticket.
2. We confirm the order, the item(s) and the refund method with you.
3. A pickup is scheduled at your delivery address.
4. After pickup and a quality check, the refund is approved.

## 6. Regulatory basis

Consumer Protection (E-Commerce) Rules, 2020, Rule 6(5)(g), requires sellers to provide:

> "(g) accurate information related to terms of exchange, returns, and refund including information related to costs of return shipping in a clear and accessible manner;"

This is why the ₹49 return shipping fee is stated clearly above.

## 7. Examples

- *"Didn't like the colour" on a ₹999 kurta, unused with tags, day 3:* refund of ₹950 (₹999 − ₹49).
- *Opened face cream, "didn't suit me":* not returnable (personal care, opened).
- *Opened face cream that arrived with a broken seal and leaking:* returnable under the Damaged in Transit Policy.
- *Shoes worn outdoors, returned on day 5:* not returnable (used).
