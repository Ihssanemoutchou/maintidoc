"""Produit eval/benchmark_outils.csv : OCR (mesuré) + encodeurs texte-image (mesurés si les modèles sont téléchargeables).
Usage :
  python scripts/benchmark_outils.py                 # OCR + encodeur de remplacement (hors ligne)
  python scripts/benchmark_outils.py --encodeurs     # en plus : OpenCLIP multilingue, ST-CLIP, ViT-B-32 anglais (réseau HF requis)"""
import argparse, csv, json, os, resource, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
ap = argparse.ArgumentParser(); ap.add_argument("--encodeurs", action="store_true"); a = ap.parse_args()
COLS = ["composant", "option", "qualite", "temps", "memoire", "licence", "decision", "statut_mesure"]
rows = []

# -- OCR ------------------------------------------------------------------
det = list(csv.DictReader(open(ROOT / "eval" / "benchmark_ocr_detail.csv", encoding="utf-8")))
LIC = {"tesseract": "Apache 2.0", "rapidocr": "Apache 2.0"}
DEC = {"tesseract": "Retenu (français, accents)", "rapidocr": "Écarté (modèles par défaut non entraînés pour le français)"}
for eng in ("tesseract", "rapidocr"):
    d = [r for r in det if r["moteur"] == eng]
    cer = sum(float(r["cer"]) for r in d) / len(d); rap = sum(float(r["rappel_mots"]) for r in d) / len(d)
    t = sum(float(r["secondes"]) for r in d) / len(d)
    code = ("import sys,resource;sys.path.insert(0,%r);from src.ingestion import ocr;from PIL import Image;import pymupdf;"
            "p=pymupdf.open(%r)[0].get_pixmap(dpi=200);im=Image.frombytes('RGB',(p.width,p.height),p.samples);ocr.run(%r,im);"
            "print(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss//1024)") % (str(ROOT), str(ROOT / "corpus/documents/famille_1/proc_joint_hf200_v1.pdf"), eng)
    mem = subprocess.run([sys.executable, "-W", "ignore", "-c", code], capture_output=True, text=True).stdout.strip().splitlines()[-1]
    rows.append(dict(composant="OCR", option={"tesseract": "Tesseract 5 (fra)", "rapidocr": "RapidOCR (ONNX)"}[eng],
                     qualite=f"{rap*100:.0f} % des mots retrouvés ; CER {cer*100:.0f} % (4 pages scannées)", temps=f"{t:.1f} s/page",
                     memoire=f"{mem} Mo (pic)", licence=LIC[eng], decision=DEC[eng], statut_mesure="mesuré"))

# -- encodeurs texte-image -------------------------------------------------
CAND = [("OpenCLIP xlm-roberta-base-ViT-B-32 (laion5b)", {"MAINTIDOC_CLIP_IMPL": "oc"}, "MIT (à confirmer sur la fiche du modèle)"),
        ("ST clip-ViT-B-32 + multilingual-v1", {"MAINTIDOC_CLIP_IMPL": "st"}, "Apache 2.0 (à confirmer sur la fiche du modèle)"),
        ("OpenCLIP ViT-B-32 laion2b (anglais, notebook du cours)", {"MAINTIDOC_CLIP_IMPL": "oc", "MAINTIDOC_CLIP_MODEL": "ViT-B-32", "MAINTIDOC_CLIP_PRETRAINED": "laion2b_s34b_b79k"}, "MIT (à confirmer sur la fiche du modèle)")]
VIS_Q = ["Q01", "Q02", "Q03", "Q04", "Q05", "Q15", "Q16"]


def mesure(env: dict, backend: str):
    os.environ.update(env); os.environ["MAINTIDOC_BACKEND"] = backend
    from src.indexation import embeddings as E, qdrant_store as Q
    from src.recherche.rrf import rrf
    els = [json.loads(l) for l in open(ROOT / "data" / "elements.jsonl", encoding="utf-8")]
    t0 = time.perf_counter()
    et, ei = E.construire(els, backend, ROOT / "data" / f"modeles_{backend}")
    c = Q.client(":memory:")
    Q.indexer(c, els, et, ei, ROOT / "data")
    dt = time.perf_counter() - t0
    qs = {r["question_id"]: r for r in csv.DictReader(open(ROOT / "eval" / "questions_test.csv", encoding="utf-8"))}
    from qdrant_client import models as qm
    from src.acces.controle import filtre_acces, charger_utilisateurs
    users = charger_utilisateurs(); ok = 0
    for qid in VIS_Q:
        q = qs[qid]; att = {(x.rsplit(" p.", 1)[0].strip(), int(x.rsplit(" p.", 1)[1])) for x in q["elements_attendus"].split(";")}
        v = ei.encode_textes([q["question"]])[0]
        flt = filtre_acces(users[q["utilisateur"]])
        res = c.query_points(Q.COL_IMAGES, query=v.tolist(), query_filter=flt, limit=5).points
        if any((p.payload["document_id"], p.payload["page"]) in att for p in res): ok += 1
    return ok, dt, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024


ok, dt, mem = mesure({}, "proxy")
rows.append(dict(composant="Encodeur texte-image", option="Remplacement hors ligne (légende LSA, pas un vrai modèle visuel)",
                 qualite=f"{ok} éléments visuels attendus retrouvés sur {len(VIS_Q)} (recherche par texte seul)", temps=f"{dt:.0f} s pour le corpus",
                 memoire=f"{mem} Mo (pic)", licence="BSD-3 (scikit-learn)", decision="Validation du pipeline uniquement", statut_mesure="mesuré"))
for nom, env, lic in CAND:
    try:
        if not a.encodeurs: raise RuntimeError("non lancé")
        ok2, dt2, mem2 = mesure(env, "reel")
        rows.append(dict(composant="Encodeur texte-image", option=nom, qualite=f"{ok2} éléments visuels attendus retrouvés sur {len(VIS_Q)}",
                         temps=f"{dt2:.0f} s pour le corpus", memoire=f"{mem2} Mo (pic)", licence=lic, decision="à décider après mesure", statut_mesure="mesuré"))
    except Exception as e:
        rows.append(dict(composant="Encodeur texte-image", option=nom, qualite="à mesurer", temps="à mesurer", memoire="à mesurer", licence=lic,
                         decision="à décider après mesure", statut_mesure="NON MESURÉ : modèles HuggingFace inaccessibles depuis l'environnement de rédaction ; relancer avec --encodeurs"))
with open(ROOT / "eval" / "benchmark_outils.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); w.writerows(rows)
for r in rows: print(r)
