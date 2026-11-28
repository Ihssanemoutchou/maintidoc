"""Usage : python scripts/ingest.py --corpus corpus/ [--only doc1 doc2] [--ocr tesseract|rapidocr]"""
import argparse, sys, collections
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.ingestion.pipeline import ingerer_corpus

ap = argparse.ArgumentParser()
ap.add_argument("--corpus", default="corpus"); ap.add_argument("--only", nargs="*"); ap.add_argument("--ocr", default="tesseract")
a = ap.parse_args()
els = ingerer_corpus((ROOT / a.corpus) if not Path(a.corpus).is_absolute() else Path(a.corpus), ROOT / "data", a.only, a.ocr)
print("TOTAL", len(els), dict(collections.Counter(e["type"] for e in els)))
