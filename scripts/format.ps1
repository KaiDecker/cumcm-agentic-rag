$ErrorActionPreference = "Stop"

python -m ruff format .
python -m ruff check . --fix