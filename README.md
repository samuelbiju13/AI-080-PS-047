# AI-080-PS-047: Supermarket POS Engine

Command-file-driven retail billing backend for PS-047. The project now includes the Week 2 core flow and Member 3's financial-close module: GST rate-group totals, loyalty points, eligible returns, audit-ready return notes and daily Z-reports.

## Run the example

Requires Python 3.10 or later. From the repository root:

```powershell
$env:PYTHONPATH = "src"
python -m pos_engine examples/products.csv examples/happy_path.jsonl
```

To run Samuel's end-to-end module demonstration (loyalty redemption, return note and daily reports):

```powershell
$env:PYTHONPATH = "src"
python -m pos_engine examples/products.csv examples/member3_demo.jsonl
```

## Run tests

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

## Input files

The product master is a CSV. The command file uses one JSON object per line. Supported Week 2 actions are `OPEN_BILL`, `SCAN`, `WEIGH`, `VOID`, and `FINALISE`. See `examples/` for exact fields and a runnable happy path.

## Current scope and next phase

All Week 3 pricing rules are implemented: member pricing, percentage/fixed coupons, non-cumulative bill thresholds, deterministic pro-rata allocation, loyalty, returns and Z-reports. See `docs/week_3_coverage.md` for the BR-to-test traceability register and `docs/member_3_module.md` for Samuel's module/viva notes.

## Week 1 design documents

- `AI-080-PS-047_Week1_Design_Document.pdf`
- `AI-080-PS-047_Week1_Design_Document.docx`
