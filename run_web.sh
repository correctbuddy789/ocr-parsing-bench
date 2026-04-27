#!/bin/bash
source venv/bin/activate
set -a
source .env
set +a
export FLASK_APP=app/main.py
export FLASK_ENV=development
flask run --port 5001 --host=0.0.0.0
