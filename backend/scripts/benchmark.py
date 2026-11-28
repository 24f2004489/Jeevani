"""Benchmark Jeevani's ranker on real published patients (GA4GH phenopacket-store).

Each phenopacket is a real case report with HPO phenotypes and a confirmed OMIM diagnosis.
The ranker runs over all OMIM diseases in the HPO annotation release (same model as the app,
which ranks the Orphanet subset in the UI).

Experiments
  1. full      : all observed + excluded phenotypes -> rank of the true disease
  2. interview : start from only 3 present phenotypes (like a first phone call), then let Jeevani ask
                 N adaptive questions; answers come from the real case report (yes if the case has the
                 feature or a more specific one, no if it was explicitly excluded, otherwise "don't know").

Usage: python backend/scripts/benchmark.py path/to/all_phenopackets.zip [n_cases] [n_questions]
"""
from __future__ import annotations

import json
import random
import sys
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import os  # noqa: E402

from app.kb import KB  # noqa: E402

# CLOSED_WORLD=1: the simulated caregiver answers "no" to any feature the case report does not list
CLOSED_WORLD = os.getenv("CLOSED_WORLD") == "1"


def load_cases(zpath: str, kb: KB):
    z = zipfile.ZipFile(zpath)
    cases = []
    for n in z.namelist():
        if not n.endswith(".json"):
            continue
        j = json.loads(z.read(n))
        dis = [d["term"]["id"] for d in j.get("diseases", []) if d.get("term", {}).get("id", "").startswith("OMIM")]
        dis = [d for d in dis if d in kb.disease_index]
        if len(dis) != 1:
            continue
        pres, exc = [], []
        for f in j.get("phenotypicFeatures", []):
            t = kb.lookup(f["type"]["id"])
            if t is None:
                continue
            (exc if f.get("excluded") else pres).append(t)
        if len(pres) >= 3:
            cases.append({"id": n, "dx": dis[0], "present": pres, "excluded": exc})
    return cases


def rank_of(kb: KB, present, absent, dx) -> int:
    ll = kb.loglik(present, absent)
    target = ll[kb.disease_index[dx]]
    return int((ll > target).sum()) + 1


def topk(ranks, k):
    return sum(r <= k for r in ranks) / len(ranks)


def main():
    zpath = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 1000
    nq = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    t0 = time.time()
    kb = KB("OMIM")
    cases = load_cases(zpath, kb)
    random.seed(42)
    sample = random.sample(cases, min(n, len(cases)))
    print(f"KB: {kb.n_diseases} OMIM diseases, HPO {kb.hpo_version}. Usable cases: {len(cases)}; sampled {len(sample)}")

    full, start, after = [], [], []
    asked_total, answered_total = 0, 0
    for i, c in enumerate(sample):
        full.append(rank_of(kb, c["present"], c["excluded"], c["dx"]))
        rng = random.Random(i)
        seed_terms = rng.sample(c["present"], 3)
        pres, absn = list(seed_terms), []
        start.append(rank_of(kb, pres, absn, c["dx"]))
        case_anc = set()
        for p in c["present"]:
            case_anc |= kb.ancestors(p)
        excl = set(c["excluded"])
        asked: set[int] = set()
        for _ in range(nq):
            q = kb.next_question(pres, absn, exclude=asked)
            if not q:
                break
            term = q[0]
            asked.add(term)
            asked_total += 1
            if term in case_anc:
                pres.append(term)
                answered_total += 1
            elif CLOSED_WORLD or term in excl or any(term in kb.ancestors(e) for e in excl):
                absn.append(term)
                answered_total += 1
        after.append(rank_of(kb, pres, absn, c["dx"]))
        if (i + 1) % 200 == 0:
            print(f"  {i+1}/{len(sample)} cases, {time.time()-t0:.0f}s", flush=True)

    res = {
        "cases": len(sample), "diseases": kb.n_diseases, "hpo_version": kb.hpo_version,
        "full_record": {f"top{k}": round(topk(full, k), 3) for k in (1, 3, 10)},
        "first_call_3_symptoms": {f"top{k}": round(topk(start, k), 3) for k in (1, 3, 10)},
        f"after_{nq}_questions": {f"top{k}": round(topk(after, k), 3) for k in (1, 3, 10)},
        "answerable_question_rate": round(answered_total / max(1, asked_total), 3),
        "median_rank": {"full": sorted(full)[len(full) // 2], "start": sorted(start)[len(start) // 2],
                        "after": sorted(after)[len(after) // 2]},
        "seconds": round(time.time() - t0, 1),
    }
    print(json.dumps(res, indent=2))
    res["closed_world"] = CLOSED_WORLD
    out = Path(__file__).resolve().parents[2] / "benchmark" / ("results_closed_world.json" if CLOSED_WORLD else "results.json")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
