"""Export, grounding and API checks that do not need a live market feed."""

from __future__ import annotations

import io
import zipfile

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.ai.analyst import build_research, unknown_numbers
from app.config import get_settings
from app.exports import build_csv_zip
from app.exports.excel import build_workbook
from app.exports.pdf import build_pdf
from app.services.analysis import run_analysis


def _demo():
    return run_analysis("DEMO", get_settings())


def test_unknown_numbers_are_caught():
    assert unknown_numbers("Margin is 12.5% and revenue is 1,000.", [0.125, 1000.0]) == []
    assert unknown_numbers("A secret margin of 42.5% appeared.", [0.125, 1000.0]) == ["42.5%"]


def test_deterministic_research_has_the_twelve_sections():
    research = build_research(_demo(), "Is this company financially healthy?")
    titles = [section["title"] for section in research["sections"]]
    assert len(titles) == 12
    assert "Valuation Assessment" in titles
    assert research["answer"]
    assert research["mode"] == "deterministic"


def test_excel_forecast_and_dcf_use_formulas():
    workbook = load_workbook(io.BytesIO(build_workbook(_demo())))
    forecast = workbook["Forecast"]
    dcf = workbook["DCF"]
    checks = workbook["Checks"]
    assert str(forecast["C5"].value).startswith("=")
    assert str(forecast["C44"].value).startswith("=")
    assert str(forecast["C33"].value).startswith("=")
    assert str(dcf["C3"].value).startswith("=")
    assert str(dcf["C17"].value).startswith("=")
    assert str(checks["C4"].value).startswith("=")
    assert workbook["Assumptions"]["C3"].font.color.rgb.endswith("0000FF")


def test_pdf_and_csv_exports():
    analysis = _demo()
    pdf = build_pdf(analysis)
    assert pdf.startswith(b"%PDF")
    assert b"DEMO" in pdf or b"Northwind" in pdf
    archive = zipfile.ZipFile(io.BytesIO(build_csv_zip(analysis)))
    names = set(archive.namelist())
    assert {"statements.csv", "ratios.csv", "forecast.csv", "valuation.csv", "sources.csv"} <= names


def test_api_health_demo_login_and_save():
    with TestClient(app()) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        system = client.get("/api/system")
        assert system.json()["credentials"]["openai"] in {True, False}
        login = client.post("/api/auth/login", json={"email": "demo@valora.ai", "password": "ValoraDemo#1"})
        assert login.status_code == 200
        token = login.json()["token"]
        created = client.post("/api/projects", json={"ticker": "DEMO", "name": "Northwind study"}, headers={"Authorization": f"Bearer {token}"})
        assert created.status_code == 200
        project_id = created.json()["project"]["id"]
        listed = client.get("/api/projects", headers={"Authorization": f"Bearer {token}"})
        assert any(item["id"] == project_id for item in listed.json()["projects"])
        denied = client.get(f"/api/projects/{project_id}")
        assert denied.status_code == 403


def app():
    from app.main import app as fastapi_app

    return fastapi_app
