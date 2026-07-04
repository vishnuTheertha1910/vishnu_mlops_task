# MLOps Batch Job — Rolling Mean Signal Generator

A minimal, reproducible batch job that reads OHLCV data, computes a rolling
mean on `close`, derives a binary trading signal, and emits structured
metrics and logs. Built for the T0 ML/MLOps Engineering Internship technical
assessment.

## What it does

1. Loads and validates a YAML config (`seed`, `window`, `version`)
2. Loads and validates an OHLCV CSV (requires a `close` column)
3. Computes a rolling mean of `close` over `window` periods
4. Generates a binary signal: `1` if `close > rolling\_mean`, else `0`
5. Writes structured metrics to a JSON file and detailed logs to a log file
6. Prints the final metrics JSON to stdout
7. Exits `0` on success, non-zero on any failure

## Design notes

* **First `window - 1` rows**: these have no complete rolling window, so
`rolling\_mean` is `NaN` for them. These rows are **excluded** from signal
generation and from the `signal\_rate` calculation (rather than
forward-filled), and the count of excluded rows is logged as a `WARNING`.
* **Determinism**: `rows\_processed` and `signal\_rate` are identical across
repeated runs on the same input (verified). `latency\_ms` will naturally
vary run-to-run since it measures wall-clock execution time — this is
expected and does not affect determinism of the actual signal output.
* **Error handling**: every failure mode (missing file, empty file, invalid
CSV, missing `close` column, invalid/incomplete config) is caught, logged
with a full traceback, and results in a `metrics.json` with
`"status": "error"` plus a non-zero exit code — never a silent crash.

## Repo contents

```
run.py              # main script
config.yaml          # seed / window / version
data.csv             # OHLCV input data
requirements.txt
Dockerfile
.dockerignore
README.md
metrics.json         # sample output from a successful run
run.log              # sample log from a successful run
```

## Local run instructions

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the job
python run.py --input data.csv --config config.yaml --output metrics.json --log-file run.log
```

No paths are hardcoded inside `run.py` — all four arguments are required
CLI flags, so the script can be pointed at any input/config/output location.

## Docker build \& run instructions

```bash
docker build -t mlops-task .
docker run --rm mlops-task
```

The container bundles `data.csv` and `config.yaml` at `/app`, and its
`CMD` runs the same CLI shown above with those in-container paths as
arguments — so no extra flags are needed at `docker run` time. The
container prints the final `metrics.json` contents to stdout and exits
`0` on success, non-zero on failure.

## Example `metrics.json` (success)

```json
{
  "version": "v1",
  "rows\_processed": 10000,
  "metric": "signal\_rate",
  "value": 0.4991,
  "latency\_ms": 141,
  "seed": 42,
  "status": "success"
}
```

## Example `metrics.json` (error)

```json
{
  "version": "v1",
  "status": "error",
  "error\_message": "Required column 'close' not found. Columns present: \['open', 'high', 'low', 'volume']"
}
```

## Note on `data.csv`

The `data.csv` included here is a synthetically generated 10,000-row OHLCV
dataset (deterministic, seed=7) used to validate the pipeline end-to-end.
Replace it with the actual provided dataset before final submission if a
different file was supplied.

