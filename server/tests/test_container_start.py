"""Check the Docker exec target without requiring a daemon."""

import json
from pathlib import Path


def test_container_launches_uvicorn_via_python_module():
    dockerfile = (Path(__file__).resolve().parents[2] / "Dockerfile").read_text()
    command = json.loads(next(line.removeprefix("CMD ") for line in dockerfile.splitlines() if line.startswith("CMD ")))
    assert command == ["python", "-m", "uvicorn", "server.app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
