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

## Validating job-fit decisions

1. Define a specific role, job criteria, and a binary decision rubric before reviewing examples. Include clear positive, negative, and ambiguous examples; keep ambiguous cases separate until adjudicated.
2. Obtain consented resume–job pairs that reflect the intended population. Keep identifying information and the data outside Git. Separate development from a locked held-out test set by candidate, and record collection and selection criteria.
3. Have at least two qualified reviewers independently apply the rubric without seeing the model result. Measure agreement, resolve disagreements with a documented adjudication process, and retain an audit trail. The model must not generate its own reference labels.
4. Run `python scripts/evaluate_job_fit.py path/to/private.jsonl` on the held-out adjudicated pairs. Each JSONL line contains `resume_text`, a `requirements` object, and an independently adjudicated boolean `eligible`. The evaluator prints aggregate accuracy, precision, recall, F1, false-positive and false-negative rates; it does not write resumes to the repository. `eligible=true` is compared to the scorer's `interview` recommendation.
5. Report sample sizes, confidence intervals, class balance, role-specific results, and errors. If lawful and appropriately consented demographic data is available, audit group-level outcomes and uncertainty; do not infer protected attributes from resumes. Review privacy, access controls, retention, accessibility, and applicable employment obligations with responsible specialists before real-world use.

No adjudicated resume–job dataset is supplied, so these hiring metrics have not been computed. A dataset designed for one role or population does not automatically generalize to another. Treat screening output as decision support, never an automatic rejection.
