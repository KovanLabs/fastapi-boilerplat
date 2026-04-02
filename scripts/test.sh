#!/usr/bin/env bash
set -euo pipefail

export SKIP_STARTUP_DB=${SKIP_STARTUP_DB:-true}
export REDIS_ENABLED=${REDIS_ENABLED:-false}
export OTEL_ENABLED=${OTEL_ENABLED:-false}

pytest -q
