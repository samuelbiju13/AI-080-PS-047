# Week 3 Rule and Edge-Case Coverage

The Week 3 gate is complete only when every business rule has an executable test. The table below maps rule IDs to the current test suite.

| Rule | Primary automated coverage |
| --- | --- |
| BR-01 | `test_BR_01_rejects_invalid_catalog_rate_and_duplicate_barcode` |
| BR-02 | `test_BR_02_rejects_unknown_barcode_and_wrong_unit` |
| BR-03 | `test_BR_03_accepts_exact_minimum_weight`, `test_BR_03_rejects_weight_below_minimum` |
| BR-04 | `test_BR_04_rounds_weighed_price_half_up_to_paisa` |
| BR-05 | `test_BR_05_caps_selling_price_at_mrp` |
| BR-06 | `test_BR_06_earlier_item_offer_excludes_member_price` |
| BR-07 | `test_BR_07_makes_cheapest_in_trio_free` |
| BR-08 | `test_BR_08_fourth_multi_buy_item_starts_new_group` |
| BR-09 | `test_BR_09_applies_at_exactly_2000` |
| BR-10 | `test_BR_10_member_price_replaces_selling_price_and_caps_at_mrp` |
| BR-11 | `test_BR_11_percentage_coupon_caps_at_200_and_fixed_coupon_gate`, `test_BR_11_rejects_second_coupon` |
| BR-12 | `test_BR_12_applies_threshold_after_coupon_and_allocates_exactly`, `test_edge_subtotal_exactly_2000_after_coupon_gets_100_discount` |
| BR-13 | `test_BR_13_redeems_only_available_points_and_records_burn`, `test_BR_13_one_hundred_points_on_hundred_rupee_bill_hits_cap` |
| BR-14 | `test_BR_14_rounds_gst_per_rate_group` |
| BR-15 | `test_BR_15_earns_points_only_after_return_window`, `test_BR_15_excludes_tobacco_and_liquor_from_earn` |
| BR-16 | `test_BR_16_rejects_weighed_return_and_late_return`, `test_edge_return_on_day_seven_at_store_closing_is_accepted` |
| BR-17 | `test_BR_17_deducts_retained_free_item_when_return_breaks_group`, `test_edge_returning_the_free_multi_buy_item_refunds_zero` |
| BR-18 | `test_BR_18_z_report_keeps_refunds_separate` |
| BR-19 | `test_BR_19_cannot_void_after_payment` |
| BR-20 | `test_BR_13_rejects_redemption_above_20_percent_cap` |

The test suite is intentionally split by ownership: scan/catalogue basics, Member 3 financial services, and Week 3 pricing/offer rules. This lets each team member show a clear responsibility boundary during the viva.
