"""Indexation Qdrant : 2 collections (texte, images) + index de payload pour les filtres."""
from __future__ import annotations
import hashlib, json, os
from pathlib import Path
from qdrant_client import QdrantClient, models as qm

ROOT = Path(__file__).resolve().parents[2]
COL_TEXTE, COL_IMAGES = "maintidoc_texte", "maintidoc_images"
CHAMPS = ["groupes_acces", "famille", "equipements", "type_document", "document_id", "version", "type", "page"]


def client(url: str | None = None) -> QdrantClient:
    url = url or os.environ.get("QDRANT_URL")
    if url == ":memory:":
        return QdrantClient(":memory:")
    return QdrantClient(url=url) if url else QdrantClient(path=str(ROOT / "data" / "qdrant"))


def _pid(eid: str) -> int:
    return int(hashlib.md5(eid.encode()).hexdigest()[:15], 16)


def _payload(e: dict) -> dict:
    return {k: v for k, v in e.items() if k != "texte_page"} | {"extrait": (e.get("texte") or "")[:400]}


def recreer(c: QdrantClient, nom: str, dim: int):
    if c.collection_exists(nom):
        c.delete_collection(nom)
    c.create_collection(nom, vectors_config=qm.VectorParams(size=dim, distance=qm.Distance.COSINE))
    for ch in CHAMPS:
        typ = qm.PayloadSchemaType.INTEGER if ch == "page" else qm.PayloadSchemaType.KEYWORD
        c.create_payload_index(nom, ch, typ)


def indexer(c, elements, enc_texte, enc_image, racine_data: Path):
    """Texte : tableau/texte/ocr/figure(légende). Images : page, figure, photo (vecteur de l'image)."""
    te = [e for e in elements if e["type"] in ("texte", "tableau", "ocr", "figure")]
    ie = [e for e in elements if e["type"] in ("page", "figure", "photo")]
    recreer(c, COL_TEXTE, enc_texte.dim)
    recreer(c, COL_IMAGES, enc_image.dim)
    V = enc_texte.encode([e["texte"] for e in te])
    c.upload_points(COL_TEXTE, [qm.PointStruct(id=_pid(e["element_id"]), vector=v.tolist(), payload=_payload(e)) for e, v in zip(te, V)], batch_size=128)
    # légende de l'image : proxy uniquement ; les vrais modèles ignorent `legendes`
    leg = [(e.get("texte_page") or e["texte"]) + " " + e.get("texte_ocr", "") for e in ie]
    W = enc_image.encode_images([str(racine_data / e["image"]) for e in ie], leg)
    c.upload_points(COL_IMAGES, [qm.PointStruct(id=_pid("img_" + e["element_id"]), vector=v.tolist(), payload=_payload(e)) for e, v in zip(ie, W)], batch_size=128)
    return len(te), len(ie)
