import pytest

from app.extract import detect_emergency, ground, interpret_lab, lexicon_extract
from app.kb import get_kb


@pytest.fixture(scope="module")
def kb():
    return get_kb()


@pytest.mark.parametrize("test,value,hpo", [
    ("Hemoglobin", "8.2", "HP:0001903"),
    ("Platelet count", "90000", "HP:0001873"),
    ("platelets", "90", "HP:0001873"),     # read as thousands
    ("CPK", "4500", "HP:0003236"),
    ("Hb", "12.5", None),                  # normal
    ("Sodium", "140", None),               # no rule
])
def test_lab_rules(test, value, hpo):
    assert interpret_lab(test, value) == hpo


@pytest.mark.parametrize("text", ["he is unconscious", "बेहोश हो गया", "ശ്വാസം കിട്ടുന്നില്ല"])
def test_emergency_words_in_several_languages(text):
    assert detect_emergency(text)


def test_no_false_emergency():
    assert not detect_emergency("he had a mild fever yesterday")


@pytest.mark.parametrize("text,kind", [
    ("what disease does he have", "diagnosis"),
    ("what illness is this", "diagnosis"),
    ("what medicine should I give", "treatment"),
    ("which treatment should we use", "treatment"),
])
def test_offline_classifier_recognizes_doctor_questions(kb, text, kind):
    assert lexicon_extract(kb, text, None).question_type == kind


@pytest.mark.parametrize("text,intent", [("haan", "yes"), ("ഇല്ല", "no"), ("नहीं", "no"), ("അതെ", "yes")])
def test_yes_no_in_indian_languages(kb, text, intent):
    assert lexicon_extract(kb, text, None).intent == intent


def test_colloquial_symptoms_and_negation(kb):
    ex = lexicon_extract(kb, "is hafte bukhar aaya, dauraa nahi pada", None)
    found = {s["hpo"]: s["status"] for s in ex.symptoms}
    assert found.get("HP:0001945") == "present"   # bukhar -> Fever


def test_malayalam_english_scan_sentence_and_hb_value_extract_offline(kb):
    mixed = lexicon_extract(kb, "ഇന്നലെ പനി ഉണ്ടായിരുന്നു. scan report-ൽ spleen size 15 cm ആണ്.", None)
    found = {s["hpo"]: s for s in mixed.symptoms}
    assert found["HP:0001945"]["onset"] == "yesterday"
    assert found["HP:0001744"]["quote"] == "spleen size 15 cm"
    hb = lexicon_extract(kb, "Hb 8.2", None)
    assert hb.labs == [{"test": "Hemoglobin", "value": "8.2", "unit": "g/dL"}]
    assert any(s["hpo"] == "HP:0001903" and s["source"] == "lab" for s in hb.symptoms)


def test_grounding_maps_labels_and_ids(kb):
    assert kb.term_ids[ground(kb, "Seizure")[0]] == "HP:0001250"
    assert kb.term_ids[ground(kb, "HP:0002240")[0]] == "HP:0002240"
    assert ground(kb, "") is None
