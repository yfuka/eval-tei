import argparse
import json
import subprocess
from pathlib import Path


CONFIG_PATH = "./config/ruri-cpu-benchmark.json"


def load_config(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def find_model(config, name, config_path):
    for item in config["models"]:
        if item["name"] == name:
            return item
    raise SystemExit(f"Model '{name}' is not defined in {config_path}.")


def find_scenario(config, name, config_path):
    for item in config["aiperf"]["scenarios"]:
        if item["name"] == name:
            return item
    raise SystemExit(f"Scenario '{name}' is not defined in {config_path}.")


def run(args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def run_aiperf(args):
    config = load_config(args.config_path)
    model = find_model(config, args.model, args.config_path)
    scenario = find_scenario(config, args.scenario, args.config_path)
    aiperf = config["aiperf"]
    base_url = config["base_url"]

    artifact_dir = (args.artifact_dir or config["artifact_dir"]).replace("\\", "/")
    prefix = args.prefix or f"ruri{args.model}_{args.scenario}"
    scenario_args = (
        scenario.get("quick_benchmark_args")
        if args.quick and scenario.get("quick_benchmark_args")
        else scenario["benchmark_args"]
    )
    aiperf_args = [
        "profile",
        "--model",
        model["served_name"],
        "--tokenizer",
        model["model_id"],
        "--endpoint-type",
        aiperf["endpoint_type"],
        "--endpoint",
        aiperf["endpoint"],
        "--url",
        f"{base_url}:{model['http_port']}",
        "--random-seed",
        str(aiperf["random_seed"]),
        "--export-level",
        aiperf["export_level"],
        "--server-metrics",
        f"{base_url}:{model['metrics_port']}{aiperf['server_metrics_path']}",
        "--server-metrics-formats",
        "json",
        "csv",
        "--ui",
        aiperf["ui"],
        "--artifact-dir",
        artifact_dir,
        "--profile-export-prefix",
        prefix,
        *scenario_args,
    ]

    Path(artifact_dir).mkdir(parents=True, exist_ok=True)
    print(f"Running AIPerf: {args.model} / {args.scenario}")
    print(f"Artifacts: {artifact_dir}")
    print(f"Prefix: {prefix}")

    run(["uv", "run", "aiperf", *aiperf_args])


def main():
    parser = argparse.ArgumentParser(description="Run Ruri v3 TEI benchmark evaluation.")
    parser.add_argument("--model", default="30m")
    parser.add_argument("--config-path", default=CONFIG_PATH)
    parser.add_argument("--scenario", default="smoke")
    parser.add_argument("--artifact-dir", default="")
    parser.add_argument("--prefix", default="")
    parser.add_argument("--quick", action="store_true")

    args = parser.parse_args()
    run_aiperf(args)


if __name__ == "__main__":
    main()
