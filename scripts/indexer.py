"""Usage : python scripts/indexer.py [--backend reel|proxy]"""
import argparse, json, os, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
ap = argparse.ArgumentParser(); ap.add_argument("--backend")
a = ap.parse_args()
if a.backend: os.environ["MAINTIDOC_BACKEND"] = a.backend
from src.indexation import embeddings as E, qdrant_store as Q
els = [json.loads(l) for l in open(ROOT / "data" / "elements.jsonl", encoding="utf-8")]
t0 = time.perf_counter()
b = E.choisir_backend(); print("backend :", b)
t, i = E.construire(els, b, ROOT / "data" / f"modeles_{b}")
c = Q.client()
n = Q.indexer(c, els, t, i, ROOT / "data")
dt = round(time.perf_counter() - t0, 1)
json.dump({"backend": b, "secondes_indexation": dt, "texte": t.nom, "image": i.nom, "points_texte": n[0], "points_images": n[1]}, open(ROOT / "data" / "index_info.json", "w"))
print("indexé :", n, "|", t.nom, "|", i.nom)
