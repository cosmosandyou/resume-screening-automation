"""Compare rules scorer with the 2026 synthetic dataset's listed matches.

For each job, evaluate its first listed relevant resume and one reproducibly sampled
unlisted resume. Unlisted is a proxy, not a confirmed negative. No model is trained.
"""
from __future__ import annotations

import json
import os
import random
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from screening import screen_resume


def main() -> None:
    os.environ["AI_PROVIDER"] = "rules"
    os.environ["INTERVIEW_THRESHOLD"] = "70"
    randomizer = random.Random(42)
    resumes = pd.read_parquet(ROOT / "data/raw/resumes_2026.parquet").set_index("resume_id")
    jobs = pd.read_parquet(ROOT / "data/raw/jobs_2026.parquet").set_index("job_id")
    matches = pd.read_parquet(ROOT / "data/raw/matches_2026.parquet")
    ids = list(resumes.index)
    tp = fp = tn = fn = 0
    skipped = 0
    for row in matches.itertuples(index=False):
        relevant = list(row.relevant_resume_ids)
        if not relevant or row.job_id not in jobs.index or relevant[0] not in resumes.index:
            skipped += 1
            continue
        negative = randomizer.choice(ids)
        while negative in relevant:
            negative = randomizer.choice(ids)
        job = jobs.loc[row.job_id]
        requirements = {"required_skills": list(job.must_have_skills), "preferred_skills": list(job.nice_to_have_skills)}
        for rid, label in ((relevant[0], True), (negative, False)):
            resume = resumes.loc[rid]
            # Structured synthetic skills are rendered into text to exercise the actual rules scorer.
            text = str(resume.summary) + "\nSkills: " + ", ".join(resume.skills) + "\n" + "\n".join(resume.experience_bullets)
            predicted = screen_resume(text, requirements)["recommendation"] == "interview"
            tp += int(label and predicted)
            fn += int(label and not predicted)
            fp += int(not label and predicted)
            tn += int(not label and not predicted)
    total = tp + fp + tn + fn
    if not total:
        raise SystemExit("No valid pairs found")
    precision = tp / (tp + fp) if tp + fp else 0
    recall = tp / (tp + fn) if tp + fn else 0
    metrics = {"dataset": "michaelozon/candidate-matching-synthetic", "revision": "178ab864dcad9910c5670d43e4bdbbb901a11f18", "year": 2026, "task": "agreement with listed synthetic matches, first listed vs one randomly sampled unlisted per job", "seed": 42, "threshold": 70, "pairs": total, "jobs_skipped": skipped, "tp": tp, "fp": fp, "tn": tn, "fn": fn, "accuracy": (tp + tn) / total, "precision": precision, "recall": recall, "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0}
    (ROOT / "reports/2026-synthetic-comparison.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
