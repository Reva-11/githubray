# FinOps Anomaly Detection and Sankey

This is a standalone Python 3.11+ project. Its sample data is synthetic and
must never be loaded into the FinOps warehouse.

## Setup on Windows PowerShell

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Run anomaly detection

```powershell
python -m anomaly_detector.detector --resource-id resource-a
```

The webhook URL is read only from `WEBHOOK_URL`. Optional flags include
`--training-window`, `--contamination`, `--cost-multiplier`, and `--csv`.

Exit codes are `0` for no anomaly, `2` for anomaly, and `1` for errors.

## Build the Sankey diagram

```powershell
python sankey/build_sankey.py --start 2026-01-01 --end 2026-12-31
```

Use `--csv` to select a different input file. PNG export requires Kaleido.

## Run tests

```powershell
pytest -q
```
