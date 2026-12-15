# AI Resume Screening Automation

A Flask service that accepts a PDF resume, evaluates it against explicit job criteria, and returns a structured JSON result. It offers a rules-based scorer and an optional OpenAI LLM scorer; Google Sheets and email automate result delivery without Zapier.

The deployed Google Apps Script integration in `integrations/google-apps-script.js` appends results to a private Google Sheet and sends an email notification. It uses script properties for the sheet, recipient and shared secret, and Vercel environment variables for the endpoint and matching secret. Google quotas apply. Callers can supply an `Idempotency-Key` header and reuse it on retry; the script tracks each row and whether its email was sent. If the script stops after sending an email but before recording that status, a retry can still send a duplicate. The script and API return a delivery error if either operation fails.

The project includes reproducible, privacy-preserving EDA on the public 2022 Resume Dataset. Read the [full EDA report](reports/2022-resume-dataset-report.md) for real charts, findings, data limitations, and the system architecture.

A refreshable Power BI Desktop report, its aggregate source data, and refresh instructions are in the [dashboard](dashboard/README.md) folder. You can also [view or download the `.pbix` report](https://github.com/cosmosandyou/resume-screening-automation/blob/main/dashboard/Resume_Screening_Analytics.pbix?raw=1) directly from GitHub.

## Live project site

The portfolio site is deployed from this repository with GitHub Pages: <https://cosmosandyou.github.io/resume-screening-automation/>. It presents the workflow, held-out evaluation metrics, and real EDA figures without exposing raw resumes.

## Hosting the API on Vercel

The API is deployed on Vercel at [resume-screening-automation-cosmosandyous-projects.vercel.app](https://resume-screening-automation-cosmosandyous-projects.vercel.app). The service exposes `/health` and `/screen`. Vercel authentication is enabled; the endpoint is a prototype and should be protected before processing real resumes.


## Architecture

```mermaid
flowchart LR
    A[PDF resume and job criteria] --> B[Flask API]
    B --> C{Readable PDF?}
    C -- No --> D[Clear error response]
    C -- Yes --> E[Extract text]
    E --> P{Configured provider}
    P -- rules --> R[Deterministic skill matching]
    P -- openai --> L[LLM screening and output validation]
    R --> F[Structured result]
    L --> F
    F --> G[JSON response to caller]
    F --> H[Google Apps Script]
    H --> I[Google Sheet]
    H --> J[Email notification]
    G --> K[Human review]
```

Google delivery is optional and requires configuration. Missing email is flagged; delivery failures return an error with the screening result.

## What the “AI” does

The default `rules` provider is a transparent baseline: it matches stated required/preferred skills, checks for an experience signal, and assigns a deterministic 0–100 score.

Set `AI_PROVIDER=openai` and `OPENAI_API_KEY` to use the optional LLM provider. It sends the job criteria and up to 18,000 characters of extracted resume text to OpenAI, requests JSON-only scoring and skill matches, and validates the score and skill lists before returning them. Email extraction and the recommendation threshold are applied locally. Invalid model output or an unavailable provider produces an error rather than a fabricated result. Prompt instructions and validation do not guarantee accuracy, privacy, fairness, or resistance to malicious resume text; a human must review the output. The API key and processing may incur charges.

**Deployment status:** the current Vercel deployment uses the default rules provider. The LLM path is implemented and covered by mocked tests but has not been tested against a live OpenAI API or evaluated on a labelled hiring dataset. The 2022 and 2026 benchmark metrics below do not measure LLM performance.

## Setup

1. `Copy-Item .env.example .env` (add `OPENAI_API_KEY` only for the optional LLM provider).
2. `python -m venv .venv; .\.venv\Scripts\Activate.ps1; pip install -r requirements.txt`
3. `flask --app app run --debug`

For LLM mode, set `AI_PROVIDER=openai` and `OPENAI_API_KEY` in `.env`; `OPENAI_MODEL` defaults to `gpt-4.1-mini`. On Vercel, add those values as encrypted environment variables and redeploy. Do not commit credentials. Only send resumes to an external provider where the relevant people have appropriate notice and authorization.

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
| Malformed requirements | Returns HTTP 400 with `invalid_requirements`. |
| Google workflow fails | Returns HTTP 502 and includes the screening result for recovery. |
| LLM key missing or model output invalid | Returns a clear screening error; the system does not silently fall back to rules. |

## Testing and evaluation

Run `python -m pytest -q`. Tests cover the rules baseline, request validation, and mocked LLM response validation. Mocked tests do not establish live model reliability or screening accuracy.

The repository also includes a reproducible held-out role-category benchmark using 2,483 non-empty resumes and 24 public category labels. A TF-IDF plus LinearSVC baseline, evaluated with an 80/20 stratified split (`random_seed=42`), achieved:

| Metric | Held-out result |
| --- | ---: |
| Accuracy | 70.62% |
| Macro precision | 69.91% |
| Macro recall | 66.19% |
| Macro F1 | 65.55% |
| Weighted F1 | 69.12% |

The complete methodology, confusion matrix, and per-category F1 scores are in the [2022 Dataset EDA Report](reports/2022-resume-dataset-report.md). These metrics measure **job-category classification**, not employment outcomes or job-fit recommendations.

The actual rules scorer was also checked on a deliberately small, hand-written synthetic skill-evidence challenge: **8/12 accuracy, 60% precision, 100% recall, and 75% F1**. It produced four false positives, including substring and negation errors. This diagnostic is not a real-world performance estimate or job-fit accuracy. See the [screening validation report](reports/screening-validation.md) for all limitations, reproducibility steps, and a protocol for independent human-labelled evaluation. No real job-fit benchmark has been run.

On a separate **2026 synthetic** resume–job dataset, the rules scorer agreed with listed versus randomly sampled unlisted matches on 83.96% of 5,000 constructed pairs (precision 91.46%, recall 74.92%, F1 82.37%). Unlisted matches are proxy negatives and the labels are skill-overlap-generated, so these results do not establish real-world hiring accuracy or directly compare to the 2022 category-classification benchmark. See the [validation report](reports/screening-validation.md#2026-synthetic-dataset-comparison) for the full sampling method and limitations.

## Example screening result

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

- **Clear integration boundary:** the Flask API owns validation, extraction, and scoring and returns the result to the caller.
- **Auditable output:** the default rules provider returns matched and missing skills, a deterministic score, and explicit flags.
- **Resilient input handling:** the service returns typed errors for missing files, unsupported formats, unreadable PDFs, and image-only PDFs.
- **Responsible evaluation:** the public 2022 dataset supports reproducible exploratory analysis, but not claims of employment-outcome accuracy.
- **Human review:** the recommendation is decision-support output; final workflow disposition remains with an authorized reviewer.
