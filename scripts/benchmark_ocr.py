"""Benchmark OCR : Tesseract (fra) vs RapidOCR sur les documents scannés et la photo piégée.
Vérité terrain : couche texte des PDF d'origine (avant simulation de scan) ou texte connu de l'autocollant.
Sortie : eval/benchmark_ocr_detail.csv (+ lignes OCR dans eval/benchmark_outils.csv via scripts/benchmark_outils.py)."""
import csv, sys, warnings
from pathlib import Path
warnings.filterwarnings("ignore")
import pymupdf
from PIL import Image
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.ingestion import ocr

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "eval" / "verite_terrain"
CASES = [("proc_joint_hf200_v1", "corpus/documents/famille_1/proc_joint_hf200_v1.pdf"),
         ("proc_filtre_compresseurs_v1", "corpus/documents/famille_2/proc_filtre_compresseurs_v1.pdf")]
rows = []
for doc, rel in CASES:
    ref_pdf = SRC / f"{doc}_src.pdf"
    scan = pymupdf.open(ROOT / rel); ref = pymupdf.open(ref_pdf)
    for p in range(min(len(scan), 2)):   # 2 premières pages de chaque scan
        pix = scan[p].get_pixmap(dpi=200)
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        truth = ref[p].get_text()
        for eng in ocr.ENGINES:
            txt, dt = ocr.run(eng, img)
            rows.append(dict(document=doc, page=p + 1, moteur=eng, cer=round(ocr.cer(truth, txt), 4),
                             wer=round(ocr.wer(truth, txt), 4), rappel_mots=round(ocr.rappel_mots(truth, txt), 4), secondes=round(dt, 2), caracteres=len(txt)))
            print(rows[-1], flush=True)
out = ROOT / "eval" / "benchmark_ocr_detail.csv"
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print("écrit", out)
