import argparse
import csv
import re
from pathlib import Path


FIELD_ALIASES = {
    "request_throughput": [
        "request_throughput",
        "request_throughput_per_second",
        "requests_per_second",
        "request_per_second",
        "req_per_sec",
        "req/s",
    ],
    "p50_ms": [
        "request_latency_p50",
        "request_latency_50",
        "request_latency_median",
        "latency_p50",
        "p50_latency",
        "p50_ms",
    ],
    "p95_ms": [
        "request_latency_p95",
        "request_latency_95",
        "latency_p95",
        "p95_latency",
        "p95_ms",
    ],
    "p99_ms": [
        "request_latency_p99",
        "request_latency_99",
        "latency_p99",
        "p99_latency",
        "p99_ms",
    ],
    "errors": [
        "error_count",
        "errors",
        "failed_requests",
        "request_failure_count",
        "failure_count",
    ],
    "cpu_percent": [
        "cpu_percent",
        "cpu_usage",
        "process_cpu_usage",
        "system_cpu_usage",
    ],
}

CONFIG_ALIASES = {
    "model": ["model", "model_name", "model_names"],
    "isl": ["isl", "prompt_input_tokens_mean", "synthetic_input_tokens_mean"],
    "prompt_batch_size": ["prompt_batch_size", "batch_size_text", "batch_size"],
    "concurrency": ["concurrency"],
    "request_rate": ["request_rate"],
    "max_batch_tokens": ["max_batch_tokens"],
}


def norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")


def to_float(value):
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    text = text.replace(",", "")
    match = re.search(r"-?\d+(?:\.\d+)?", text)
    if not match:
        return None
    try:
        return float(match.group(0))
    except ValueError:
        return None


def find_by_alias(row, aliases):
    normalized = {norm(k): v for k, v in row.items()}
    for alias in aliases:
        key = norm(alias)
        if key in normalized:
            value = to_float(normalized[key])
            if value is not None:
                return value
    for alias in aliases:
        key = norm(alias)
        for row_key, value in normalized.items():
            if key in row_key:
                parsed = to_float(value)
                if parsed is not None:
                    return parsed
    return None


def find_text_value(row, aliases):
    normalized = {norm(k): v for k, v in row.items()}
    for alias in aliases:
        key = norm(alias)
        if key in normalized and str(normalized[key]).strip():
            return str(normalized[key]).strip()
    for alias in aliases:
        key = norm(alias)
        for row_key, value in normalized.items():
            if key in row_key and str(value).strip():
                return str(value).strip()
    return ""


def parse_from_blob(blob, name):
    patterns = {
        "isl": [r"\bisl[_=-]?(\d+)", r"input[_-]?tokens[_=-]?(\d+)"],
        "prompt_batch_size": [r"prompt[_-]?batch[_-]?size[_=-]?(\d+)", r"batch[_-]?size[_=-]?(\d+)"],
        "concurrency": [r"concurrency[_=-]?(\d+)"],
        "request_rate": [r"request[_-]?rate[_=-]?(\d+(?:\.\d+)?)"],
        "max_batch_tokens": [r"mbt[_=-]?(\d+)", r"max[_-]?batch[_-]?tokens[_=-]?(\d+)"],
    }
    for pattern in patterns.get(name, []):
        match = re.search(pattern, blob, re.IGNORECASE)
        if match:
            return to_float(match.group(1))
    return None


def parse_model_from_path(path: Path):
    text = str(path).lower()
    if "ruri310" in text or "310m" in text:
        return "ruri-v3-310m"
    if "ruri30" in text or "30m" in text:
        return "ruri-v3-30m"
    return ""


def read_summary_rows(path: Path):
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        return list(reader)


def candidate_csvs(artifact_dir: Path):
    for path in artifact_dir.rglob("*.csv"):
        lower = path.name.lower()
        if any(skip in lower for skip in ("server_metrics", "timeslices", "gpu_telemetry")):
            continue
        yield path


def summarize_file(path: Path):
    rows = read_summary_rows(path)
    output = []
    for row in rows:
        blob = " ".join(str(value) for value in row.values())
        source_blob = f"{path.stem} {blob}"

        item = {
            "source_file": str(path),
            "model": find_text_value(row, CONFIG_ALIASES["model"]) or parse_model_from_path(path),
        }

        for name in ("isl", "prompt_batch_size", "concurrency", "request_rate", "max_batch_tokens"):
            item[name] = find_by_alias(row, CONFIG_ALIASES[name])
            if item[name] is None:
                item[name] = parse_from_blob(source_blob, name)

        for name, aliases in FIELD_ALIASES.items():
            item[name] = find_by_alias(row, aliases)

        throughput = item["request_throughput"]
        batch_size = item["prompt_batch_size"]
        isl = item["isl"]
        item["chunks_per_sec"] = throughput * batch_size if throughput is not None and batch_size is not None else None
        item["tokens_per_sec"] = item["chunks_per_sec"] * isl if item["chunks_per_sec"] is not None and isl is not None else None

        missing = []
        for required in ("request_throughput", "prompt_batch_size", "isl"):
            if item.get(required) is None:
                missing.append(required)
        item["notes"] = "" if not missing else "missing: " + ",".join(missing)
        output.append(item)
    return output


def fmt(value):
    if value is None:
        return ""
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return f"{value:.6g}"
    return str(value)


def main():
    parser = argparse.ArgumentParser(description="Summarize AIPerf embedding benchmark CSV files.")
    parser.add_argument("--artifacts", required=True, help="AIPerf artifact directory")
    parser.add_argument("--output", required=True, help="Summary CSV path")
    args = parser.parse_args()

    artifact_dir = Path(args.artifacts)
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    all_rows = []
    for path in candidate_csvs(artifact_dir):
        all_rows.extend(summarize_file(path))

    fields = [
        "source_file",
        "model",
        "max_batch_tokens",
        "isl",
        "prompt_batch_size",
        "concurrency",
        "request_rate",
        "p50_ms",
        "p95_ms",
        "p99_ms",
        "request_throughput",
        "chunks_per_sec",
        "tokens_per_sec",
        "cpu_percent",
        "errors",
        "notes",
    ]

    with out_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in all_rows:
            writer.writerow({field: fmt(row.get(field)) for field in fields})

    print(f"Wrote {len(all_rows)} rows to {out_path}")
    if not all_rows:
        print(f"No summary CSV files found under {artifact_dir}")


if __name__ == "__main__":
    main()
