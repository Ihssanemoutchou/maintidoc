"""Recherche multimodale : texte, visuelle, par photo, fusion RRF. L'accès est filtré dans la requête Qdrant."""
from __future__ import annotations
import json, os
from pathlib import Path
from PIL import Image
from qdrant_client import models as qm

from ..acces import controle as AC
from ..ingestion import ocr as OCR
from ..indexation import embeddings as E, qdrant_store as Q
from .rrf import rrf

ROOT = Path(__file__).resolve().parents[2]


class Moteur:
    def __init__(self, backend: str | None = None, qdrant=None):
        info = json.load(open(ROOT / "data" / "index_info.json"))
        self.backend = backend or info["backend"]
        els = [json.loads(l) for l in open(ROOT / "data" / "elements.jsonl", encoding="utf-8")]
        self.enc_t, self.enc_i = E.construire(els, self.backend, ROOT / "data" / f"modeles_{self.backend}")
        self.c = qdrant or Q.client()
        self.users = AC.charger_utilisateurs()
        import csv
        self.inv = {r["document_id"]: r for r in csv.DictReader(open(ROOT / "corpus" / "inventaire.csv", encoding="utf-8"))}

    # -- filtres ---------------------------------------------------------
    def _filtre(self, utilisateur: str, famille=None, equipement=None, type_document=None, types=None):
        extra = []
        if famille: extra.append(qm.FieldCondition(key="famille", match=qm.MatchValue(value=famille)))
        if equipement: extra.append(qm.FieldCondition(key="equipements", match=qm.MatchValue(value=equipement)))
        if type_document: extra.append(qm.FieldCondition(key="type_document", match=qm.MatchValue(value=type_document)))
        if types: extra.append(qm.FieldCondition(key="type", match=qm.MatchAny(any=types)))
        return AC.filtre_acces(AC.groupes_de(utilisateur, self.users), extra)

    def _q(self, col, vec, flt, k, source):
        r = self.c.query_points(col, query=vec.tolist(), query_filter=flt, limit=k, with_payload=True).points
        return [{**p.payload, "score": round(p.score, 4), "source_recherche": source} for p in r]

    # -- recherches ------------------------------------------------------
    def texte(self, q: str, utilisateur: str, k: int = 10, **f):
        return self._q(Q.COL_TEXTE, self.enc_t.encode([q])[0], self._filtre(utilisateur, **f), k, "texte")

    def visuelle(self, q: str, utilisateur: str, k: int = 10, **f):
        return self._q(Q.COL_IMAGES, self.enc_i.encode_textes([q])[0], self._filtre(utilisateur, **f), k, "image")

    def photo(self, image: Image.Image | str, utilisateur: str, k: int = 10, **f):
        """Photo -> (a) vecteur image dans l'index visuel, (b) OCR de la photo -> recherche texte ; fusion RRF."""
        img = Image.open(image).convert("RGB") if isinstance(image, (str, Path)) else image
        txt, _ = OCR.run("tesseract", img)
        tmp = ROOT / "data" / "_requete_photo.png"; img.save(tmp)
        vi = self.enc_i.encode_images([str(tmp)], [txt])[0]
        L_img = self._q(Q.COL_IMAGES, vi, self._filtre(utilisateur, **f), k * 2, "photo")
        L_txt = self._q(Q.COL_TEXTE, self.enc_t.encode([txt])[0], self._filtre(utilisateur, **f), k * 2, "photo_ocr") if len(txt.strip()) > 10 else []
        return rrf([L_img, L_txt], top=k), txt

    def hybride(self, q: str, utilisateur: str, k: int = 10, images: bool = True, **f):
        """Texte seul (images=False) ou texte + images fusionnés par RRF."""
        L = [self.texte(q, utilisateur, k * 2, **f)]
        if images:
            L.append(self.visuelle(q, utilisateur, k * 2, **f))
        return rrf(L, top=k)

    # -- ouverture protégée ---------------------------------------------
    def ouvrir_image(self, utilisateur: str, document_id: str, image_rel: str) -> Path:
        AC.verifier_ouverture(utilisateur, document_id, self.inv, self.users)
        return ROOT / "data" / image_rel


def pages(resultats: list[dict]) -> list[tuple[str, int]]:
    """Classement dédoublonné au niveau (document, page)."""
    vu, out = set(), []
    for r in resultats:
        k = (r["document_id"], r["page"])
        if k not in vu:
            vu.add(k); out.append(k)
    return out
