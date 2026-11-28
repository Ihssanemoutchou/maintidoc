"""OCR : deux moteurs comparables (Tesseract et RapidOCR), même interface."""
from __future__ import annotations
import os, re, time
from pathlib import Path

import numpy as np
from PIL import Image

TESSDATA = os.environ.get("TESSDATA_PREFIX") or str(Path(__file__).resolve().parents[2] / "assets" / "tessdata")


def ocr_tesseract(img: Image.Image, lang: str = "fra") -> str:
    import pytesseract
    if Path(TESSDATA, f"{lang}.traineddata").exists():
        os.environ["TESSDATA_PREFIX"] = TESSDATA
    else:
        lang = "eng"
    return pytesseract.image_to_string(img, lang=lang, config="--psm 6")


_rapid = None


def ocr_rapid(img: Image.Image, lang: str = "fra") -> str:
    global _rapid
    if _rapid is None:
        from rapidocr_onnxruntime import RapidOCR
        _rapid = RapidOCR()
    res, _ = _rapid(np.array(img.convert("RGB")))
    if not res:
        return ""
    # res = [[box, text, score], ...] ; regroupe par lignes (tri vertical puis horizontal)
    items = sorted(res, key=lambda r: (round(r[0][0][1] / 12), r[0][0][0]))
    lines, cur, cy = [], [], None
    for box, txt, _ in items:
        y = box[0][1]
        if cy is None or abs(y - cy) <= 12:
            cur.append(txt); cy = y if cy is None else cy
        else:
            lines.append(" ".join(cur)); cur, cy = [txt], y
    if cur:
        lines.append(" ".join(cur))
    return "\n".join(lines)


ENGINES = {"tesseract": ocr_tesseract, "rapidocr": ocr_rapid}


def run(engine: str, img: Image.Image) -> tuple[str, float]:
    t = time.perf_counter()
    txt = ENGINES[engine](img)
    return txt, time.perf_counter() - t


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.lower()).strip()


def cer(ref: str, hyp: str) -> float:
    """Taux d'erreur caractère (Levenshtein / len(ref)) sur texte normalisé."""
    a, b = norm(ref), norm(hyp)
    if not a:
        return 1.0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1] / len(a)


def wer(ref: str, hyp: str) -> float:
    a, b = norm(ref).split(), norm(hyp).split()
    if not a:
        return 1.0
    prev = list(range(len(b) + 1))
    for i, wa in enumerate(a, 1):
        cur = [i]
        for j, wb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (wa != wb)))
        prev = cur
    return prev[-1] / len(a)


def rappel_mots(ref: str, hyp: str) -> float:
    """Part des mots de référence retrouvés (sac de mots, indépendant de l'ordre de lecture)."""
    from collections import Counter
    a, b = Counter(re.findall(r"\w+", ref.lower())), Counter(re.findall(r"\w+", hyp.lower()))
    tot = sum(a.values())
    return sum(min(n, b[w]) for w, n in a.items()) / tot if tot else 0.0
