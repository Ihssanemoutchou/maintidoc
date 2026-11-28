"""API : POST /search ; GET /page (ouverture protégée). Lancer : uvicorn src.recherche.api:app"""
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from ..acces.controle import AccesRefuse
from .moteur import Moteur

app = FastAPI(title="MaintiDoc L2")
_m = None
def m():
    global _m
    _m = _m or Moteur(); return _m


class Requete(BaseModel):
    question: str
    utilisateur: str
    mode: str = "hybride"          # texte | image | hybride
    k: int = 5
    famille: str | None = None
    equipement: str | None = None
    type_document: str | None = None


@app.post("/search")
def search(r: Requete):
    f = dict(famille=r.famille, equipement=r.equipement, type_document=r.type_document)
    try:
        res = (m().texte(r.question, r.utilisateur, r.k, **f) if r.mode == "texte" else
               m().visuelle(r.question, r.utilisateur, r.k, **f) if r.mode == "image" else
               m().hybride(r.question, r.utilisateur, r.k, **f))
    except AccesRefuse as e:
        raise HTTPException(403, str(e))
    return {"resultats": [{k: v for k, v in x.items() if k in ("document_id", "page", "type", "section", "score", "score_rrf", "extrait", "image", "titre", "version")} for x in res]}


@app.get("/page")
def page(utilisateur: str, document_id: str, image: str):
    try:
        return FileResponse(m().ouvrir_image(utilisateur, document_id, image))
    except AccesRefuse as e:
        raise HTTPException(403, str(e))
