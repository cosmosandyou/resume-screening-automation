"""Evaluate rules skill matching on a small, manually specified synthetic challenge set."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from screening import screen_resume


def main() -> None:
    os.environ["AI_PROVIDER"] = "rules"
    cases = json.loads((ROOT / "evaluation" / "skill_challenge.json").read_text(encoding="utf-8"))
    rows = []
    for case in cases:
        result = screen_resume(case["resume"], {"required_skills": [case["skill"]]})
        predicted = case["skill"] in result["matched_required_skills"]
        rows.append({"id": case["id"], "expected": case["expected"], "predicted": predicted})
    tp = sum(r["expected"] and r["predicted"] for r in rows)
    fp = sum(not r["expected"] and r["predicted"] for r in rows)
    fn = sum(r["expected"] and not r["predicted"] for r in rows)
    tn = sum(not r["expected"] and not r["predicted"] for r in rows)
    precision = tp / (tp + fp) if tp + fp else 0
    recall = tp / (tp + fn) if tp + fn else 0
    metrics = {"dataset": "12 manually specified synthetic skill-evidence cases", "scope": "skill mention/evidence detection, not job suitability", "tp": tp, "fp": fp, "tn": tn, "fn": fn, "accuracy": (tp + tn) / len(rows), "precision": precision, "recall": recall, "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0, "cases": rows}
    output = ROOT / "reports" / "synthetic-skill-validation.json"
    output.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
