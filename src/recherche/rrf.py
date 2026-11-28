"""Reciprocal Rank Fusion : score(d) = somme sur les listes de 1 / (k + rang(d)).
La clé de fusion est (document, page) : un passage et l'image de la même page se renforcent (fusion multimodale).
On conserve le meilleur représentant (premier rencontré) de chaque page."""
from __future__ import annotations


def rrf(listes: list[list[dict]], cle=lambda r: (r["document_id"], r["page"]), k: int = 60, top: int = 10) -> list[dict]:
    score: dict = {}
    best: dict = {}
    for liste in listes:
        vus = set()   # dans une même liste, seul le meilleur rang d'une page compte
        rang = 0
        for r in liste:
            c = cle(r)
            if c in vus:
                continue
            vus.add(c); rang += 1
            score[c] = score.get(c, 0.0) + 1.0 / (k + rang)
            best.setdefault(c, r)
    out = []
    for c, s in sorted(score.items(), key=lambda x: -x[1])[:top]:
        out.append({**best[c], "score_rrf": round(s, 5)})
    return out
