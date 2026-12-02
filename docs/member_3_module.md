# Member 3 Module: Financial Close, Loyalty, Returns and Till Reporting

Owner: Samuel Biju

## Responsibility boundary

This module receives an open bill that has already been populated by the catalogue/cart flow and priced by the offer flow. It owns the immutable financial close, GST rate-group summary, loyalty lifecycle, return-note generation, and daily Z-report. It does not parse product-master prices or decide offer eligibility.

## Public operations

- `register_member(member_id, opening_points=0)` creates a loyalty account.
- `redeem_points(bill_id, points, at)` validates a requested redemption before payment.
- `finalise(bill_id, paid_at)` calculates GST, completes payment and creates pending earned points.
- `process_return(return_id, original_bill_id, created_at, items)` creates a linked return note.
- `settle_loyalty(as_of)` releases points whose seven-day return window is complete.
- `z_report(business_date)` creates the store/day reconciliation snapshot.

## Rules covered

| Rules | Enforcement |
| --- | --- |
| BR-13 | 100-point redemption blocks, Rs 0.25 point value, balance check and 20% pre-GST cap. |
| BR-14 | GST is grouped by rate and rounded once per rate group. |
| BR-15 | Earned points exclude tobacco/liquor and remain pending for seven days. |
| BR-16 | Returns require a paid original bill, reject weighed goods and enforce the day-seven closing boundary. |
| BR-17 | Refunds use the original discounted line value; retained free multi-buy items create a documented group-break adjustment. |
| BR-18 | Z-reports aggregate paid sales and return notes separately. |
| BR-20 | Failed finalisation is atomic and restores the OPEN bill unchanged. |

## Viva talking points

1. `Decimal` is used end-to-end and GST is rounded at the rate-group boundary, avoiding per-line tax drift.
2. A completed bill is immutable. A return note is a linked financial record, not an edit to historical sale data.
3. Loyalty earn is pending until the return window closes, so a customer cannot earn then immediately return the purchase.
4. A failed finalisation restores discounts, offer grouping and totals to preserve command atomicity.
