#!/usr/bin/env bash
# start_backend.sh – development helper to launch the FastAPI backend
set -e
ROOT_DIR=$(cd "$(dirname "$0")/.." && pwd)
exec "$ROOT_DIR/start_backend.sh"
