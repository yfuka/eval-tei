# Ruri v3 TEI CPU benchmark

日本語RAGのナレッジ登録を想定し、`cl-nagoya/ruri-v3-30m` と `cl-nagoya/ruri-v3-310m` を Hugging Face Text Embeddings Inference (TEI) でCPUホストして、AIPerfでembedding性能を測るための最小セットです。

主に見る指標は、検索時の1クエリlatencyではなく、chunkを大量にembeddingする登録処理の `chunks/sec`、`tokens/sec`、p95/p99 latency、error countです。

## 前提

- Docker
- Bash
- Python 3 / uv
- AIPerf

`scripts/deploy.sh` は `uv run python` で `scripts/deploy.py` を呼び出します。
疎通確認の `base_url`、embedding endpoint、metrics path、test input は `config/ruri-cpu-benchmark.json` から読み込みます。

AIPerfはこのリポジトリでは固定インストールしません。必要になったら、ユーザー確認のうえで `uv add --dev aiperf` を実行してください。実行時は `uv run` 経由で呼び出します。

TEI公式ドキュメントでは、CPU x86_64向けDocker imageとして `ghcr.io/huggingface/text-embeddings-inference:cpu-1.9`、ARM64向けに `cpu-arm64-1.9` が示されています。TEIの `--max-batch-tokens` は総batch token数の上限で、CPUを使い切るための重要な調整値です。

モデルID、ポート、TEIの基本値、AIPerfシナリオは `config/ruri-cpu-benchmark.json` にまとめています。まずはここだけ見れば測定条件を確認できます。

## 最小実行順

まずは1モデルずつ測ります。同じホストで2モデルを同時起動するとCPUやメモリ帯域が干渉します。

### 1. 30mを起動

```bash
bash ./scripts/deploy.sh start 30m
bash ./scripts/deploy.sh test 30m
```

### 2. 30mを測る

```bash
uv run python ./scripts/evaluate.py --model 30m --scenario ingest512
uv run python ./scripts/evaluate.py --model 30m --scenario ingest1024
uv run python ./scripts/evaluate.py --model 30m --scenario ingest2048
```

短時間の動作確認だけなら:

```bash
uv run python ./scripts/evaluate.py --model 30m --scenario smoke
uv run python ./scripts/evaluate.py --model 30m --scenario ingest512 --quick
```

### 3. 30mを止めて310mを起動

```bash
bash ./scripts/deploy.sh stop 30m
bash ./scripts/deploy.sh start 310m
bash ./scripts/deploy.sh test 310m
```

### 4. 310mを測る

```bash
uv run python ./scripts/evaluate.py --model 310m --scenario ingest512
uv run python ./scripts/evaluate.py --model 310m --scenario ingest1024
uv run python ./scripts/evaluate.py --model 310m --scenario ingest2048
```

### 5. 集計

```bash
uv run python ./scripts/summarize-aiperf.py --artifacts ./artifacts --output ./benchmark-results/summary.csv
```

`summary.csv` には可能な範囲で次を出します。

- `model`
- `isl`
- `prompt_batch_size`
- `concurrency`
- `max_batch_tokens`
- `request_throughput`
- `chunks_per_sec`
- `tokens_per_sec`
- `p50_ms`
- `p95_ms`
- `p99_ms`
- `errors`

AIPerfの出力列名はバージョンで変わる可能性があるため、集計スクリプトは列名を緩く推定します。推定できない列は空欄にし、元CSVを壊さず保持します。

## シナリオ

| Scenario | 用途 | ISL | prompt batch | concurrency / rate |
| --- | --- | ---: | --- | --- |
| `smoke` | 疎通確認 | 256 | 1 | concurrency 4 |
| `ingest512` | 標準chunk登録 | 512 | 16,32,64 | concurrency 1,2,4,8 |
| `ingest1024` | 長めchunk登録 | 1024 | 8,16,32 | concurrency 1,2,4 |
| `ingest2048` | 重めchunk登録 | 2048 | 4,8,16 | concurrency 1,2 |
| `burst512` | PDFアップロード風バースト | 512±128 | 8,16,32 | request-rate 1,5,10,20 |
| `query` | 検索時query embedding | 16,32,64,128 | 1 | request-rate 1,5,10,20,50 |

`query` を測る場合はTEIをquery prefixで起動します。第3引数に `query` を指定します。

```bash
bash ./scripts/deploy.sh stop 30m
bash ./scripts/deploy.sh start 30m query
uv run python ./scripts/evaluate.py --model 30m --scenario query
```

## max_batch_tokensを振る

`config/ruri-cpu-benchmark.json` の `max_batch_tokens` の値を書き換えて、再測定します。コマンドライン引数で渡す必要はありません。

```bash
bash ./scripts/deploy.sh stop 30m
bash ./scripts/deploy.sh start 30m
uv run python ./scripts/evaluate.py --model 30m --scenario ingest512 --prefix ruri30_ingest512_mbt65536
```

目安:

- 30m: 8192, 16384, 32768, 65536
- 310m: 4096, 8192, 16384, 32768

throughputが頭打ちになり、p99だけ悪化する設定は避けます。

## 実行時メモ

マシン情報を結果と一緒に残すには:

```bash
bash ./scripts/system-info.sh > ./benchmark-results/system-info.txt
```

ベクトルサイズの概算:

- 30m: 256 dim * float32 = 1,024 bytes/vector
- 310m: 768 dim * float32 = 3,072 bytes/vector

100万chunkなら生ベクトルだけで約1.0GB対3.1GBです。実運用ではmetadataとindex構造が追加されます。
