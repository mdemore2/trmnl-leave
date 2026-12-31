"""Container startup settings supported by the deployment host."""

from pathlib import Path


def test_compose_avoids_no_new_privileges_but_keeps_other_hardening():
    compose = (Path(__file__).resolve().parents[2] / "docker-compose.yml").read_text()
    assert "no-new-privileges" not in compose
    assert "read_only: true" in compose
    assert "cap_drop:\n      - ALL" in compose
