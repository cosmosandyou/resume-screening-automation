import json
import subprocess
import sys
from pathlib import Path


def test_job_fit_evaluator_returns_aggregate_metrics(tmp_path):
    dataset = tmp_path / "private.jsonl"
    pairs = [
        {"resume_text": "Python developer", "requirements": {"required_skills": ["Python"]}, "eligible": True},
        {"resume_text": "Java developer", "requirements": {"required_skills": ["Python"]}, "eligible": False},
    ]
    dataset.write_text("\n".join(json.dumps(pair) for pair in pairs), encoding="utf-8")
    script = Path(__file__).resolve().parents[1] / "scripts" / "evaluate_job_fit.py"
    output = subprocess.check_output([sys.executable, str(script), str(dataset)], text=True)
    result = json.loads(output)
    assert result["records"] == 2
    assert result["true_positive"] == 1
    assert result["true_negative"] == 1
    assert "resume_text" not in output
