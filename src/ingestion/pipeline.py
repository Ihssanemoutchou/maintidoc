"""Ingestion : PDF/photos -> éléments (texte, tableaux, figures, pages, OCR) + métadonnées de l'inventaire.

Un « élément » = une unité indexable avec sa provenance (document, page, type, section).
Sortie : data/elements.jsonl et data/images/ (rendus de pages, figures extraites)."""
from __future__ import annotations
import csv, json, re, warnings
from pathlib import Path

import pymupdf
from PIL import Image

from . import ocr as OCR

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[2]
CHUNK_WORDS, OVERLAP_WORDS = 160, 30
RENDER_DPI = 110


def charger_inventaire(corpus: Path) -> dict[str, dict]:
    with open(corpus / "inventaire.csv", encoding="utf-8", newline="") as f:
        return {r["document_id"]: r for r in csv.DictReader(f)}


def groupes(raw: str) -> list[str]:
    return [g.strip() for g in raw.split(";") if g.strip()]


def meta_commune(inv: dict) -> dict:
    return dict(document_id=inv["document_id"], titre=inv["titre"], famille=inv["famille_equipement"],
                equipements=[e for e in inv["equipement_id"].split(";") if e], type_document=inv["type_document"],
                version=inv["version"], langue=inv["langue"], format=inv["format"], fichier=inv["fichier"],
                groupes_acces=groupes(inv["groupe_acces"]))


def decouper(texte: str, mots: int = CHUNK_WORDS, recouvrement: int = OVERLAP_WORDS) -> list[str]:
    """Découpage par paragraphes, regroupés jusqu'à `mots` mots ; chevauchement de `recouvrement` mots."""
    paras = [p.strip() for p in re.split(r"\n\s*\n|\n(?=\d+(?:\.\d+)*\.?\s+[A-ZÉÈ])", texte) if p.strip()]
    chunks, cur = [], []
    for p in paras:
        w = p.split()
        if cur and len(cur) + len(w) > mots:
            chunks.append(" ".join(cur)); cur = cur[-recouvrement:]
        cur += w
        while len(cur) > mots * 1.6:          # paragraphe démesuré : coupe dure
            chunks.append(" ".join(cur[:mots])); cur = cur[mots - recouvrement:]
    if cur and (not chunks or len(cur) > recouvrement):
        chunks.append(" ".join(cur))
    return chunks


def _table_md(tab) -> str:
    rows = tab.extract()
    if not rows:
        return ""
    clean = [[(c or "").replace("\n", " ").strip() for c in r] for r in rows]
    out = ["| " + " | ".join(clean[0]) + " |", "|" + "---|" * len(clean[0])]
    out += ["| " + " | ".join(r) + " |" for r in clean[1:]]
    return "\n".join(out)


def _sections(page) -> list[tuple[str, str]]:
    """[(titre_section, texte)] d'après la taille des polices (titres > 10,5 pt)."""
    blocs = page.get_text("dict")["blocks"]
    cur_t, cur, out = "", [], []
    for b in blocs:
        if b["type"] != 0:
            continue
        txt = "\n".join("".join(s["text"] for s in l["spans"]) for l in b["lines"]).strip()
        taille = max((s["size"] for l in b["lines"] for s in l["spans"]), default=0)
        if not txt:
            continue
        if taille >= 10.8 and len(txt) < 110:
            if cur:
                out.append((cur_t, "\n\n".join(cur)))
            cur_t, cur = txt, []
        else:
            cur.append(txt)
    if cur:
        out.append((cur_t, "\n\n".join(cur)))
    return out


def _legendes(page) -> list[str]:
    return [t.strip() for *_, t, _, _ in page.get_text("blocks") if re.match(r"\s*(Figure|Fig\.)\s*\d", t)]


def _extraire_figures(doc, page, data: Path, did: str, num: int) -> list[str]:
    """Enregistre les images intégrées (hors petites icônes) en PNG ; renvoie les chemins relatifs à `data`."""
    out = []
    for k, img in enumerate(page.get_images(full=True), 1):
        try:
            pix = pymupdf.Pixmap(doc, img[0])
            if pix.width < 150 or pix.height < 100:
                continue
            if pix.colorspace and pix.colorspace.n != 3 or pix.alpha:
                pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
            rel = f"images/figures/{did}_p{num}_fig{k}.png"
            (data / rel).parent.mkdir(parents=True, exist_ok=True)
            pix.save(data / rel); out.append(rel)
        except Exception:
            continue
    return out


def _render(page, dest: Path) -> Path:
    pix = page.get_pixmap(dpi=RENDER_DPI)
    dest.parent.mkdir(parents=True, exist_ok=True)
    pix.save(dest)
    return dest


def ingerer_pdf(pdf: Path, inv: dict, data: Path, moteur_ocr: str = "tesseract") -> list[dict]:
    base = meta_commune(inv)
    doc = pymupdf.open(pdf)
    els: list[dict] = []
    for i, page in enumerate(doc, 1):
        num = 0
        def add(type_, texte, **kw):
            nonlocal num
            num += 1
            els.append({**base, "element_id": f"{inv['document_id']}_p{i}_{type_[:3]}{num}", "page": i,
                        "type": type_, "texte": texte, **kw})
        rel_png = f"images/pages/{inv['document_id']}_p{i}.png"
        _render(page, data / rel_png)
        texte = page.get_text().strip()
        scanne = len(texte) < 40
        if scanne:   # page sans couche texte -> OCR de la page rendue
            pix = page.get_pixmap(dpi=200)
            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            texte, _ = OCR.run(moteur_ocr, img)
            for ch in decouper(texte):
                add("ocr", ch, section="(page scannée)", image=rel_png, ocr_moteur=moteur_ocr)
        else:
            tabs = page.find_tables().tables
            zones = [pymupdf.Rect(t.bbox) for t in tabs]
            for t in tabs:
                md = _table_md(t)
                if md:
                    add("tableau", md, section="tableau", image=rel_png)
            for titre, corps in _sections(page):
                for ch in decouper(corps):
                    if any(ch[:40] in _table_md(t) for t in tabs):   # évite le doublon tableau/texte
                        continue
                    add("texte", ch, section=titre or "(sans titre)")
            figs = _extraire_figures(doc, page, data, inv["document_id"], i)
            for n_leg, leg in enumerate(_legendes(page)):
                fig = figs[n_leg] if n_leg < len(figs) else rel_png   # figure d'origine, sinon la page
                add("figure", leg, section="figure", image=fig, legende=leg, page_image=rel_png)
        # vue « page » pour l'index visuel (légende = titre + sections de la page)
        add("page", f"{inv['titre']} - page {i}", section="page", image=rel_png,
            texte_page=texte[:1500])
    return els


def ingerer_photo(img_path: Path, inv: dict, data: Path, moteur_ocr: str = "tesseract") -> list[dict]:
    base = meta_commune(inv)
    img = Image.open(img_path).convert("RGB")
    dest = data / "images" / "photos" / img_path.name
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest)
    txt, _ = OCR.run(moteur_ocr, img)
    rel = f"images/photos/{img_path.name}"
    els = [{**base, "element_id": f"{inv['document_id']}_photo", "page": 1, "type": "photo", "texte": inv["titre"],
            "section": "photo", "image": rel, "texte_ocr": txt.strip()}]
    if len(txt.strip()) > 15:
        els.append({**base, "element_id": f"{inv['document_id']}_ocr", "page": 1, "type": "ocr", "texte": txt.strip(),
                    "section": "(photo OCR)", "image": rel, "ocr_moteur": moteur_ocr})
    return els


def ingerer_corpus(corpus: Path, data: Path, only: list[str] | None = None, moteur_ocr: str = "tesseract") -> list[dict]:
    inv = charger_inventaire(corpus)
    tous: list[dict] = []
    for did, row in inv.items():
        if only and did not in only:
            continue
        f = corpus / row["fichier"]
        if not f.exists():
            print("MANQUANT", f); continue
        els = ingerer_pdf(f, row, data, moteur_ocr) if f.suffix == ".pdf" else ingerer_photo(f, row, data, moteur_ocr)
        print(f"{did:48s} {len(els):3d} éléments")
        tous += els
    data.mkdir(parents=True, exist_ok=True)
    with open(data / "elements.jsonl", "w", encoding="utf-8") as fh:
        for e in tous:
            fh.write(json.dumps(e, ensure_ascii=False) + "\n")
    return tous
