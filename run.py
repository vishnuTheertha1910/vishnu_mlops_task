import argparse, json, logging, os, sys, time
from io import StringIO
import numpy as np
import pandas as pd
import yaml

REQUIRED_KEYS = ["seed", "window", "version"]


def get_args():
    p = argparse.ArgumentParser()
    p.add_argument("--input", required=True)
    p.add_argument("--config", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--log-file", required=True)
    return p.parse_args()


def setup_logger(path):
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[logging.FileHandler(path, mode="w"), logging.StreamHandler(sys.stderr)],
    )
    return logging.getLogger()


def load_config(path):
    if not os.path.exists(path):
        raise ValueError(f"Config file not found: {path}")
    with open(path) as f:
        cfg = yaml.safe_load(f)
    if not isinstance(cfg, dict):
        raise ValueError("Config must be a YAML mapping")
    missing = [k for k in REQUIRED_KEYS if k not in cfg]
    if missing:
        raise ValueError(f"Config missing field(s): {missing}")
    if not isinstance(cfg["window"], int) or cfg["window"] < 1:
        raise ValueError("'window' must be a positive integer")
    return cfg


def load_data(path):
    if not os.path.exists(path):
        raise ValueError(f"Input file not found: {path}")
    if os.path.getsize(path) == 0:
        raise ValueError(f"Input file is empty: {path}")
    try:
        df = pd.read_csv(path)
    except pd.errors.ParserError as e:
        raise ValueError(f"Invalid CSV: {e}")

    # Handle files where each whole line is wrapped in one outer quote pair
    # (e.g. "col1,col2,col3" as a literal single field) -- strip and re-parse.
    if len(df.columns) == 1 and "," in df.columns[0]:
        with open(path) as f:
            lines = [line.strip().strip('"') for line in f]
        df = pd.read_csv(StringIO("\n".join(lines)))

    if df.empty:
        raise ValueError("CSV has no rows")
    if "close" not in df.columns:
        raise ValueError(f"'close' column missing. Found: {list(df.columns)}")
    if not pd.api.types.is_numeric_dtype(df["close"]):
        raise ValueError("'close' column must be numeric")
    return df


def compute_signal(df, window, log):
    df["rolling_mean"] = df["close"].rolling(window).mean()
    valid = df["rolling_mean"].notna()
    if valid.sum() == 0:
        raise ValueError(f"window={window} too large for {len(df)} rows")
    if (~valid).sum():
        log.warning(f"{(~valid).sum()} row(s) dropped (incomplete window)")
    df["signal"] = np.where(df["close"] > df["rolling_mean"], 1, 0)
    return len(df), float(df.loc[valid, "signal"].mean())


def write_json(path, data):
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def main():
    args = get_args()
    log = setup_logger(args.log_file)
    t0 = time.perf_counter()
    log.info("Job started")

    version = "unknown"
    try:
        cfg = load_config(args.config)
        version = cfg["version"]
        np.random.seed(cfg["seed"])
        log.info(f"Config OK: seed={cfg['seed']} window={cfg['window']} version={version}")

        df = load_data(args.input)
        log.info(f"Loaded {len(df)} rows")

        rows, signal_rate = compute_signal(df, cfg["window"], log)

        metrics = {
            "version": version,
            "rows_processed": rows,
            "metric": "signal_rate",
            "value": round(signal_rate, 4),
            "latency_ms": int((time.perf_counter() - t0) * 1000),
            "seed": cfg["seed"],
            "status": "success",
        }
        write_json(args.output, metrics)
        log.info(f"Done: {metrics}")
        print(json.dumps(metrics, indent=2))

    except Exception as e:
        log.error(f"Job failed: {e}", exc_info=True)
        err = {"version": version, "status": "error", "error_message": str(e)}
        write_json(args.output, err)
        print(json.dumps(err, indent=2))
        sys.exit(1)


if __name__ == "__main__":
    main()