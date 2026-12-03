#!/usr/bin/env bash
# LeapTutor AI - start script for macOS / Linux
set -e
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
pip install -q -r requirements.txt
[ -f .env ] || cp .env.example .env
echo "Demo: http://localhost:8100/demo   API docs: http://localhost:8100/docs"
python -m uvicorn app.main:app --host 0.0.0.0 --port 8100 --reload
