#!/usr/bin/env bash
set -euo pipefail

ruff check app tests
python -m compileall app alembic
