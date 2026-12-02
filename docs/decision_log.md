# Decision Log

| ID | Decision | Reason |
| --- | --- | --- |
| D-01 | Use Python 3.10+ and standard-library tooling. | The project is command-file driven and needs deterministic business calculations without framework overhead. |
| D-02 | Use `Decimal` for money and weight. | Binary floating point can produce incorrect financial totals. |
| D-03 | Round money with `ROUND_HALF_UP` to paisa. | This matches the statement's required weighed-item rounding. |
| D-04 | Keep all paid bills immutable. | Returns are independent linked financial records, preserving auditability. |
| D-05 | Model paid-bill returns as `ReturnNote` records. | It prevents historical sale mutation and supports till reconciliation. |
| D-06 | Separate catalogue, engine, loyalty, returns and reporting services. | Each team member has a clear ownership boundary and viva surface. |
| D-07 | Apply offers in a fixed pipeline. | Multi-buy, clearance, member price, coupon, threshold and redemption have dependency rules. |
| D-08 | Treat 20:00 as inclusive for clearance. | The explicit edge case requires a defined boundary outcome. |
| D-09 | Treat Rs 2,000 and Rs 5,000 thresholds as inclusive. | The statement uses `>=` semantics. |
| D-10 | Apply only the highest bill-threshold tier. | Threshold discounts are interpreted as non-cumulative tiers. |
| D-11 | Allocate bill-level discounts pro rata by taxable value. | GST must be calculated from each item's post-discount value. |
| D-12 | Assign rounding residual to the highest-value line, then line ID. | The allocation always reconciles exactly and is deterministic. |
| D-13 | Cap percentage coupons at Rs 200 after item offers. | This directly implements BR-11. |
| D-14 | Require a fixed coupon subtotal of at least three times coupon value. | This directly implements BR-11 validation. |
| D-15 | Enforce loyalty redemption in blocks of 100 points. | This implements BR-13 and avoids ambiguous fractional redemption. |
| D-16 | Make loyalty earn pending for seven days. | Returned purchases must not leave permanent points credits. |
| D-17 | Use configurable 22:00 as store closing time. | It gives the day-seven return edge case a reproducible boundary. |
| D-18 | Reject failed finalisation atomically. | A rejected command must not partially alter offer, tax or bill state. |
