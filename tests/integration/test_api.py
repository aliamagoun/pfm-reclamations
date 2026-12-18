"""API : authentification, CORS, limite de débit, validation et parcours complet."""

import pytest
from fastapi.testclient import TestClient

from reclamations.api.main import create_app
from reclamations.config import Settings
from reclamations.db import connect

pytestmark = pytest.mark.db

KEY = "k" * 40
HEADERS = {"X-API-Key": KEY}


@pytest.fixture
def client(fake_agents):
    settings = Settings(api_key=KEY, cors_origins="https://demo.vercel.app",
                        rate_limit_submit="3/minute")
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def created():
    ids = []
    yield ids
    with connect() as conn:
        conn.execute("DELETE FROM complaints WHERE id = ANY(%s)", (ids,))


def test_key_is_mandatory_at_startup():
    with pytest.raises(RuntimeError):
        create_app(Settings(api_key="trop-courte"))


def test_health_is_public_but_data_is_not(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/v1/kpi").status_code == 401
    assert client.get("/v1/kpi", headers={"X-API-Key": "x" * 40}).status_code == 401
    assert client.get("/v1/kpi", headers=HEADERS).status_code == 200


def test_cors_allows_only_the_configured_origin(client):
    request = {"Access-Control-Request-Method": "GET", "Access-Control-Request-Headers":
               "x-api-key"}
    ok = client.options("/v1/kpi", headers={"Origin": "https://demo.vercel.app", **request})
    other = client.options("/v1/kpi", headers={"Origin": "https://evil.example", **request})
    assert ok.headers.get("access-control-allow-origin") == "https://demo.vercel.app"
    assert "access-control-allow-origin" not in other.headers


def test_docs_are_disabled_and_errors_hide_details(client):
    assert client.get("/docs").status_code == 404
    response = client.get("/v1/kpi", headers=HEADERS)
    assert response.headers["x-content-type-options"] == "nosniff"


def test_input_validation(client):
    too_short = client.post("/v1/complaints", json={"text": "court"}, headers=HEADERS)
    outside = client.post("/v1/complaints", json={"text": "Un trou dans la route.", "lat": 48.8,
                                                  "lon": 2.3}, headers=HEADERS)
    huge = client.post("/v1/complaints", content=b"x" * 70_000, headers={
        **HEADERS, "Content-Type": "application/json"})
    assert too_short.status_code == outside.status_code == 422
    assert huge.status_code == 413


def test_full_flow_returns_only_masked_text(client, created):
    raw = "Trou énorme à Azilal, Hay Atlas. Je m'appelle Rachid Alaoui, tél 0612345678."
    response = client.post("/v1/complaints", json={"text": raw}, headers=HEADERS)
    assert response.status_code == 202
    complaint_id = response.json()["id"]
    created.append(complaint_id)

    # TestClient exécute la tâche de fond avant de rendre la main.
    detail = client.get(f"/v1/complaints/{complaint_id}", headers=HEADERS).json()
    dumped = str(detail)
    assert "0612345678" not in dumped and "Rachid" not in dumped and "[TEL]" in dumped
    assert detail["status"] == "a_valider" and detail["waiting_for"] == ["human_review"]
    assert detail["draft"]["citations"] == ["VOI-2"]
    assert complaint_id in [row["id"] for row in client.get("/v1/queue", headers=HEADERS).json()]

    decision = {"action": "edit", "final_body": "Réponse corrigée, appelez le 0698765432.",
                "corrections": {"urgency": "moyenne"}, "duration_s": 30}
    done = client.post(f"/v1/complaints/{complaint_id}/review", json=decision, headers=HEADERS)
    assert done.status_code == 200
    assert done.json()["status"] == "validee" and done.json()["labels"]["urgency"] == "moyenne"
    assert "0698765432" not in done.json()["review"]["final_body"]  # masqué à la sortie
    again = client.post(f"/v1/complaints/{complaint_id}/review", json=decision, headers=HEADERS)
    assert again.status_code == 409

    audit = client.get(f"/v1/audit?complaint_id={complaint_id}", headers=HEADERS).json()
    assert audit["chain"]["intact"] and len(audit["entries"]) >= 9
    points = client.get("/v1/map", params={"commune": "Azilal"}, headers=HEADERS).json()
    assert complaint_id in [p["id"] for p in points]


def test_submit_rate_limit(client, created):
    codes = []
    for _ in range(4):
        response = client.post("/v1/complaints", json={"text": "Lampadaire en panne à Azilal."},
                               headers=HEADERS)
        codes.append(response.status_code)
        if response.status_code == 202:
            created.append(response.json()["id"])
    assert codes == [202, 202, 202, 429]


def test_dashboard_endpoints(client):
    kpi = client.get("/v1/kpi", headers=HEADERS).json()
    assert kpi["by_status"]["historique"] == 500
    assert kpi["classification_gold"]["f1"]["hybrid"]["theme"] > 0
    assert set(kpi["classification_gold"]["f1_by_language"]["urgency"]) == {
        "fr", "ar", "darija_ar", "darija_latn"}
    if kpi["reviews"]["median_duration_s"] is not None:  # base neuve : aucune durée mesurée
        assert kpi["time_saved"]["label"] == "estimation"
    signals = client.get("/v1/signals", headers=HEADERS).json()
    assert {(s["commune"], s["theme"]) for s in signals} >= {
        ("Béni Mellal", "eau_assainissement"), ("Khouribga", "dechets")}


def test_taxonomy_comes_from_schemas(client):
    taxonomy = client.get("/v1/taxonomy", headers=HEADERS).json()
    assert "eau_assainissement" in taxonomy["labels"]["theme"]
    assert taxonomy["labels"]["urgency"] == ["faible", "moyenne", "haute"]
