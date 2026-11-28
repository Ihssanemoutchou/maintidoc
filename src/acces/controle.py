"""Contrôle d'accès : appliqué AVANT la recherche (filtre Qdrant) et à l'ouverture d'une page ou d'une image."""
from __future__ import annotations
from pathlib import Path
import yaml
from qdrant_client import models as qm

ROOT = Path(__file__).resolve().parents[2]


class AccesRefuse(PermissionError):
    pass


def charger_utilisateurs(chemin: Path | None = None) -> dict[str, list[str]]:
    d = yaml.safe_load(open(chemin or ROOT / "config" / "utilisateurs.yaml", encoding="utf-8"))
    return {u: v.get("groupes", []) for u, v in d["utilisateurs"].items()}


def groupes_de(utilisateur: str, users: dict | None = None) -> list[str]:
    users = users or charger_utilisateurs()
    if utilisateur not in users:
        raise AccesRefuse(f"utilisateur inconnu : {utilisateur}")
    return users[utilisateur]


def filtre_acces(groupes: list[str], extra: list | None = None) -> qm.Filter:
    """Condition `must` : au moins un groupe de l'utilisateur dans `groupes_acces`.
    Sans groupe -> filtre impossible (aucun résultat), jamais « pas de filtre »."""
    cond = qm.FieldCondition(key="groupes_acces", match=qm.MatchAny(any=groupes or ["__aucun__"]))
    return qm.Filter(must=[cond] + (extra or []))


def peut_ouvrir(groupes: list[str], groupes_acces_doc: list[str]) -> bool:
    return bool(set(groupes) & set(groupes_acces_doc))


def verifier_ouverture(utilisateur: str, document_id: str, inventaire: dict, users: dict | None = None) -> None:
    g = groupes_de(utilisateur, users)
    row = inventaire.get(document_id)
    if row is None:
        raise AccesRefuse(f"document inconnu : {document_id}")
    docg = [x.strip() for x in row["groupe_acces"].split(";") if x.strip()]
    if not peut_ouvrir(g, docg):
        raise AccesRefuse(f"accès refusé à {document_id} pour {utilisateur}")
