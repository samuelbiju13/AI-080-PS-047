# AI-080-PS-047: Supermarket POS Engine

AI-080's command-file-driven retail billing backend for PS-047. The engine loads a product master, processes scanned/weighed products, applies offer precedence, calculates GST, manages loyalty points, processes eligible returns and produces till Z-reports.

## Requirements

Python 3.10 or later. The application uses only the Python standard library.

## Run

From the repository root:

```powershell
python run_pos.py examples/products.csv examples/happy_path.jsonl
```

For the loyalty, return and reporting demonstration:

```powershell
python run_pos.py examples/products.csv examples/member3_demo.jsonl
```

## Test

```powershell
python run_tests.py
```

The suite covers BR-01 through BR-20 and the stated boundary cases. See `docs/week_3_coverage.md` for rule-to-test traceability.

## Command file

Use one JSON object per line. Supported actions are:

`REGISTER_MEMBER`, `OPEN_BILL`, `SCAN`, `WEIGH`, `VOID`, `COUPON`, `REDEEM_POINTS`, `FINALISE`, `RETURN`, `SETTLE_LOYALTY`, and `Z_REPORT`.

`examples/` contains a product-master CSV and runnable command files.

## Project documents

- Final design document: `docs/AI-080-PS-047_Final_Design_Document.pdf`
- Decision log: `docs/decision_log.md`
- Demo recording script: `docs/demo_script.md`
- Viva preparation: `docs/viva_preparation.md`
- Member 3 module guide: `docs/member_3_module.md`
- Week 3 coverage register: `docs/week_3_coverage.md`
