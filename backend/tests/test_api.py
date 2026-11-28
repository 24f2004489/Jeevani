import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health_and_head(client):
    assert client.get("/api/health").json() == {"ok": True}
    assert client.head("/api/health").status_code == 200


def test_config_runs_without_keys(client):
    cfg = client.get("/api/config").json()
    assert cfg["providers"]["sarvam"] is False and cfg["providers"]["llm"] is False
    assert len(cfg["languages"]) == 23
    assert cfg["kb"]["diseases"] > 4000


def test_demo_patients_are_seeded(client):
    names = {p["name"] for p in client.get("/api/patients").json()}
    assert {"Arjun", "Rohan"} <= names


def test_full_check_in_call_without_keys(client):
    pid = client.post("/api/patients", json={"name": "Test", "age": "5 years", "sex": "male",
                                              "language": "hi-IN"}).json()["id"]
    start = client.post(f"/api/patients/{pid}/calls").json()
    cid = start["call_id"]
    assert start["agent"]["text"]

    def say(text):
        r = client.post(f"/api/calls/{cid}/turn", data={"text": text})
        assert r.status_code == 200, r.text
        return r.json()

    assert say("haan")["phase"] == "consent"
    assert say("haan")["phase"] == "open"
    r = say("bukhar aaya aur bahut kamzori hai")
    assert {o["hpo"] for o in r["new_observations"]} >= {"HP:0001945", "HP:0001324"}
    assert r["differential"]["candidates"], "ranking should start after the first symptoms"
    assert r["phase"] == "adaptive" and r["why"]["gain_bits"] > 0

    brief = client.get(f"/api/patients/{pid}/brief").json()
    assert "Fever" in brief["present"]


def test_emergency_ends_call_with_red_flag(client):
    pid = client.post("/api/patients", json={"name": "Flag", "language": "en-IN"}).json()["id"]
    cid = client.post(f"/api/patients/{pid}/calls").json()["call_id"]
    r = client.post(f"/api/calls/{cid}/turn", data={"text": "he is unconscious"}).json()
    assert r["emergency"] and r["done"]
    flags = client.get(f"/api/patients/{pid}").json()["flags"]
    assert flags and flags[0]["kind"] == "emergency"


def test_declined_consent_saves_nothing(client):
    pid = client.post("/api/patients", json={"name": "NoConsent", "language": "en-IN"}).json()["id"]
    cid = client.post(f"/api/patients/{pid}/calls").json()["call_id"]
    client.post(f"/api/calls/{cid}/turn", data={"text": "yes"})
    r = client.post(f"/api/calls/{cid}/turn", data={"text": "no"}).json()
    assert r["done"] and r["phase"] == "declined"
    assert client.get(f"/api/patients/{pid}").json()["observations"] == []
