import pytest

from app.kb import get_kb


@pytest.fixture(scope="module")
def kb():
    return get_kb()


def test_knowledge_base_loads(kb):
    assert kb.n_diseases > 4000
    assert len(kb.term_ids) > 15000
    assert kb.lookup("HP:0001250") is not None  # Seizure


def test_ancestors_include_self_and_root(kb):
    seizure = kb.lookup("HP:0001250")
    anc = kb.ancestors(seizure)
    assert seizure in anc
    assert kb.lookup("HP:0000118") in anc  # Phenotypic abnormality


def test_gaucher_ranks_top_from_its_hallmark_features(kb):
    gaucher = kb.disease_index["ORPHA:77259"]
    top4 = [t for t, _ in sorted(kb.direct[gaucher].items(), key=lambda x: -x[1])[:4]]
    ranked = kb.rank(top4, [], top=3)
    assert "ORPHA:77259" in [r.disease_id for r in ranked]


def test_equal_rank_scores_use_stable_disease_id_order(kb):
    gaucher = kb.disease_index["ORPHA:77259"]
    top4 = [t for t, _ in sorted(kb.direct[gaucher].items(), key=lambda x: -x[1])[:4]]
    ranked = kb.rank(top4, [], top=10)
    top_score = ranked[0].loglik
    tied_ids = [r.disease_id for r in ranked if r.loglik == top_score]
    assert len(tied_ids) > 1
    assert tied_ids == sorted(tied_ids)


def test_absent_answer_lowers_a_disease(kb):
    present = [kb.lookup(h) for h in ("HP:0001744", "HP:0002240", "HP:0001903")]  # spleen, liver, anaemia
    bone_pain = kb.lookup("HP:0002653")
    gaucher = kb.disease_index["ORPHA:77259"]
    with_yes = kb.loglik(present + [bone_pain], [])[gaucher]
    with_no = kb.loglik(present, [bone_pain])[gaucher]
    assert with_yes > with_no


def test_next_question_is_new_and_informative(kb):
    present = [kb.lookup("HP:0003701"), kb.lookup("HP:0002151")]  # proximal weakness, frequent falls
    term, gain, separates = kb.next_question(present, [])
    assert term not in present
    assert gain > 0
    assert len(separates) == 2
    assert kb.askable[term]


def test_search_finds_plain_words(kb):
    labels = [kb.labels[i] for i, _ in kb.search("fever", 3)]
    assert "Fever" in labels
