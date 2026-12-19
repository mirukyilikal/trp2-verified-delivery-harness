#!/usr/bin/env bash
set -e
echo "starting harness on port ${PORT:-8080}"
exec python3 -m src.relay_client
