"""Évalue 2 configurations : A = texte seul ; B = texte + images (+ photo) fusionnés par RRF.
Écrit eval/resultats_evaluation.csv et eval/metriques.json (Recall@5, MRR@10).
Usage : python scripts/evaluer_recherche.py [--backend reel|proxy]"""
import argparse, csv, json, os, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
ap = argparse.ArgumentParser(); ap.add_argument("--backend"); a = ap.parse_args()
if a.backend: os.environ["MAINTIDOC_BACKEND"] = a.backend
from src.recherche.moteur import Moteur, pages
from src.recherche.rrf import rrf

m = Moteur()
rows = list(csv.DictReader(open(ROOT / "eval" / "questions_test.csv", encoding="utf-8")))


def attendus(s):
    if s.startswith("aucun"):
        return None
    return [(x.strip().rsplit(" p.", 1)[0], int(x.strip().rsplit(" p.", 1)[1])) for x in s.split(";")]


def config_A(q):
    return m.texte(q["question"], q["utilisateur"], 30)


def config_B(q):
    L = [m.texte(q["question"], q["utilisateur"], 30), m.visuelle(q["question"], q["utilisateur"], 30)]
    if q["photo"]:
        res, _ = m.photo(ROOT / "eval" / q["photo"], q["utilisateur"], 30)
        L.append(res)
    return rrf(L, top=30)


def evalue(att, res, groupes_interdits):
    p = pages(res)
    if att is None:   # cas accès refusé : réussite si rien d'interdit ne remonte
        interdit = [x for x in res[:10] if x["document_id"] in groupes_interdits]
        return dict(rang=0, dans_top5="oui" if not interdit else "non", top5=p[:5], tous=True)
    rang = next((i for i, k in enumerate(p[:10], 1) if k in att), 0)
    top5 = p[:5]
    return dict(rang=rang, dans_top5="oui" if 0 < rang <= 5 else "non", top5=top5, tous=all(k in top5 for k in att))


out, S = [], {"A": [], "B": []}
for q in rows:
    att = attendus(q["elements_attendus"])
    interdits = set()
    if att is None:
        from src.acces.controle import groupes_de, peut_ouvrir
        g = groupes_de(q["utilisateur"], m.users)
        interdits = {d for d, r in m.inv.items() if not peut_ouvrir(g, [x.strip() for x in r["groupe_acces"].split(";")])}
    ra, rb = evalue(att, config_A(q), interdits), evalue(att, config_B(q), interdits)
    fmt = lambda t: " ; ".join(f"{d} p.{p}" for d, p in t)
    out.append(dict(question_id=q["question_id"], type_question=q["type_question"], utilisateur=q["utilisateur"],
                    avec_photo="oui" if q["photo"] else "non", elements_attendus=q["elements_attendus"],
                    A_texte_seul_top5=fmt(ra["top5"]), A_attendu_dans_top5=ra["dans_top5"], A_rang=ra["rang"],
                    B_texte_images_top5=fmt(rb["top5"]), B_attendu_dans_top5=rb["dans_top5"], B_rang=rb["rang"]))
    if att is not None:
        S["A"].append(ra["rang"]); S["B"].append(rb["rang"])
    else:
        S.setdefault("acces_A", []).append(ra["dans_top5"]); S.setdefault("acces_B", []).append(rb["dans_top5"])
met = {c: dict(n=len(S[c]), recall_at_5=round(sum(1 for r in S[c] if 0 < r <= 5) / len(S[c]), 3),
               mrr_at_10=round(sum(1 / r for r in S[c] if 0 < r <= 10) / len(S[c]), 3)) for c in ("A", "B")}
met["acces_aucune_fuite"] = {"A": S["acces_A"], "B": S["acces_B"]}
info = json.load(open(ROOT / "data" / "index_info.json")); met["backend"] = info
# par type
types = {}
for r in out:
    if r["type_question"] == "acces" and r["elements_attendus"].startswith("aucun"): continue
    t = types.setdefault(r["type_question"], {"n": 0, "A": 0, "B": 0})
    t["n"] += 1; t["A"] += r["A_attendu_dans_top5"] == "oui"; t["B"] += r["B_attendu_dans_top5"] == "oui"
met["par_type"] = types
with open(ROOT / "eval" / "resultats_evaluation.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
json.dump(met, open(ROOT / "eval" / "metriques.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(met, indent=1, ensure_ascii=False))
