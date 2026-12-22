# AI Resume Screening Automation

A Flask service that accepts a PDF resume, evaluates it against explicit job criteria, and returns a structured JSON result. It offers a rules-based scorer, a free local Ollama LLM option, and an optional paid OpenAI provider. Google Sheets and email can automate result delivery without Zapier.

The optional Google Apps Script integration in `integrations/google-apps-script.js` appends results to a Google Sheet and sends an email notification. Both local Flask and the hosted API can use the integration when configured. Google quotas apply. Callers can supply an `Idempotency-Key` header and reuse it on retry; the script tracks each row and whether its email was sent. If the script stops after sending an email but before recording that status, a retry can still send a duplicate. The script and API return a delivery error if either operation fails.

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
    P -- ollama, local only --> S[Literal skill matching]
    S --> O[Local LLM score and rationale; validate output]
    P -- openai --> L[LLM screening and output validation]
    R --> F[Structured result]
    O --> F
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

Set `AI_PROVIDER=ollama` to use the free local model (default `qwen3:1.7b`) through Ollama on `127.0.0.1:11434`. The app calculates skill lists using case-insensitive literal text matching, then Ollama produces the score and rationale using the resume, criteria and those lists. Literal matches are not proof of proficiency and can miss synonyms or misunderstand negation. Alternatively, `AI_PROVIDER=openai` and `OPENAI_API_KEY` enable the paid OpenAI provider; that option sends the criteria and up to 18,000 characters of extracted resume text to OpenAI and validates the model's skill lists against the criteria and resume. Both modes validate scores and rationales. Ollama retries once when its output fails validation; it returns an error if both attempts fail. Email extraction and the recommendation threshold are applied locally. Neither path verifies the accuracy of the score or rationale; models can hallucinate, and human review is essential.

In brief, the local page sends a PDF and job criteria to Flask; `pypdf` extracts text, Python identifies literal skill mentions, and Ollama returns a score and explanation. The app validates the output, applies the configured threshold (`70` by default), displays the result and, when configured, sends it to Google Apps Script for the sheet and email notification. This uses a prompt with an existing model: it does not fine-tune the LLM or use retrieval-augmented generation (RAG). The 2022 category classifier is a separate experiment and is not used by `/screen`.

**Deployment status:** the hosted Vercel deployment uses the rules provider. A local Ollama service on your computer cannot be reached by Vercel; to use the local LLM, run Flask on the same computer as Ollama. The local model has been exercised with a synthetic PDF, but has not been evaluated on a labelled hiring dataset. The OpenAI path has mocked tests; a live test returned a quota error. The 2022 and 2026 benchmark metrics below do not measure LLM performance.

## Setup

1. `Copy-Item .env.example .env` (do not overwrite an existing `.env`).
2. `python -m venv .venv; .\.venv\Scripts\Activate.ps1; pip install -r requirements.txt`
3. `flask --app app run --debug`

Open [http://127.0.0.1:5000/](http://127.0.0.1:5000/) to upload a PDF and enter required and preferred skills. The page displays the screening result and delivery status. When Google delivery is configured, a successful submission saves a result to the sheet and sends a notification. Use a synthetic, text-based PDF for testing.

For free local LLM mode, install and start [Ollama](https://ollama.com/download), run `ollama pull qwen3:1.7b`, and set `AI_PROVIDER=ollama` and `OLLAMA_MODEL=qwen3:1.7b` in `.env`. Keep Ollama running while Flask runs. The first request may take longer while the model loads. To use the optional paid OpenAI provider instead, set `AI_PROVIDER=openai` and `OPENAI_API_KEY`; `OPENAI_MODEL` defaults to `gpt-4.1-mini`. Do not commit credentials. Only send resumes to an external provider where the relevant people have appropriate notice and authorization.

Google Sheets/email delivery also requires `WORKFLOW_URL` and `WORKFLOW_SECRET` in the environment where Flask runs. Set both in the ignored local `.env` to connect local screening to your Google Apps Script workflow. The hosted deployment has separate settings; a fresh local `.env` does not automatically inherit them. If either value is absent, the response reports `workflow.status=not_configured`. Configured delivery sends screening results to the external Google workflow even when the LLM runs locally; keep the secret private and never commit `.env`.

### Configure Google Sheets and email

1. Create a Google Sheet with a first tab containing these columns in order: `Event ID`, `Timestamp`, `Candidate`, `Score`, `Recommendation`, `Matched skills`, `Flags`, `Email status`. The script uses the first tab.
2. Create an Apps Script project, copy in [`integrations/google-apps-script.js`](integrations/google-apps-script.js), and set its script properties: `SPREADSHEET_ID`, `NOTIFY_EMAIL`, and a strong, private `WORKFLOW_SECRET`.
3. Deploy the script as a web app that executes as the script owner, with access appropriate for the API caller. Authorize the requested Sheets and email permissions. Protect the endpoint with the shared secret and do not put credentials in the repository.
4. Put the web app URL in `WORKFLOW_URL` and the matching secret in `WORKFLOW_SECRET` in the local `.env`. For a hosted deployment, configure those same values separately in the host's environment settings. Restart the local app after changing `.env`.
5. Submit a synthetic PDF to `/screen`. A successful configured response includes `workflow: {"ok": true}`; check the sheet row and notification as well. A delivery failure returns HTTP 502 and includes the screening result. Reuse an `Idempotency-Key` on retry to reduce duplicate rows and notifications.

The email only says that a screening result is available in the spreadsheet; it does not include the resume or score. The sheet stores the fields listed above, rather than the full resume.

Alternatively, call the API in PowerShell:

```powershell
'{"required_skills":["Python","Flask"],"preferred_skills":["SQL","AWS"]}' | Set-Content -Encoding ascii "$env:TEMP\resume-requirements.json"
curl.exe -X POST http://127.0.0.1:5000/screen -F "resume=@C:\path\resume.pdf" -F "candidate_name=Alex Morgan" -F "requirements=<$env:TEMP\resume-requirements.json"
```

## Failure handling

| Situation | API behavior |
| --- | --- |
| No email in resume | Returns `email: null` and `flags: ["missing_email"]`; it does not silently invent contact data. |
| Image-only or empty PDF | Returns HTTP 422 with `image_only_or_empty_pdf`, asking for OCR or a text PDF. |
| Broken/non-PDF upload | Returns a clear 400/422 error. |
| Malformed requirements | Returns HTTP 400 with `invalid_requirements`. |
| Google workflow fails | Returns HTTP 502 and includes the screening result for recovery. |
| LLM key missing, local model unavailable, or model output invalid | Returns a screening error; the system does not silently fall back to rules. |

## Challenges and future improvements

| Challenge encountered | Current response | Future improvement |
| --- | --- | --- |
| The local model sometimes returned malformed or unsupported skill lists. | Python now builds literal skill lists; Ollama returns a score and rationale, which are validated and retried once if invalid. | Evaluate model outputs against independently reviewed examples and improve evidence attribution and error handling. |
| Literal matching produced false positives for negation and substrings in the synthetic challenge. | Matches are labelled as literal text, and limitations are documented. | Evaluate context-aware matching, negation handling and synonyms against a labelled test set. |
| Image-only PDFs have no selectable resume text. | The API returns an actionable error. | Add an optional OCR step and evaluate extraction quality across layouts. |
| Local tests could use configured workflow credentials and send a notification. | API tests clear the workflow settings so routine test runs do not deliver live results. | Expand isolated integration tests for retries, partial failures and delivery status. |
| Local Ollama is unavailable to the hosted Vercel deployment. | Local and hosted providers are configured separately; the hosted API uses rules. | Explore a suitable hosted model only if its cost, privacy and operational requirements are acceptable. |

Before use in real hiring, evaluate against consented, independently reviewed resume–job pairs; assess accuracy, subgroup outcomes where lawful, privacy, access and retention; and keep a human reviewer responsible for decisions. See the [validation protocol](reports/screening-validation.md#validating-job-fit-decisions).

## Testing and evaluation

Run `python -m pytest -q`. Tests cover the rules baseline, request validation, and mocked LLM response validation; API tests isolate workflow credentials so the suite does not send real notifications. A synthetic PDF was also processed through local Ollama and delivered to Google Sheets and email through the configured workflow. These checks do not establish live model reliability or screening accuracy.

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
