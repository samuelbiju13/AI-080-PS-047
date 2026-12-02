# AI-080-PS-047: Supermarket POS Engine

Command-file-driven retail billing backend for PS-047. Week 2 implements product-master loading, piece and weighed scans, voids, the MRP ceiling, baseline offer precedence (multi-buy and evening clearance), GST rate-group totals, receipt rendering, and unit tests.

## Run the example

Requires Python 3.10 or later. From the repository root:

```powershell
$env:PYTHONPATH = "src"
python -m pos_engine examples/products.csv examples/happy_path.jsonl
```

## Run tests

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

## Input files

The product master is a CSV. The command file uses one JSON object per line. Supported Week 2 actions are `OPEN_BILL`, `SCAN`, `WEIGH`, `VOID`, and `FINALISE`. See `examples/` for exact fields and a runnable happy path.

## Current scope and next phase

The Week 2 foundation deliberately does not yet include member pricing, coupons, bill thresholds, loyalty, returns, or Z-reports. Those are Week 3 rules and will be added behind the tested pricing pipeline.

## Week 1 design documents

- `AI-080-PS-047_Week1_Design_Document.pdf`
- `AI-080-PS-047_Week1_Design_Document.docx`
