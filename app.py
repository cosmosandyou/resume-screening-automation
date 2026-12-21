"""Resume screening API returning structured results directly."""
from __future__ import annotations

import io
import json
import os
import uuid
from datetime import UTC, datetime
from typing import Any
from urllib.request import Request, urlopen

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from pypdf import PdfReader

from screening import ScreeningError, screen_resume

load_dotenv()
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024


@app.get("/")
def index() -> str:
    return render_template("index.html")


def extract_pdf_text(file_bytes: bytes) -> str:
    """Extract selectable text; image-only PDFs return an actionable error."""
    try:
        reader = PdfReader(io.BytesIO(file_bytes))
        text = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
    except Exception as exc:
        raise ScreeningError("invalid_pdf", "The uploaded file is not a readable PDF.") from exc
    if len(text) < 40:
        raise ScreeningError("image_only_or_empty_pdf", "No selectable resume text was found. Ask for a text-based PDF or run OCR before retrying.")
    return text


@app.post("/screen")
def screen() -> tuple[Any, int]:
    resume = request.files.get("resume")
    requirements_raw = request.form.get("requirements")
    candidate_name = request.form.get("candidate_name", "Unknown candidate").strip()
    if not resume or not resume.filename:
        return jsonify(error="missing_resume", message="Attach a resume PDF as form field 'resume'."), 400
    if not requirements_raw:
        return jsonify(error="missing_requirements", message="Provide JSON requirements."), 400
    if not resume.filename.lower().endswith(".pdf"):
        return jsonify(error="unsupported_file", message="Only PDF resumes are accepted."), 400
    try:
        requirements = json.loads(requirements_raw)
        if not isinstance(requirements, dict):
            raise ValueError("must be an object")
        for field in ("required_skills", "preferred_skills"):
            value = requirements.get(field, [])
            if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
                raise ValueError("skills must be lists of strings")
        result = screen_resume(extract_pdf_text(resume.read()), requirements)
    except (json.JSONDecodeError, ValueError):
        return jsonify(error="invalid_requirements", message="requirements must be a JSON object with skill lists containing strings."), 400
    except ScreeningError as exc:
        return jsonify(error=exc.code, message=str(exc)), 422
    event_id = request.headers.get("Idempotency-Key", "").strip() or str(uuid.uuid4())
    if len(event_id) > 128:
        return jsonify(error="invalid_idempotency_key", message="Idempotency-Key must be at most 128 characters."), 400
    payload = {"event": "resume.screened", "event_id": event_id, "occurred_at": datetime.now(UTC).isoformat(), "candidate_name": candidate_name, "source_filename": resume.filename, **result}
    workflow_url = os.getenv("WORKFLOW_URL")
    workflow_secret = os.getenv("WORKFLOW_SECRET")
    if workflow_url and workflow_secret:
        body = json.dumps({"secret": workflow_secret, "screening": payload}).encode()
        try:
            req = Request(workflow_url, data=body, headers={"Content-Type": "application/json"}, method="POST")
            with urlopen(req, timeout=20) as response:
                result = json.load(response)
            if not result.get("ok"):
                raise ValueError("Workflow did not confirm delivery")
        except Exception:
            return jsonify(error="workflow_delivery_failed", message="Screening succeeded, but spreadsheet or notification delivery failed.", screening=payload), 502
        return jsonify(screening=payload, workflow=result), 200
    return jsonify(screening=payload, workflow={"status": "not_configured"}), 200


@app.get("/health")
def health() -> tuple[Any, int]:
    return jsonify(status="ok", ai_provider=os.getenv("AI_PROVIDER", "rules")), 200


@app.errorhandler(413)
def too_large(_: Any) -> tuple[Any, int]:
    return jsonify(error="file_too_large", message="Maximum upload size is 8 MB."), 413


if __name__ == "__main__":
    app.run(debug=True, port=5000)
