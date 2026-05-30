import argparse
import json
import os
import subprocess
import urllib.request


CONFIG_PATH = "./config/ruri-cpu-benchmark.json"


def load_config(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def find_model(config, name, config_path):
    for item in config["models"]:
        if item["name"] == name:
            return item
    raise SystemExit(f"Model '{name}' is not defined in {config_path}.")


def compose_env(config, model, prompt_type):
    tei = config["tei"]
    env = os.environ.copy()
    env.update(
        {
            "CPU_SET": str(tei["cpu_set"]),
            "THREADS": str(tei["threads"]),
            "MAX_BATCH_TOKENS": str(model["max_batch_tokens"]),
            "HTTP_PORT": str(model["http_port"]),
            "METRICS_PORT": str(model["metrics_port"]),
            "MAX_CONCURRENT_REQUESTS": str(tei["max_concurrent_requests"]),
            "MAX_CLIENT_BATCH_SIZE": str(tei["max_client_batch_size"]),
            "MAX_BATCH_REQUESTS": str(tei["max_batch_requests"]),
            "PAYLOAD_LIMIT": str(tei["payload_limit"]),
            "PROMPT": tei["query_prompt"] if prompt_type == "query" else tei["document_prompt"],
        }
    )
    return env


def main():
    parser = argparse.ArgumentParser(description="Deploy and test Ruri v3 TEI services.")
    parser.add_argument("command", choices=["start", "stop", "test"])
    parser.add_argument("model", choices=["30m", "310m"])
    parser.add_argument("prompt_type", nargs="?", default="document", choices=["document", "query"])
    parser.add_argument("--config-path", default=CONFIG_PATH)

    args = parser.parse_args()
    config = load_config(args.config_path)
    model = find_model(config, args.model, args.config_path)

    if args.command == "start":
        print(f"Starting tei-{model['name']} via docker compose...")
        subprocess.run(
            ["docker", "compose", "up", "-d", f"tei-{model['name']}"],
            check=True,
            env=compose_env(config, model, args.prompt_type),
        )
    elif args.command == "stop":
        print(f"Stopping tei-{model['name']} via docker compose...")
        env = compose_env(config, model, args.prompt_type)
        subprocess.run(["docker", "compose", "stop", f"tei-{model['name']}"], check=True, env=env)
        subprocess.run(["docker", "compose", "rm", "-f", f"tei-{model['name']}"], check=True, env=env)
    elif args.command == "test":
        url = f"{config['base_url']}:{model['http_port']}{config['aiperf']['endpoint']}"
        payload = json.dumps(
            {"model": model["served_name"], "input": config["test_input"]},
            ensure_ascii=False,
        ).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        print(f"Testing tei-{model['name']} on {url}...")
        with urllib.request.urlopen(request) as response:
            print(response.read().decode("utf-8"))


if __name__ == "__main__":
    main()
