#!/usr/bin/env bash
set -euo pipefail

echo "Timestamp: $(date --iso-8601=seconds)"
echo
echo "CPU"
lscpu
echo
echo "Memory"
free -h
echo
echo "OS"
uname -a
if [[ -r /etc/os-release ]]; then
  cat /etc/os-release
fi
echo
echo "Docker"
docker version
echo
echo "Containers"
docker ps --format "table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"
