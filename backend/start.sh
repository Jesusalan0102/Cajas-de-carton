#!/bin/bash
set -e
cd "$(dirname "$0")"
# Render y servicios similares indican el puerto en PORT.
exec uvicorn main:app --host 0.0.0.0 --port "${PORT:-9000}" --workers 1 --log-level info
