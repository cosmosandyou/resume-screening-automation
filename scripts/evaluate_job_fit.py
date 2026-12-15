"""Evaluate rules screening on privately held, independently adjudicated JSONL pairs.

Each line: {"resume_text": str, "requirements": {"required_skills": [...],
"preferred_skills": [...]}, "eligible": true/false}. Output aggregate counts only.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from screening import screen_resume


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Private adjudicated JSONL file; never commit personal data")
    args = parser.parse_args()
    os.environ["AI_PROVIDER"] = "rules"
    tp = fp = tn = fn = 0
    with args.input.open(encoding="utf-8") as source:
        for line_number, line in enumerate(source, 1):
            if not line.strip():
                continue
            item = json.loads(line)
            if not isinstance(item.get("eligible"), bool) or not isinstance(item.get("resume_text"), str) or not isinstance(item.get("requirements"), dict):
                raise ValueError(f"Invalid record on line {line_number}; eligible must be boolean and resume_text/requirements must be present.")
            for name in ("required_skills", "preferred_skills"):
                value = item["requirements"].get(name, [])
                if not isinstance(value, list) or not all(isinstance(s, str) for s in value):
                    raise ValueError(f"Invalid {name} on line {line_number}.")
            predicted = screen_resume(item["resume_text"], item["requirements"])["recommendation"] == "interview"
            actual = item["eligible"]
            tp += int(predicted and actual)
            fp += int(predicted and not actual)
            tn += int(not predicted and not actual)
            fn += int(not predicted and actual)
    n = tp + fp + tn + fn
    if not n:
        raise SystemExit("No evaluation records found.")
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = 2 * precision * recall / (precision + recall) if precision is not None and recall is not None and precision + recall else (0.0 if precision == 0 and recall == 0 else None)
    print(json.dumps({"records": n, "true_positive": tp, "false_positive": fp, "true_negative": tn, "false_negative": fn, "accuracy": (tp + tn) / n, "precision": precision, "recall": recall, "f1": f1, "false_positive_rate": fp / (fp + tn) if fp + tn else None, "false_negative_rate": fn / (fn + tp) if fn + tp else None}, indent=2))


if __name__ == "__main__":
    main()
