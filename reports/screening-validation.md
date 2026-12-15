# Screening validation

## What was measured

`python scripts/evaluate_skill_challenge.py` runs the actual rules scorer against 12 hand-written, synthetic cases. The reference label means that the named skill is affirmatively mentioned as an exact skill; it does not mean the person is qualified. Case 07 counts learning the skill as a positive mention, not professional experience. The labels were written for this diagnostic set by the project author, not independent recruiters. This is a deliberately small challenge set, not an estimate of population performance.

| Measure | Result |
| --- | ---: |
| Accuracy | 8/12 (66.7%) |
| Precision | 6/10 (60.0%) |
| Recall | 6/6 (100%) |
| F1 | 75.0% |
| False positives / false negatives | 4 / 0 |

The false positives are cases 05 (SQL inside PostgreSQL), 06 (negated Python experience), 08 (Java inside JavaScript), and 10 (Excel inside excellent). Case 05 is deliberately labelled based on an exact skill mention; PostgreSQL may imply SQL knowledge in practice, which underlines the difference between this test and a job-fit judgement. The scorer uses substring matching and is not negation-aware. These findings do not establish fairness, hiring accuracy, or real-world job-fit performance. The separate 70.62% category classifier is an experimental baseline and is not used by `/screen`.

## 2026 synthetic dataset comparison

The [Candidate-Job Matching Synthetic Dataset](https://huggingface.co/datasets/michaelozon/candidate-matching-synthetic), released in January 2026, contains generated resumes, jobs, and skill-overlap-based match lists. We pinned revision `178ab864dcad9910c5670d43e4bdbbb901a11f18`. For each of 2,500 jobs, the experiment selected the first listed relevant resume and one randomly sampled unlisted resume (seed 42), for 5,000 pairs. The unlisted item is a **proxy negative**, not a verified unsuitable candidate. We rendered each synthetic resume's structured skills into text, used the job's structured must-have and nice-to-have skills, and ran the same rules scorer at threshold 70. No model was trained.

Agreement with listed versus sampled-unlisted labels: **83.96% accuracy, 91.46% precision, 74.92% recall, and 82.37% F1**; counts are TP 1,873, FP 175, TN 2,325, FN 627. The balanced 50/50 sampling was imposed by this experiment and does not represent prevalence in applicant pools. The source's match labels and this scorer both depend on skill overlap, the unlisted set may contain relevant resumes, and the inputs are generated, not real applicants. These numbers are not hiring accuracy, fairness, or a head-to-head comparison with the 2022 category classifier; the tasks and populations differ. The source dataset card contains inconsistent match-count descriptions, so the experiment uses the actual pinned files and reports its own pair count.

To reproduce, install `requirements-eda.txt`, download the pinned `resumes/train-00000-of-00001.parquet`, `jobs/train-00000-of-00001.parquet`, and `matches/train-00000-of-00001.parquet` files from the dataset into `data/raw/` as `resumes_2026.parquet`, `jobs_2026.parquet`, and `matches_2026.parquet`, then run `python scripts/evaluate_2026_synthetic.py`. The raw data is not committed; aggregate results are in `reports/2026-synthetic-comparison.json`.

## Validating job-fit decisions

1. Define a specific role, job criteria, and a binary decision rubric before reviewing examples. Include clear positive, negative, and ambiguous examples; keep ambiguous cases separate until adjudicated.
2. Obtain consented resume–job pairs that reflect the intended population. Keep identifying information and the data outside Git. Separate development from a locked held-out test set by candidate, and record collection and selection criteria.
3. Have at least two qualified reviewers independently apply the rubric without seeing the model result. Measure agreement, resolve disagreements with a documented adjudication process, and retain an audit trail. The model must not generate its own reference labels.
4. Run `python scripts/evaluate_job_fit.py path/to/private.jsonl` on the held-out adjudicated pairs. Each JSONL line contains `resume_text`, a `requirements` object, and an independently adjudicated boolean `eligible`. The evaluator prints aggregate accuracy, precision, recall, F1, false-positive and false-negative rates; it does not write resumes to the repository. `eligible=true` is compared to the scorer's `interview` recommendation.
5. Report sample sizes, confidence intervals, class balance, role-specific results, and errors. If lawful and appropriately consented demographic data is available, audit group-level outcomes and uncertainty; do not infer protected attributes from resumes. Review privacy, access controls, retention, accessibility, and applicable employment obligations with responsible specialists before real-world use.

No adjudicated resume–job dataset is supplied, so these hiring metrics have not been computed. A dataset designed for one role or population does not automatically generalize to another. Treat screening output as decision support, never an automatic rejection.
