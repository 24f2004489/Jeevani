"""Build Jeevani's compact knowledge base from the official HPO release.

Inputs  (download with scripts/fetch_data.sh):
  data/raw/hp.json          Human Phenotype Ontology
  data/raw/phenotype.hpoa   HPO disease annotations (Orphanet + OMIM)
Output:
  backend/app/kb/kb.json.gz

Only the "Phenotypic abnormality" (HP:0000118) branch is kept for ranking.
"""
import gzip
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "backend" / "app" / "kb" / "kb.json.gz"

PHENO_ROOT = "HP:0000118"
FREQ_TERMS = {
    "HP:0040280": 1.0,   # obligate
    "HP:0040281": 0.9,   # very frequent (80-99%)
    "HP:0040282": 0.55,  # frequent (30-79%)
    "HP:0040283": 0.17,  # occasional (5-29%)
    "HP:0040284": 0.03,  # very rare (1-4%)
    "HP:0040285": 0.0,   # excluded
}
DEFAULT_FREQ = 0.5


def curie(url: str) -> str:
    return url.rsplit("/", 1)[-1].replace("_", ":")


def parse_freq(raw: str) -> float:
    raw = raw.strip()
    if not raw:
        return DEFAULT_FREQ
    if raw in FREQ_TERMS:
        return FREQ_TERMS[raw]
    m = re.fullmatch(r"(\d+)/(\d+)", raw)
    if m and int(m.group(2)) > 0:
        return min(1.0, int(m.group(1)) / int(m.group(2)))
    m = re.fullmatch(r"([\d.]+)%", raw)
    if m:
        return min(1.0, float(m.group(1)) / 100)
    return DEFAULT_FREQ


def main() -> None:
    g = json.load(open(RAW / "hp.json", encoding="utf-8"))["graphs"][0]
    labels, lay, syns, parents = {}, {}, {}, defaultdict(list)
    for n in g["nodes"]:
        if not n["id"].startswith("http://purl.obolibrary.org/obo/HP_") or "lbl" not in n:
            continue
        meta = n.get("meta", {})
        if meta.get("deprecated"):
            continue
        tid = curie(n["id"])
        labels[tid] = n["lbl"]
        lay[tid] = [s["val"] for s in meta.get("synonyms", [])
                    if s.get("synonymType", "").endswith("#layperson")]
        syns[tid] = [s["val"] for s in meta.get("synonyms", [])
                     if s.get("pred") in ("hasExactSynonym", "hasRelatedSynonym")
                     and not s.get("synonymType", "").endswith(("#layperson", "#abbreviation", "#obsolete_synonym"))]
    for e in g["edges"]:
        if e["pred"] == "is_a":
            c, p = curie(e["sub"]), curie(e["obj"])
            if c in labels and p in labels:
                parents[c].append(p)

    # keep the phenotypic-abnormality subtree
    children = defaultdict(list)
    for c, ps in parents.items():
        for p in ps:
            children[p].append(c)
    keep, stack = set(), [PHENO_ROOT]
    while stack:
        t = stack.pop()
        if t in keep:
            continue
        keep.add(t)
        stack.extend(children[t])

    ids = sorted(keep)
    idx = {t: i for i, t in enumerate(ids)}

    diseases = {}
    with open(RAW / "phenotype.hpoa", encoding="utf-8") as f:
        version = "unknown"
        for line in f:
            if line.startswith("#version"):
                version = line.split(":", 1)[1].strip()
            if line.startswith("#") or line.startswith("database_id"):
                continue
            cols = line.rstrip("\n").split("\t")
            if len(cols) < 11 or cols[10] != "P" or cols[3] not in idx:
                continue
            did, name, qual, hpo, freq = cols[0], cols[1], cols[2], cols[3], cols[7]
            d = diseases.setdefault(did, {"name": name, "ann": {}, "neg": set()})
            if qual == "NOT":
                d["neg"].add(idx[hpo])
                continue
            fv = parse_freq(freq)
            if fv <= 0:
                d["neg"].add(idx[hpo])
                continue
            d["ann"][idx[hpo]] = max(d["ann"].get(idx[hpo], 0), fv)

    kb = {
        "hpo_version": version,
        "terms": [
            {
                "id": t,
                "l": labels[t],
                "p": [idx[p] for p in parents.get(t, []) if p in idx],
                "lay": lay.get(t, []),
                "s": syns.get(t, [])[:12],
            }
            for t in ids
        ],
        "diseases": [
            {"id": did, "n": d["name"],
             "a": [[k, round(v, 3)] for k, v in sorted(d["ann"].items())],
             "x": sorted(d["neg"])}
            for did, d in sorted(diseases.items()) if d["ann"]
        ],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(OUT, "wt", encoding="utf-8") as f:
        json.dump(kb, f, separators=(",", ":"), ensure_ascii=False)
    n_orpha = sum(1 for d in kb["diseases"] if d["id"].startswith("ORPHA"))
    print(f"terms={len(ids)} diseases={len(kb['diseases'])} (orpha={n_orpha}) "
          f"-> {OUT} ({OUT.stat().st_size/1e6:.1f} MB)", file=sys.stderr)


if __name__ == "__main__":
    main()
