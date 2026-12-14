# AI Resume Screening Automation

A Flask service that accepts a PDF resume, evaluates it against explicit job criteria, and sends the structured result to a **Zapier Catch Hook**. Zapier can then add a row in Airtable or Sheets, alert a reviewer in Slack, or create an ATS task.

The project includes reproducible, privacy-preserving EDA on the public 2022 Resume Dataset. Read the [full EDA report](reports/2022-resume-dataset-report.md) for real charts, findings, data limitations, and the system architecture.

A refreshable Power BI Desktop report, its aggregate source data, and refresh instructions are in the [dashboard](dashboard/README.md) folder. You can also [view or download the `.pbix` report](https://github.com/cosmosandyou/resume-screening-zapier-automation/blob/main/dashboard/Resume_Screening_Analytics.pbix?raw=1) directly from GitHub.

## Live project site

The portfolio site is deployed from this repository with GitHub Pages: <https://cosmosandyou.github.io/resume-screening-zapier-automation/>. It presents the workflow, held-out evaluation metrics, and real EDA figures without exposing raw resumes.

## Hosting the API on Vercel

Vercel detects the root Flask `app` automatically. `vercel.json` keeps non-runtime project artifacts out of the serverless function bundle. Import this repository into Vercel, set `ZAPIER_WEBHOOK_URL` as an encrypted environment variable, and deploy. Vercel will expose the `/health` and `/screen` endpoints. The repository does not claim a public API URL until an authenticated Vercel deployment is created.


## Architecture

```
Recruiter uploads PDF -> Flask /screen -> PDF text extraction -> screening layer -> Zapier webhook -> downstream Zap actions
                                          -> malformed / image-only / missing email are explicit outcomes
```

## What the “AI” does

The default `rules` provider is a transparent baseline: it matches stated required/preferred skills, checks for an experience signal, assigns a deterministic 0–100 score, and never makes a hiring decision.

Set `AI_PROVIDER=openai` to use an LLM with a constrained JSON-only prompt. The prompt limits the model to job-relevant evidence, forbids protected-trait inference, and returns matched/missing skills plus a short rationale. Recruiters retain final decision authority.

## Setup

1. Create a Zap with **Webhooks by Zapier → Catch Hook**, copy the hook URL, and use it as `ZAPIER_WEBHOOK_URL`.
2. `Copy-Item .env.example .env`, then add your hook URL (and `OPENAI_API_KEY` only for the LLM option).
3. `python -m venv .venv; .\.venv\Scripts\Activate.ps1; pip install -r requirements.txt`
4. `flask --app app run --debug`

Try it in PowerShell:

```powershell
$requirements = '{"required_skills":["Python","Flask"],"preferred_skills":["SQL","AWS"]}'
curl.exe -X POST http://127.0.0.1:5000/screen -F "resume=@C:\path\resume.pdf" -F "candidate_name=Alex Morgan" -F "requirements=$requirements"
```

## Failure handling

| Situation | API behavior |
| --- | --- |
| No email in resume | Returns `email: null` and `flags: ["missing_email"]`; it does not silently invent contact data. |
| Image-only or empty PDF | Returns HTTP 422 with `image_only_or_empty_pdf`, asking for OCR or a text PDF. |
| Broken/non-PDF upload | Returns a clear 400/422 error. |
| Zapier unavailable | Returns HTTP 502 with the screening payload so the caller can retry without losing it. |

## Testing and evaluation

Run `python -m pytest -q`. The test suite verifies the deterministic scoring baseline and missing-email path.

The repository also includes a reproducible held-out role-category benchmark using 2,483 non-empty resumes and 24 public category labels. A TF-IDF plus LinearSVC baseline, evaluated with an 80/20 stratified split (`random_seed=42`), achieved:

| Metric | Held-out result |
| --- | ---: |
| Accuracy | 70.62% |
| Macro precision | 69.91% |
| Macro recall | 66.19% |
| Macro F1 | 65.55% |
| Weighted F1 | 69.12% |

The complete methodology, confusion matrix, and per-category F1 scores are in the [2022 Dataset EDA Report](reports/2022-resume-dataset-report.md). These metrics measure **job-category classification**, not employment outcomes or job-fit recommendations.

To evaluate job-fit recommendations, collect consented, role-specific resume-job pairs with independent human suitability labels. Then measure precision, recall, F1, calibration, false-positive/negative rates, and disparate impact on a held-out set.

## Example webhook payload

```json
{
  "event": "resume.screened",
  "candidate_name": "Alex Morgan",
  "score": 85,
  "recommendation": "interview",
  "matched_required_skills": ["Python", "Flask"],
  "missing_required_skills": [],
  "flags": ["missing_email"]
}
```

## Design principles

- **Clear integration boundary:** the Flask API owns validation, extraction, and scoring; Zapier owns downstream workflow orchestration.
- **Auditable output:** the default rules provider returns matched and missing skills, a deterministic score, and explicit flags.
- **Resilient input handling:** the service returns typed errors for missing files, unsupported formats, unreadable PDFs, image-only PDFs, and webhook delivery failures.
- **Responsible evaluation:** the public 2022 dataset supports reproducible exploratory analysis, but not claims of employment-outcome accuracy.
- **Human review:** the recommendation is decision-support output; final workflow disposition remains with an authorized reviewer.
