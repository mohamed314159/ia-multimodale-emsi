"""Logique commune aux bots Telegram et Discord : autorisations, commandes, découpage des messages."""

import json
import os
import re
from pathlib import Path

from client_api import ClientAPI, ErreurAPI

FILS = Path(__file__).resolve().parent.parent / "data" / "fils_bots.json"
AIDE = """MaintiDoc, assistant de maintenance.
Écrivez votre question, ou envoyez une photo avec une légende.

/ask question : interroger les documents
/analyze : à mettre en légende d'une photo
/problems : problèmes perçus
/history PC-101 : historique d'un équipement
/tickets : tickets ouverts
/create_ticket 3 : brouillon de ticket pour le problème n°3
/approve et /cancel : valider ou refuser le brouillon
/new : nouvelle conversation"""


def autorises(variable: str) -> set[str]:
    """Identifiants séparés par des virgules dans .env ; pour donner l'accès à quelqu'un, ajoutez le sien."""
    return {i.strip() for i in os.getenv(variable, "").split(",") if i.strip()}


def decouper(texte: str, limite: int) -> list[str]:
    parts = []
    while len(texte) > limite:
        coupe = max(texte.rfind("\n", 0, limite), texte.rfind(" ", 0, limite))
        coupe = coupe if coupe > limite // 2 else limite
        parts.append(texte[:coupe].rstrip())
        texte = texte[coupe:].lstrip()
    return [p for p in [*parts, texte] if p]


class Assistant:
    """Une conversation par utilisateur et par canal ; chaque utilisateur a sa propre session d'API."""

    def __init__(self, canal: str):
        self.canal, self.clients, self.brouillons = canal, {}, {}

    def api(self, uid: str) -> ClientAPI:
        return self.clients.setdefault(uid, ClientAPI(f"{self.canal}-{uid}", self.canal))

    def _fil(self, uid: str, nouveau: str | None = None) -> str:
        fils = json.loads(FILS.read_text()) if FILS.exists() else {}
        cle = f"{self.canal}-{uid}"
        if nouveau is not None:
            fils[cle] = nouveau
            FILS.parent.mkdir(exist_ok=True)
            FILS.write_text(json.dumps(fils))
        return fils.get(cle, "")

    def question(self, uid: str, texte: str, photo: tuple[str, bytes] | None = None) -> dict:
        """Renvoie {texte, images, problemes} prêts à être mis en forme par la plateforme."""
        api = self.api(uid)
        r = api.chat(texte or "Que montre cette photo ? Y a-t-il un défaut ?", self._fil(uid), photo)
        self._fil(uid, r["fil"])
        lignes = [r["reponse"]]
        if r["precision_demandee"]:
            lignes.append(f"À préciser : {r['precision_demandee']}")
        if r["incertitudes"]:
            lignes.append("Non confirmé : " + " ; ".join(r["incertitudes"]))
        if r["sources"]:
            lignes.append("Sources :\n" + "\n".join(f"[{s['n']}] {s['document']}, p.{s['page']}" for s in r["sources"]))
        images = [(s["document"], api.brut("GET", f"/fichiers/{s['chemin']}").content) for s in r["images"][:3]]
        return {"texte": "\n\n".join(lignes), "images": images, "problemes": r["problemes"]}

    def _montrer(self, uid: str, b: dict) -> dict:
        if not b["en_attente"]:
            self.brouillons.pop(uid, None)
            return {"texte": b["message"], "brouillon": False}
        self.brouillons[uid] = b
        v = b["brouillon"]
        return {"texte": f"Brouillon pour {b['equipement']} (priorité {v['priorite']})\n\n{v['titre']}\n\n{v['description']}\n\n"
                         "Rien n'est créé avant votre validation.", "brouillon": True}

    def ticket(self, uid: str, probleme_id: int, equipement: str = "") -> dict:
        return self._montrer(uid, self.api(uid)("POST", f"/problemes/{probleme_id}/ticket", json={"equipement": equipement}))

    def decision(self, uid: str, decision: str) -> dict:
        b = self.brouillons.get(uid)
        if not b:
            return {"texte": "Aucun brouillon en attente. Utilisez /create_ticket.", "brouillon": False}
        contenu = b["brouillon"] if decision == "approuver" else {}
        return self._montrer(uid, self.api(uid)("POST", f"/brouillons/{b['fil']}/decision", json={"decision": decision, **contenu}))

    def commande(self, uid: str, nom: str, reste: str = "", photo=None) -> dict:
        """Exécute une commande texte ; toute erreur de l'API devient un message lisible."""
        try:
            if nom in ("start", "help"):
                return {"texte": AIDE}
            if nom == "new":
                self._fil(uid, "")
                return {"texte": "Nouvelle conversation."}
            if nom in ("ask", "analyze"):
                if nom == "analyze" and not photo:
                    return {"texte": "Envoyez une photo avec /analyze en légende."}
                if not reste and not photo:
                    return {"texte": "Exemple : /ask cause du bruit sur la PC-101 ?"}
                return self.question(uid, reste, photo)
            if nom == "problems":
                p = self.api(uid)("GET", "/problemes")[:10]
                return {"texte": "\n".join(f"n°{x['id']} {x['equipement_id'] or '?'} : {x['titre']}" + (f" (ticket n°{x['ticket_id']})" if x["ticket_id"] else "")
                                           for x in p) or "Aucun problème.", "problemes": [x for x in p if not x["ticket_id"]][:5]}
            if nom == "tickets":
                t = [x for x in self.api(uid)("GET", "/tickets") if x["statut"] == "ouvert"][:15]
                return {"texte": "\n".join(f"n°{x['id']} {x['equipement_id']} : {x['titre']} ({x['priorite']})" for x in t) or "Aucun ticket ouvert."}
            if nom == "history":
                if not re.fullmatch(r"(PC|CB)-\d{3}", reste.strip().upper()):
                    return {"texte": "Exemple : /history PC-101"}
                h = self.api(uid)("GET", f"/equipements/{reste.strip().upper()}/historique")
                return {"texte": f"{h['id']} {h['modele']}, {h['zone']}\n" + "\n".join(f"{x['jour']} : {x['intervention']}" for x in h["historique"])}
            if nom == "create_ticket":
                m = re.fullmatch(r"(\d+)(?:\s+(\S+))?", reste.strip())
                return self.ticket(uid, int(m[1]), m[2] or "") if m else {"texte": "Exemple : /create_ticket 3 (numéros avec /problems)"}
            if nom in ("approve", "cancel"):
                return self.decision(uid, "approuver" if nom == "approve" else "refuser")
            return {"texte": "Commande inconnue. /start affiche l'aide."}
        except ErreurAPI as erreur:
            return {"texte": f"Erreur : {erreur}"}
