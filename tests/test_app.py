import io

import pytest
from app import app
from pypdf import PdfWriter


@pytest.fixture(autouse=True)
def isolate_workflow_credentials(monkeypatch):
    """Never deliver real notifications when the local test suite runs."""
    monkeypatch.delenv("WORKFLOW_URL", raising=False)
    monkeypatch.delenv("WORKFLOW_SECRET", raising=False)


def test_upload_page_is_available():
    response = app.test_client().get("/")
    assert response.status_code == 200
    assert b'Screen a resume' in response.data
    assert b'name="resume"' in response.data


def test_rejects_missing_resume():
    response = app.test_client().post("/screen", data={"requirements": "{}"})
    assert response.status_code == 400
    assert response.json["error"] == "missing_resume"


def test_rejects_image_only_pdf():
    blank_pdf = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.write(blank_pdf)
    response = app.test_client().post("/screen", data={"requirements": "{}", "resume": (io.BytesIO(blank_pdf.getvalue()), "resume.pdf")})
    assert response.status_code == 422
    assert response.json["error"] == "image_only_or_empty_pdf"


def test_screen_returns_result_without_webhook(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "rules")
    monkeypatch.setattr("app.extract_pdf_text", lambda _: "Python Flask developer with five years of experience.")
    response = app.test_client().post("/screen", data={"requirements": '{"required_skills": ["Python"]}', "resume": (io.BytesIO(b"test"), "resume.pdf")})
    assert response.status_code == 200
    assert response.json["screening"]["event"] == "resume.screened"
    assert response.json["workflow"]["status"] == "not_configured"
    assert "zapier" not in response.json


def test_rejects_non_object_requirements():
    response = app.test_client().post("/screen", data={"requirements": "[]", "resume": (io.BytesIO(b"test"), "resume.pdf")})
    assert response.status_code == 400
    assert response.json["error"] == "invalid_requirements"


def test_rejects_non_list_skills():
    response = app.test_client().post("/screen", data={"requirements": '{"required_skills": "Python"}', "resume": (io.BytesIO(b"test"), "resume.pdf")})
    assert response.status_code == 400
    assert response.json["error"] == "invalid_requirements"
