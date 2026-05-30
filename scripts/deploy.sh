#!/bin/bash
set -e

uv run python ./scripts/deploy.py "$@"
