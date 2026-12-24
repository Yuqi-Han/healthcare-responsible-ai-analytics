# Reproduce the study

Use Python 3.12 in a clean virtual environment. Run from the repository root without Python optimization. The static site also works by opening docs/index.html directly.

```sh
python -m pip install -r requirements.txt
python train.py --check
python replay.py --check
python -m unittest
python pipeline.py
python verify.py
```

Training check refits all candidates, checks selection and compares scores against scores.json.gz (mean absolute difference below 0.002 and maximum below 0.05 per method to allow platform variation). Reports always use the frozen snapshot. To regenerate it, run python train.py on a review branch, then repeat the checks. Investigate any change to precision, queue size, contract or narrative before refreshing the fixed regression tests, screenshot and documentation. Do not overwrite expected outputs to suppress a failure.

The pipeline writes work/risk.db and docs. Verification compares SQLite rows, Excel cells, CSV and HTML with a new build. Excel ZIP timestamps can differ. To compare the live site with the exact committed bytes, use a fresh checkout or restore the committed workbook first.

```sh
python -m pip install playwright
python -m playwright install chromium
python smoke.py
python online.py
```

## Optional local replicas

```sh
python -m pip install duckdb==1.4.3 fastapi httpx uvicorn
python advanced.py
python -m uvicorn api:app --host 127.0.0.1
```

Try GET /reports/checks and /cases/S2024-01989. The API reads SQLite locally. The Parquet audit reconstructs monthly amounts. For the PostgreSQL replica use Docker Compose with a disposable password from a shell.

```sh
export CATALOG_DEMO_PASSWORD="$(openssl rand -hex 16)"
docker compose up --build --exit-code-from verify
docker compose down -v
```

The final command removes the temporary Compose volumes for this demo. CI runs Windows and Linux rebuilds plus the container job before deploying docs alone to Pages from main. Compare each public file against Git before declaring success. To roll back a faulty revision, revert it through Git and repeat the release checks.

## V2 release and rollback

Run python train.py then python replay.py only on an experiment branch to refresh both compressed snapshots. Use the two --check commands for verification. The replay compares keys, labels and numeric scores with an absolute tolerance of 0.002 for floating-point values. A new snapshot requires review of summary text, fixtures, manifest and screenshot. policy.json contains governance and staffing settings. Run python pipeline.py and python verify.py after changes. Capture the preview with python smoke.py --capture.

For a local rollback drill, use a clean clone and Git worktrees. Keep the active branch untouched.

```sh
git worktree add --detach ../risk-baseline 1cb43cd982c0457424074f8f9a47742a4eff7d27
cd ../risk-baseline
python pipeline.py
python verify.py
```

Compare the baseline with the V2 audit before preparing a revert. Do not publish the baseline automatically. Baseline findings lack the extra feature gates. Run the standard V2 workflow on any repaired release. A failed test prevents publication. A model hold is a reportable result.
