#!/usr/bin/env bash
# Engram — Alibaba Cloud ECS bootstrap (Ubuntu 22.04, Singapore region recommended).
# Usage: QWEN_API_KEY=sk-... bash deploy/ecs-bootstrap.sh
set -euo pipefail
: "${QWEN_API_KEY:?Set QWEN_API_KEY (Alibaba Cloud Model Studio API key)}"

sudo apt-get update -y && sudo apt-get install -y docker.io
sudo docker build -t engram -f deploy/Dockerfile .
sudo docker rm -f engram 2>/dev/null || true
sudo docker run -d --name engram --restart unless-stopped \
  -p 80:8000 -v engram-data:/data \
  -e QWEN_API_KEY="$QWEN_API_KEY" \
  -e QWEN_BASE_URL="${QWEN_BASE_URL:-https://dashscope-intl.aliyuncs.com/compatible-mode/v1}" \
  engram
echo "Engram live on port 80. Proof of deployment: curl http://localhost/api/health"
