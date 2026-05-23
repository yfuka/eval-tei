#!/bin/bash
set -e

COMMAND=$1
MODEL=$2
PROMPT_TYPE=${3:-document}

if [ -z "$COMMAND" ] || [ -z "$MODEL" ]; then
    echo "Usage: bash ./scripts/deploy.sh {start|stop|test} {30m|310m} [query]"
    exit 1
fi

CONFIG_PATH="./config/ruri-cpu-benchmark.json"

if [ "$COMMAND" = "start" ]; then
    # Pythonを使ってJSONから環境変数を抽出
    EVAL_STR=$(python -c "
import sys, json
with open('$CONFIG_PATH') as f:
    c = json.load(f)

model = next(m for m in c['models'] if m['name'] == '$MODEL')
tei = c['tei']

print(f\"export CPU_SET='{tei['cpu_set']}'\")
print(f\"export THREADS='{tei['threads']}'\")
print(f\"export MAX_BATCH_TOKENS='{model['max_batch_tokens']}'\")
print(f\"export HTTP_PORT='{model['http_port']}'\")
print(f\"export METRICS_PORT='{model['metrics_port']}'\")
print(f\"export MAX_CONCURRENT_REQUESTS='{tei['max_concurrent_requests']}'\")
print(f\"export MAX_CLIENT_BATCH_SIZE='{tei['max_client_batch_size']}'\")
print(f\"export MAX_BATCH_REQUESTS='{tei['max_batch_requests']}'\")
print(f\"export PAYLOAD_LIMIT='{tei['payload_limit']}'\")

if '$PROMPT_TYPE' == 'query':
    print(f\"export PROMPT='{tei['query_prompt']}'\")
else:
    print(f\"export PROMPT='{tei['document_prompt']}'\")
")
    eval "$EVAL_STR"

    echo "Starting tei-$MODEL via docker compose..."
    docker compose up -d tei-$MODEL
elif [ "$COMMAND" = "stop" ]; then
    echo "Stopping tei-$MODEL via docker compose..."
    docker compose stop tei-$MODEL
    docker compose rm -f tei-$MODEL
elif [ "$COMMAND" = "test" ]; then
    PORT=$(python -c "import json; c=json.load(open('$CONFIG_PATH')); print(next(m['http_port'] for m in c['models'] if m['name'] == '$MODEL'))")
    echo "Testing tei-$MODEL on port $PORT..."
    curl -s -X POST "http://127.0.0.1:$PORT/v1/embeddings" \
        -H "Content-Type: application/json" \
        -d "{\"model\": \"ruri-v3-$MODEL\", \"input\": \"これはテストです。\"}"
    echo
fi
