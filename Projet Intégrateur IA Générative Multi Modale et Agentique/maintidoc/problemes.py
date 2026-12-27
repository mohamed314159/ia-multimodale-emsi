"""Problèmes de maintenance (perçus par l'IA ou ajoutés par le technicien) et tickets, sans doublon."""

import json

import numpy as np

from . import bdd, modeles
from .labels import equipements

SEUIL_DOUBLON = 0.80


def _jumeau(texte: str, autres: list[dict]) -> dict | None:
    """Élément de même sens parmi `autres` (même équipement déjà filtré), ou None."""
    if not autres:
        return None
    v = np.array(modeles.vecteurs_texte([texte] + [f"{a['titre']}. {a['description']}" for a in autres]))
    scores = v[1:] @ v[0]
    return autres[int(scores.argmax())] if scores.max() >= SEUIL_DOUBLON else None


def ajouter(origine: str, titre: str, description: str = "", equipement: str = "", sources: list[str] | None = None) -> dict:
    connu = equipements(f"{equipement} {titre} {description}")
    ident = connu[0] if connu and bdd.lire("SELECT 1 FROM equipements WHERE id=%s", connu[0]) else None
    proches = bdd.lire("SELECT * FROM problemes WHERE origine=%s AND equipement_id IS NOT DISTINCT FROM %s", origine, ident)
    if (double := _jumeau(f"{titre}. {description}", proches)):
        return {**_propre(double), "deja_connu": True}
    ligne = bdd.ecrire("INSERT INTO problemes(origine,equipement_id,titre,description,sources) VALUES (%s,%s,%s,%s,%s) RETURNING *",
                       origine, ident, titre[:200], description[:2000], json.dumps(sources or [], ensure_ascii=False))
    return {**_propre(ligne), "deja_connu": False}


def _propre(ligne: dict) -> dict:
    return {**ligne, "cree_le": ligne["cree_le"].isoformat(timespec="minutes")}


def lister() -> list[dict]:
    return [_propre(l) for l in bdd.lire(
        "SELECT p.*, (SELECT max(t.id) FROM tickets t WHERE t.probleme_id=p.id) AS ticket_id FROM problemes p ORDER BY p.id DESC")]


def supprimer(probleme_id: int) -> bool:
    return bdd.ecrire("DELETE FROM problemes WHERE id=%s RETURNING id", probleme_id) is not None


def tickets() -> list[dict]:
    return [_propre(l) for l in bdd.lire("SELECT * FROM tickets ORDER BY id DESC")]


def supprimer_ticket(ticket_id: int) -> bool:
    return bdd.ecrire("DELETE FROM tickets WHERE id=%s RETURNING id", ticket_id) is not None


def ticket_existant(equipement: str, titre: str, description: str) -> dict | None:
    ouverts = bdd.lire("SELECT * FROM tickets WHERE equipement_id=%s AND statut='ouvert' ORDER BY id", equipement)
    return _jumeau(f"{titre}. {description}", ouverts)


def supprimer_doublons() -> list[int]:
    """Parmi les tickets ouverts d'un même équipement, garde le plus ancien de chaque groupe de même sens."""
    retires, gardes = [], {}
    for t in bdd.lire("SELECT * FROM tickets WHERE statut='ouvert' ORDER BY id"):
        if _jumeau(f"{t['titre']}. {t['description']}", gardes.setdefault(t["equipement_id"], [])):
            supprimer_ticket(t["id"])
            retires.append(t["id"])
        else:
            gardes[t["equipement_id"]].append(t)
    return retires
