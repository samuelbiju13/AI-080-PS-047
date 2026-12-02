# Five-Minute Demo Script

Use the terminal from the repository root. Before recording, run `python run_tests.py` once and keep the output visible briefly.

## 0:00-0:30: Introduce the system

Say: “AI-080-PS-047 is a command-file-driven supermarket POS backend. It handles weighed and scanned products, offer precedence, GST, loyalty, returns and daily till reconciliation. There is deliberately no UI because the project is evaluated on business-rule correctness.”

Show `README.md`, `docs/week_3_coverage.md`, then `python run_tests.py` and point out the passing suite.

## 0:30-1:40: Core billing and offers

Run:

```powershell
python run_pos.py examples/products.csv examples/happy_path.jsonl
```

Explain the output: the tomato scan uses gross-minus-tare weight and evening clearance; the three soaps form a cross-SKU multi-buy group; the cheapest soap is free; GST is printed once per rate group.

## 1:40-2:50: Loyalty and return flow

Run:

```powershell
python run_pos.py examples/products.csv examples/member3_demo.jsonl
```

Explain: the member burns 100 points, which is Rs 25 and below the 20% cap. Earned points remain pending. The return note references the original bill rather than editing it. The two Z-reports keep sales and refunds on their respective business dates.

## 2:50-3:50: Explain pricing precedence

Open `src/pos_engine/engine.py` and point to the sequence in `finalise`:

1. Item offers: multi-buy, clearance, member price.
2. Coupon.
3. Bill threshold.
4. Loyalty redemption.
5. GST by rate group.

State that earlier item-level offers consume eligibility for later item-level offers, while bill-level discounts are allocated across remaining taxable value.

## 3:50-4:35: Show validation and edge cases

Open `tests/test_week3_pricing.py` and mention exact 0.005 KG acceptance, member price above MRP, fourth item in a multi-buy group, exact Rs 2,000 threshold, 100-point redemption on a Rs 100 bill, and the day-seven closing return boundary.

## 4:35-5:00: Close

Say: “The codebase maps BR-01 through BR-20 to automated tests, preserves paid records for audit, and keeps each member’s service boundary explicit for the viva.”
