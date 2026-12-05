"""Smoke test: the CLI runs a full dry-run end to end."""

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_cli_dry_run_writes_result(tmp_path):
    quote = tmp_path / "quote.txt"
    quote.write_text("Stay hungry, stay foolish.\nStewart Brand\n", encoding="utf-8")
    out = tmp_path / "result.json"

    proc = subprocess.run(
        [
            sys.executable, str(REPO_ROOT / "main.py"),
            "--dry-run", "--no-approval",
            "--quote-file", str(quote),
            "--run-id", "cli-smoke",
            "--output-json", str(out),
        ],
        cwd=tmp_path, capture_output=True, text=True, timeout=120,
    )

    assert proc.returncode == 0, proc.stdout + proc.stderr
    result = json.loads(out.read_text())
    assert result["run_id"] == "cli-smoke"
    assert result["status"] == "simulated"
    assert result["content"]["author"] == "Stewart Brand"
