"""Knowledge base + Bayesian differential engine over the HPO graph.

Model (per disease d):
  * Each annotated phenotype t has a frequency f_d(t) in [0,1] (Orphanet/HPO bands).
  * Frequencies propagate up the HPO DAG: f_d(a) = max f_d(t) over annotated descendants t of a.
  * A reported phenotype p is explained by the most specific shared ancestor a:
        s_d(p) = max_{a in anc(p)} f_d(a) * exp(-LAMBDA * (IC(p) - IC(a)))
  * log L(d) = sum_present log(EPS + (1-EPS) s_d(p))
             + sum_absent  log(1 - (1-EPS) * f_d(q) * ABSENT_TRUST)
             - big penalty if a present p is explicitly excluded for d
  * Posterior = softmax(log L) with a uniform prior.

The next question is the askable phenotype with the highest expected information gain
over the current top-K posterior (i.e. the question that best separates the leading candidates).
"""
from __future__ import annotations

import gzip
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from rapidfuzz import fuzz, process

KB_PATH = Path(__file__).parent / "kb" / "kb.json.gz"

EPS = 0.01
LAMBDA = 3.0
ABSENT_TRUST = 0.3
EXCLUDED_PENALTY = -6.0
MIN_ANCESTOR_IC = 0.6
MIN_QUESTION_IC = 2.3


@dataclass
class Ranked:
    disease_id: str
    name: str
    posterior: float
    loglik: float
    matched: list[tuple[str, str, float]]  # (patient term, matched disease term, strength)
    contradicted: list[str]  # absent terms that the disease usually has
    missing: list[tuple[str, float]]  # frequent disease features not yet asked


class KB:
    def __init__(self, source: str = "ORPHA") -> None:
        raw = json.load(gzip.open(KB_PATH, "rt", encoding="utf-8"))
        self.hpo_version = raw["hpo_version"]
        terms = raw["terms"]
        self.term_ids: list[str] = [t["id"] for t in terms]
        self.idx = {t: i for i, t in enumerate(self.term_ids)}
        self.labels = [t["l"] for t in terms]
        self.lay = [t["lay"] for t in terms]
        self.parents = [t["p"] for t in terms]
        self._anc: dict[int, frozenset[int]] = {}
        self.syns = [t["s"] for t in terms]
        n = len(terms)
        self.children: list[list[int]] = [[] for _ in range(n)]
        for c, ps in enumerate(self.parents):
            for p in ps:
                self.children[p].append(c)

        prefixes = ("ORPHA", "OMIM") if source == "ALL" else (source,)
        ds = [d for d in raw["diseases"] if d["id"].startswith(prefixes)]
        self.disease_ids = [d["id"] for d in ds]
        self.disease_names = [d["n"] for d in ds]
        self.disease_index = {d: i for i, d in enumerate(self.disease_ids)}
        nd = len(ds)
        self.n_diseases = nd

        # closure frequency per disease: term -> max freq of annotated descendants
        self.direct: list[dict[int, float]] = []
        closure_cols: dict[int, list[tuple[int, float]]] = {}
        self.excluded: list[set[int]] = []
        for di, d in enumerate(ds):
            direct = {t: f for t, f in d["a"]}
            self.direct.append(direct)
            self.excluded.append(set(d["x"]))
            clo: dict[int, float] = {}
            for t, f in direct.items():
                for a in self.ancestors(t):
                    if clo.get(a, 0.0) < f:
                        clo[a] = f
            for a, f in clo.items():
                closure_cols.setdefault(a, []).append((di, f))
        self.col_idx: dict[int, np.ndarray] = {}
        self.col_w: dict[int, np.ndarray] = {}
        counts = np.zeros(n)
        for a, lst in closure_cols.items():
            arr = np.array(lst)
            self.col_idx[a] = arr[:, 0].astype(np.int32)
            self.col_w[a] = arr[:, 1].astype(np.float32)
            counts[a] = len(lst)
        self.ic = -np.log((counts + 0.5) / (nd + 0.5))

        # askable = has a layperson synonym (plain-language phrasing exists)
        self.askable = np.array([bool(lay) for lay in self.lay])

        # fuzzy search index (labels, synonyms, layperson)
        self._search_strings: list[str] = []
        self._search_terms: list[int] = []
        for i in range(n):
            for s in [self.labels[i], *self.syns[i], *self.lay[i]]:
                self._search_strings.append(s.lower())
                self._search_terms.append(i)

    # ---------- graph helpers ----------
    def ancestors(self, t: int) -> frozenset[int]:
        """All ancestors of term t in the HPO DAG, including t itself (memoised per KB)."""
        cached = self._anc.get(t)
        if cached is not None:
            return cached
        out, stack = set(), [t]
        while stack:
            x = stack.pop()
            if x in out:
                continue
            out.add(x)
            stack.extend(self.parents[x])
        res = frozenset(out)
        self._anc[t] = res
        return res

    def term(self, i: int) -> dict:
        return {"id": self.term_ids[i], "label": self.labels[i],
                "lay": self.lay[i][0] if self.lay[i] else None}

    def lookup(self, hpo_id: str) -> int | None:
        return self.idx.get(hpo_id)

    def search(self, text: str, limit: int = 5, cutoff: float = 70) -> list[tuple[int, float]]:
        text = text.lower().strip()
        if not text:
            return []
        res = process.extract(text, self._search_strings, scorer=fuzz.WRatio,
                              limit=limit * 4, score_cutoff=cutoff)
        seen, out = set(), []
        for _, score, pos in res:
            t = self._search_terms[pos]
            if t not in seen:
                seen.add(t)
                out.append((t, float(score)))
            if len(out) >= limit:
                break
        return out

    # ---------- scoring ----------
    def _present_vector(self, p: int) -> np.ndarray:
        s = np.zeros(self.n_diseases, dtype=np.float32)
        icp = self.ic[p]
        for a in self.ancestors(p):
            if a not in self.col_idx or (a != p and self.ic[a] < MIN_ANCESTOR_IC):
                continue
            factor = math.exp(-LAMBDA * max(0.0, icp - self.ic[a]))
            idx, w = self.col_idx[a], self.col_w[a]
            np.maximum.at(s, idx, w * factor)
        return s

    def _closure_vector(self, q: int) -> np.ndarray:
        f = np.zeros(self.n_diseases, dtype=np.float32)
        if q in self.col_idx:
            f[self.col_idx[q]] = self.col_w[q]
        return f

    def loglik(self, present: list[int], absent: list[int]) -> np.ndarray:
        ll = np.zeros(self.n_diseases, dtype=np.float64)
        for p in present:
            s = self._present_vector(p)
            ll += np.log(EPS + (1 - EPS) * s)
        if present:
            pres = set(present)
            for di, ex in enumerate(self.excluded):
                if ex and (ex & pres):
                    ll[di] += EXCLUDED_PENALTY
        for q in absent:
            f = self._closure_vector(q)
            ll += np.log(1 - (1 - EPS) * f * ABSENT_TRUST)
        return ll

    @staticmethod
    def posterior(ll: np.ndarray) -> np.ndarray:
        x = ll - ll.max()
        p = np.exp(x)
        return p / p.sum()

    def rank(self, present: list[int], absent: list[int], top: int = 10) -> list[Ranked]:
        ll = self.loglik(present, absent)
        post = self.posterior(ll)
        # Keep equal-score candidates in a stable order across NumPy versions/platforms.
        order = np.lexsort((np.asarray(self.disease_ids), -ll))[:top]
        out = []
        absent_set = set(absent)
        for di in order:
            matched = []
            for p in present:
                best, best_a = 0.0, None
                for a in self.ancestors(p):
                    if a not in self.col_idx:
                        continue
                    f = self._closure_vector(a)[di]
                    if f <= 0:
                        continue
                    v = f * math.exp(-LAMBDA * max(0.0, self.ic[p] - self.ic[a]))
                    if v > best:
                        best, best_a = v, a
                if best_a is not None and best > 0.05:
                    matched.append((self.term_ids[p], self.labels[best_a], round(float(best), 2)))
            contradicted = [self.labels[q] for q in absent if self._closure_vector(q)[di] >= 0.5]
            asked = set(present) | absent_set
            missing = sorted(
                ((self.labels[t], f) for t, f in self.direct[di].items()
                 if f >= 0.5 and not any(t in self.ancestors(x) or x in self.ancestors(t) for x in asked)),
                key=lambda x: -x[1])[:5]
            out.append(Ranked(self.disease_ids[di], self.disease_names[di], float(post[di]),
                              float(ll[di]), matched, contradicted, missing))
        return out

    # ---------- active questioning ----------
    def next_question(self, present: list[int], absent: list[int], top_k: int = 20,
                      exclude: set[int] | None = None) -> tuple[int, float, list[str]] | None:
        """Return (term, expected info gain in bits, top candidate names it separates)."""
        ll = self.loglik(present, absent)
        order = np.argsort(-ll)[:top_k]
        pk = np.exp(ll[order] - ll[order].max())
        pk /= pk.sum()
        h0 = -(pk * np.log2(pk + 1e-12)).sum()
        observed = set(present) | set(absent) | (exclude or set())
        blocked: set[int] = set()
        for o in present:
            blocked |= self.ancestors(o)  # asking a parent of something we know is pointless
        cand: set[int] = set()
        for di in order[:8]:
            for t, f in self.direct[di].items():
                if f < 0.15:
                    continue
                # ask about the concrete annotated feature, or its direct parent if only
                # the parent has a plain-language (layperson) phrasing
                for a in (t, *self.parents[t]):
                    if self.askable[a] and self.ic[a] > MIN_QUESTION_IC:
                        cand.add(a)
                        break
        cand -= observed
        cand -= blocked
        cand = {c for c in cand if not any(o in self.ancestors(c) for o in observed)}
        if not cand:
            return None
        best, best_gain = None, -1.0
        for c in cand:
            fq = np.zeros(len(order))
            if c in self.col_idx:
                lookup = dict(zip(self.col_idx[c].tolist(), self.col_w[c].tolist(), strict=True))
                fq = np.array([lookup.get(int(di), 0.0) for di in order])
            p_yes_d = EPS + (1 - EPS) * fq
            p_yes = float((pk * p_yes_d).sum())
            if p_yes <= 1e-6 or p_yes >= 1 - 1e-6:
                continue
            post_y = pk * p_yes_d / p_yes
            post_n = pk * (1 - p_yes_d) / (1 - p_yes)
            h_y = -(post_y * np.log2(post_y + 1e-12)).sum()
            h_n = -(post_n * np.log2(post_n + 1e-12)).sum()
            gain = h0 - (p_yes * h_y + (1 - p_yes) * h_n)
            if gain > best_gain:
                best, best_gain = c, gain
        if best is None:
            return None
        names = [self.disease_names[di] for di in order[:2]]
        return best, float(best_gain), names


_KB: KB | None = None


def get_kb() -> KB:
    global _KB
    if _KB is None:
        _KB = KB("ORPHA")
    return _KB
