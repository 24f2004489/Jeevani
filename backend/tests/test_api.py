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
    start = client.post(f"/api/patients/{pid}/calls").json()
    cid = start["call_id"]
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
    patient = client.get(f"/api/patients/{pid}").json()
    assert patient["observations"] == [] and patient["labs"] == []
    assert client.get(f"/api/calls/{cid}/transcript").json() == []


@pytest.mark.parametrize("answers, expected", [
    (["yes"], "open"),
    (["no"], "declined"),
    (["uh", "uh"], "declined"),
    (["uh", "yes"], "open"),
])
def test_consent_requires_explicit_yes_and_discards_declines(client, answers, expected):
    pid = client.post("/api/patients", json={"name": "ConsentCase", "language": "en-IN"}).json()["id"]
    cid = client.post(f"/api/patients/{pid}/calls").json()["call_id"]
    client.post(f"/api/calls/{cid}/turn", data={"text": "yes"})  # greeting, not consent
    result = None
    for answer in answers:
        result = client.post(f"/api/calls/{cid}/turn", data={"text": answer}).json()
    assert result["phase"] == expected
    transcript = client.get(f"/api/calls/{cid}/transcript").json()
    if expected == "declined":
        assert transcript == []
        assert result["done"]
        assert client.get(f"/api/patients/{pid}").json()["observations"] == []
    else:
        assert not result["done"]


def test_offline_doctor_questions_repeat_pending_question_without_saving(client):
    pid = client.post("/api/patients", json={"name": "DoctorQuestion", "language": "en-IN"}).json()["id"]
    cid = client.post(f"/api/patients/{pid}/calls").json()["call_id"]

    def say(text):
        return client.post(f"/api/calls/{cid}/turn", data={"text": text}).json()

    say("yes")
    say("yes")
    first = say("fever")
    pending = first["agent"]["english"]
    for question, expected in (("what disease does he have", "doctor will review"),
                               ("what medicine should I give", "cannot advise")):
        result = say(question)
        assert result["phase"] == "adaptive"
        assert expected in result["agent"]["english"]
        assert pending in result["agent"]["english"]
        assert result["new_observations"] == []

    assert [o["label"] for o in client.get(f"/api/patients/{pid}").json()["observations"]] == ["Fever"]


def test_report_values_are_read_back_before_saving_and_timeline_shows_onset(client):
    pid = client.post("/api/patients", json={"name": "ReportCase", "language": "ml-IN"}).json()["id"]
    start = client.post(f"/api/patients/{pid}/calls").json()
    cid = start["call_id"]

    def say(text):
        return client.post(f"/api/calls/{cid}/turn", data={"text": text}).json()

    assert "നമസ്കാരം" in start["agent"]["text"]
    say("yes")
    say("yes")
    result = say("ഇന്നലെ പനി ഉണ്ടായിരുന്നു. scan report-ൽ spleen size 15 cm ആണ്.")
    assert any(o["hpo"] == "HP:0001945" for o in result["new_observations"])
    assert client.get(f"/api/patients/{pid}").json()["observations"]
    assert all(o["hpo"] != "HP:0001744" for o in client.get(f"/api/patients/{pid}").json()["observations"])

    unclear = 0
    while result["phase"] == "adaptive" and unclear < 8:
        result = say("unintelligible")
        unclear += 1
    assert result["phase"] == "labs"
    result = say("Hb 8.2")
    assert result["phase"] == "readback"
    assert "8.2 g/dL" in result["agent"]["english"] and "spleen size 15 cm" in result["agent"]["english"]
    patient = client.get(f"/api/patients/{pid}").json()
    assert patient["labs"] == []
    assert all(o["hpo"] != "HP:0001744" for o in patient["observations"])

    result = say("അതെ")
    assert result["phase"] == "closed"
    patient = client.get(f"/api/patients/{pid}").json()
    assert patient["labs"][0]["test"] == "Hemoglobin" and patient["labs"][0]["value"] == "8.2"
    assert {o["hpo"] for o in patient["observations"]} >= {"HP:0001945", "HP:0001744", "HP:0001903"}
    fever = next(o for o in patient["observations"] if o["hpo"] == "HP:0001945")
    assert fever["onset"] == "yesterday"
    brief = client.get(f"/api/patients/{pid}/brief").json()
    assert any(item["onset"] == "yesterday" for day in brief["timeline"] for item in day["items"])
    assert "Demo data. Not medical advice." in brief["disclaimer"]
