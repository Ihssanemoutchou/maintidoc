"""Tests automatiques du contrôle d'accès (index Qdrant local requis : python scripts/ingest.py && python scripts/indexer.py)."""
import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.recherche.moteur import Moteur
from src.acces.controle import AccesRefuse

CONF = "procedure_confidentielle_compresseurs"


@pytest.fixture(scope="module")
def m():
    return Moteur()


def docs(res):
    return {r["document_id"] for r in res}


def test_confidentiel_invisible_sans_groupe(m):
    """Un technicien pompes ne voit jamais le document confidentiel, même avec une requête qui le vise."""
    for mode in (m.texte, m.visuelle):
        assert CONF not in docs(mode("menu service compresseur code d'accès procédure confidentielle", "tech_pompes", 50))
    assert CONF not in docs(m.texte("menu service compresseur code", "tech_compresseurs", 50))


def test_confidentiel_visible_avec_groupe(m):
    assert CONF in docs(m.texte("menu service compresseurs procédure confidentielle", "expert_confidentiel", 20))


def test_famille_croisee_interdite(m):
    """Un technicien compresseurs ne reçoit aucun document de la famille pompes (aucun de ses groupes)."""
    res = m.texte("seuil température palier pompe HF-200", "tech_compresseurs", 50)
    assert res and all(r["famille"] == "compresseurs" for r in res)


def test_utilisateur_sans_groupe_aucun_resultat(m):
    assert m.texte("température", "invite", 10) == []
    assert m.hybride("voyant orange", "invite", 10) == []


def test_ouverture_image_protegee(m):
    with pytest.raises(AccesRefuse):
        m.ouvrir_image("tech_pompes", CONF, f"images/pages/{CONF}_p1.png")
    assert m.ouvrir_image("expert_confidentiel", CONF, f"images/pages/{CONF}_p1.png").exists()


def test_utilisateur_inconnu_refuse(m):
    with pytest.raises(AccesRefuse):
        m.texte("x", "pirate", 3)


def test_filtre_metadonnees_equipement(m):
    res = m.texte("seuil d'alarme température", "responsable", 20, equipement="HF350-01")
    assert res and all("HF350-01" in r["equipements"] for r in res)


def test_photo_ocr_respecte_acces(m):
    res, _ = m.photo(Path(__file__).resolve().parents[1] / "corpus/images/photo_panneau_hf200_net.jpg", "tech_compresseurs", 10)
    assert all(r["famille"] == "compresseurs" for r in res)
