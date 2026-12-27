"""API FastAPI de MaintiDoc.

    uv run uvicorn api:app --port 8000        (documentation : http://localhost:8000/docs)

Authentification : la clé X-Cle-API ouvre une session ; le jeton de session accompagne ensuite chaque appel.
"""

import hmac
import io
import logging
import os
import re
import secrets
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image
from pydantic import BaseModel, Field
from qdrant_client import models

from maintidoc import bdd, client_mcp, config, graphe, graphe_ticket, indexation, problemes, securite
from maintidoc.conversion import ACCEPTES
from maintidoc.surveillance import Surveillant

logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(message)s")
logging.getLogger("maintidoc").setLevel(logging.INFO)
journal = logging.getLogger("maintidoc")
surveillant = Surveillant()
TAILLE_MAX = 15 * 1024 * 1024
APPELS_PAR_MINUTE = int(os.getenv("APPELS_PAR_MINUTE", "30"))
_appels: dict[str, list[float]] = {}


@asynccontextmanager
async def vie(app: FastAPI):
    bdd.initialiser()
    indexation.preparer_collections()
    surveillant.demarrer(par_sondage=os.getenv("SURVEILLANCE_SONDAGE") == "1")
    yield
    surveillant.arreter()


app = FastAPI(title="MaintiDoc", version="1.0", lifespan=vie)


# --- Sessions ---

class Connexion(BaseModel):
    utilisateur: str = Field(min_length=1, max_length=80, pattern=r"^[\w .@:-]+$")


@app.post("/sessions")
def ouvrir_session(demande: Connexion, x_cle_api: str = Header()) -> dict:
    cle = os.getenv("API_CLE", "")
    if len(cle) < 32 or not hmac.compare_digest(x_cle_api.encode(), cle.encode()):
        raise HTTPException(401, "Clé d'API invalide")
    jeton = secrets.token_urlsafe(32)
    bdd.ecrire("DELETE FROM sessions WHERE expire_le < now()")
    bdd.ecrire("INSERT INTO sessions VALUES (%s,%s, now() + interval '12 hours')", jeton, demande.utilisateur)
    return {"jeton": jeton, "utilisateur": demande.utilisateur}


def session(authorization: str = Header(default="")) -> str:
    lignes = bdd.lire("SELECT utilisateur FROM sessions WHERE jeton=%s AND expire_le > now()", authorization.removeprefix("Bearer "))
    if not lignes:
        raise HTTPException(401, "Session absente ou expirée")
    return lignes[0]["utilisateur"]


@app.delete("/sessions")
def fermer_session(authorization: str = Header(default=""), utilisateur: str = Depends(session)) -> dict:
    bdd.ecrire("DELETE FROM sessions WHERE jeton=%s", authorization.removeprefix("Bearer "))
    return {"ferme": True}


@app.get("/sante")
def sante() -> dict:
    return {"etat": "ok", "indexation_en_cours": surveillant.etat["en_cours"]}


# --- Chat ---

def _limiter(utilisateur: str) -> None:
    recents = [t for t in _appels.get(utilisateur, []) if t > time.time() - 60]
    if len(recents) >= APPELS_PAR_MINUTE:
        raise HTTPException(429, "Trop de questions, réessayez dans une minute")
    _appels[utilisateur] = recents + [time.time()]


def _lire_envoi(fichier: UploadFile) -> bytes:
    contenu = fichier.file.read(TAILLE_MAX + 1)
    if len(contenu) > TAILLE_MAX:
        raise HTTPException(413, "Fichier de plus de 15 Mo")
    return contenu


@app.post("/chat")
def chat(question: str = Form(min_length=1, max_length=3000), fil: str = Form(default=""), canal: str = Form(default="web", max_length=20),
         photo: UploadFile | None = File(default=None), utilisateur: str = Depends(session)) -> dict:
    _limiter(utilisateur)
    if not re.fullmatch(r"[\w-]{0,64}", fil):
        raise HTTPException(422, "Identifiant de fil invalide")
    chemin = None
    if photo is not None:
        try:
            image = Image.open(io.BytesIO(_lire_envoi(photo))).convert("RGB")
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(415, "La photo n'est pas une image lisible") from None
        image.thumbnail((1600, 1600))
        dossier = config.DATA / indexation.PHOTOS
        dossier.mkdir(parents=True, exist_ok=True)
        chemin = dossier / f"photo {time.strftime('%Y-%m-%d %Hh%M')} {uuid.uuid4().hex[:6]}.jpg"
        image.save(chemin, quality=90)
    fil, debut = fil or uuid.uuid4().hex, time.time()
    try:
        r = graphe.repondre(question, f"{utilisateur}-{fil}", chemin)
    except Exception as erreur:
        journal.exception("Échec du chat")
        raise HTTPException(503, f"Le modèle n'a pas répondu ({type(erreur).__name__}), réessayez") from None
    r["fil"], r["duree_ms"] = fil, int((time.time() - debut) * 1000)
    garde = {c: r[c] for c in ("reponse", "problemes", "bloque")} | {"sources": [s["id"] for s in r["sources"]]}
    bdd.ecrire("INSERT INTO conversations(fil,canal,question,reponse,duree_ms) VALUES (%s,%s,%s,%s,%s)",
               fil, canal, securite.masquer(question), graphe.json.dumps(garde, ensure_ascii=False, default=str), r["duree_ms"])
    return r


# --- Problèmes et tickets ---

class Probleme(BaseModel):
    titre: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=2000)
    equipement: str = Field(default="", max_length=20)


class DemandeTicket(BaseModel):
    equipement: str = Field(default="", max_length=20)


class Decision(BaseModel):
    decision: Literal["approuver", "modifier", "refuser"]
    titre: str = Field(default="", max_length=200)
    description: str = Field(default="", max_length=4000)
    priorite: Literal["", "basse", "moyenne", "haute"] = ""
    commentaire: str = Field(default="", max_length=1000)


@app.get("/equipements")
def equipements(_: str = Depends(session)) -> list[dict]:
    return bdd.lire("SELECT * FROM equipements ORDER BY id")


@app.get("/equipements/{equipement_id}/historique")
def historique(equipement_id: str, _: str = Depends(session)) -> dict:
    """Passe par le serveur MCP, comme l'agent."""
    if not bdd.lire("SELECT 1 FROM equipements WHERE id=%s", equipement_id.upper()):
        raise HTTPException(404, "Équipement inconnu")
    try:
        return client_mcp.appeler("get_equipment_history", {"equipment_id": equipement_id})
    except Exception:
        raise HTTPException(503, "Serveur MCP indisponible") from None


@app.get("/problemes")
def lister_problemes(_: str = Depends(session)) -> list[dict]:
    return problemes.lister()


@app.post("/problemes", status_code=201)
def ajouter_probleme(p: Probleme, _: str = Depends(session)) -> dict:
    return problemes.ajouter("technicien", p.titre, p.description, p.equipement)


@app.delete("/problemes/{probleme_id}")
def supprimer_probleme(probleme_id: int, _: str = Depends(session)) -> dict:
    if not problemes.supprimer(probleme_id):
        raise HTTPException(404, "Problème inconnu")
    return {"supprime": probleme_id}


@app.post("/problemes/{probleme_id}/ticket")
def generer_ticket(probleme_id: int, demande: DemandeTicket, utilisateur: str = Depends(session)) -> dict:
    trouve = bdd.lire("SELECT * FROM problemes WHERE id=%s", probleme_id)
    if not trouve:
        raise HTTPException(404, "Problème inconnu")
    ident = (trouve[0]["equipement_id"] or demande.equipement).strip().upper()
    if not bdd.lire("SELECT 1 FROM equipements WHERE id=%s", ident):
        raise HTTPException(422, "Choisissez l'équipement concerné, par exemple PC-101")
    try:
        return graphe_ticket.demarrer(trouve[0], ident, utilisateur)
    except Exception as erreur:
        journal.exception("Brouillon impossible")
        raise HTTPException(503, f"Brouillon impossible ({type(erreur).__name__}), réessayez") from None


@app.post("/brouillons/{fil}/decision")
def decider(fil: str, d: Decision, utilisateur: str = Depends(session)) -> dict:
    try:
        return graphe_ticket.decider(fil, utilisateur, d.decision, titre=d.titre, description=d.description,
                                     priorite=d.priorite, commentaire=d.commentaire)
    except LookupError as erreur:
        raise HTTPException(404, str(erreur)) from None
    except PermissionError as erreur:
        raise HTTPException(403, str(erreur)) from None
    except Exception as erreur:
        journal.exception("Décision non appliquée")
        raise HTTPException(503, f"Serveur MCP ou modèle indisponible ({type(erreur).__name__})") from None


@app.get("/tickets")
def lister_tickets(_: str = Depends(session)) -> list[dict]:
    return problemes.tickets()


@app.delete("/tickets/{ticket_id}")
def supprimer_ticket(ticket_id: int, _: str = Depends(session)) -> dict:
    if not problemes.supprimer_ticket(ticket_id):
        raise HTTPException(404, "Ticket inconnu")
    return {"supprime": ticket_id}


@app.post("/tickets/doublons")
def nettoyer_doublons(_: str = Depends(session)) -> dict:
    return {"supprimes": problemes.supprimer_doublons()}


# --- Documents et labels ---

@app.get("/documents")
def documents(_: str = Depends(session)) -> dict:
    return {"documents": bdd.lire("SELECT famille,nom,version,morceaux,indexe_le::text FROM documents ORDER BY famille,nom"), **surveillant.etat}


@app.post("/documents", status_code=201)
def deposer_document(famille: str = Form(), fichier: UploadFile = File(), _: str = Depends(session)) -> dict:
    familles = {d.parent.name for d in config.DATA.glob(f"*/{config.INITIAL}")}
    nom = Path((fichier.filename or "").replace("\\", "/")).name
    if famille not in familles:
        raise HTTPException(422, "Famille inconnue")
    if Path(nom).suffix.lower() not in ACCEPTES or nom.startswith("."):
        raise HTTPException(415, f"Formats acceptés : {', '.join(sorted(ACCEPTES))}")
    (config.DATA / famille / config.INITIAL / nom).write_bytes(_lire_envoi(fichier))
    return {"depose": nom, "message": "Indexation automatique lancée"}


@app.get("/elements")
def elements(genre: Literal["image", "texte", "tableau"] = "image", document: str = "", _: str = Depends(session)) -> list[dict]:
    conditions = [models.FieldCondition(key="genre", match=models.MatchValue(value=genre))]
    if document:
        conditions.append(models.FieldCondition(key="document", match=models.MatchValue(value=document)))
    trouves = indexation.tous(filtre=models.Filter(must=conditions))
    return sorted(trouves, key=lambda m: (m["famille"], m["document"], m["page"]))


class Labels(BaseModel):
    labels: dict[str, list[str]]


@app.put("/elements/{element_id}/labels")
def corriger_labels(element_id: uuid.UUID, corps: Labels, _: str = Depends(session)) -> dict:
    try:
        return indexation.corriger(str(element_id), corps.labels)
    except KeyError:
        raise HTTPException(404, "Élément inconnu") from None


@app.get("/labels")
def vocabulaire(_: str = Depends(session)) -> dict:
    return indexation.vocabulaire()


@app.get("/fichiers/{chemin:path}")
def fichier(chemin: str, _: str = Depends(session)) -> FileResponse:
    cible = (config.DATA / chemin).resolve()
    if not cible.is_relative_to(config.DATA.resolve()) or not cible.is_file():
        raise HTTPException(404, "Fichier inconnu")
    return FileResponse(cible)
