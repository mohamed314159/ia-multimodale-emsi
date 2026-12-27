"""Tests d'intégration automatisés. L'API et le serveur MCP doivent être démarrés.

    uv run pytest -q
Les éléments créés pendant les tests sont supprimés à la fin.
"""

import io
import sys
import time
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from client_api import ClientAPI, ErreurAPI
from maintidoc import approbation, client_mcp, config, conversion, decoupage, labels, recherche, securite


@pytest.fixture(scope="session")
def api():
    return ClientAPI(f"test-{uuid.uuid4().hex[:6]}", "test")


@pytest.fixture
def probleme(api):
    p = api("POST", "/problemes", json={"titre": f"Essai {uuid.uuid4().hex[:8]} capteur déréglé", "equipement": "CB-203"})
    yield p
    for t in api("GET", "/tickets"):
        if t["probleme_id"] == p["id"]:
            api("DELETE", f"/tickets/{t['id']}")
    api("DELETE", f"/problemes/{p['id']}")


# --- Pipeline documentaire ---

def test_formats_convertis_en_pdf(tmp_path):
    for nom in ("a.txt", "a.md"):
        (tmp_path / nom).write_text("# Titre\nContenu <b> & accentué é", encoding="utf-8")
        assert conversion.convertir(tmp_path / nom, tmp_path / "pdf").read_bytes().startswith(b"%PDF")
    assert len(list((tmp_path / "pdf").iterdir())) == 2


def test_metadonnees_de_chaque_morceau():
    fichiers = list(config.DATA.glob(f"*/{config.DECOUPE}/*.jsonl"))
    assert len(fichiers) >= 48
    for f in fichiers:
        for m in decoupage.lire(f):
            assert {"id", "document", "page", "famille", "version", "acces", "labels"} <= m.keys()


def test_deux_familles_indexees(api):
    assert {d["famille"] for d in api("GET", "/documents")["documents"]} >= {"pompes centrifuges", "convoyeurs a bande"}


def test_document_depose_puis_retire_automatiquement(api):
    nom = f"essai {uuid.uuid4().hex[:6]} genere.txt"
    api("POST", "/documents", data={"famille": "pompes centrifuges"}, files={"fichier": (nom, "CODE P99\nEssai automatique de la surveillance du dossier.".encode())})
    fichier = config.DATA / "pompes centrifuges" / config.INITIAL / nom
    def present():
        return nom in [d["nom"] for d in api("GET", "/documents")["documents"]]
    try:
        assert _attendre(present, 60)
    finally:
        fichier.unlink(missing_ok=True)
    assert _attendre(lambda: not present(), 60)


def _attendre(condition, secondes):
    fin = time.time() + secondes
    while time.time() < fin:
        if condition():
            return True
        time.sleep(1)
    return False


# --- Recherche et labels ---

def test_synonymes_fusionnes_mais_pas_les_codes():
    f = labels.regrouper({"composant": {"garniture mécanique": 3, "garniture": 1}, "code panne": {"P01": 2, "P02": 1}})
    assert f == {("composant", "garniture"): "garniture mécanique"}


def test_fusion_rrf():
    a, b, c = ({"id": i} for i in "abc")
    assert [m["id"] for m in recherche.fusionner({"x": [a, b], "y": [b, c]})][0] == "b"


def test_correction_de_label_conservee(api):
    e = api("GET", "/elements", params={"genre": "texte", "document": "PC-103 manuel genere.docx"})[0]
    try:
        api("PUT", f"/elements/{e['id']}/labels", json={"labels": {**e["labels"], "note de maintenance": ["essai"]}})
        relu = next(x for x in api("GET", "/elements", params={"genre": "texte", "document": e["document"]}) if x["id"] == e["id"])
        assert relu["labels"]["note de maintenance"] == ["essai"] and relu["labels_corriges"]
    finally:
        api("PUT", f"/elements/{e['id']}/labels", json={"labels": e["labels"]})


# --- Chat ---

def test_reponse_citee(api):
    r = api.chat("Quelle est la cause probable du code P01 sur la PC-101 ?")
    assert "garniture" in r["reponse"].lower()
    assert any("PC-101" in s["document"] for s in r["sources"])


def test_question_suivante_comprend_le_contexte(api):
    r = api.chat("Quelle est la puissance moteur de la PC-102 ?")
    assert "18,5" in r["reponse"]
    assert "2900" in api.chat("Et sa vitesse ?", r["fil"])["reponse"].replace(" ", "").replace("\u202f", "")


def test_photo_labellisee_et_signalee(api):
    photo = (config.DATA / "convoyeurs a bande" / config.INITIAL / "CB-202 panneau de commande genere.png").read_bytes()
    r = api.chat("Quels codes voit-on sur cette photo ?", photo=("p.png", photo))
    try:
        assert "C11" in r["reponse"] and r["photo"]["labels"] and "Labels posés par CLIP" in r["reponse"]
    finally:
        _retirer_photo(r["photo"])


def _retirer_photo(p):
    from maintidoc import indexation
    (config.DATA / p["chemin"]).unlink(missing_ok=True)
    indexation.supprimer_document(indexation.PHOTOS, p["document"])


def test_fichier_non_image_refuse(api):
    with pytest.raises(ErreurAPI, match="image"):
        api.chat("Analyse", photo=("p.png", b"pas une image"))


# --- MCP, tickets, doublons ---

def test_outils_mcp():
    assert client_mcp.appeler("get_equipment_history", {"equipment_id": "PC-101"})["historique"]
    assert {o.name for o in client_mcp.outils_de_lecture()} == {"get_equipment_history", "get_open_tickets"}


def test_ticket_apres_validation_et_sans_doublon(api, probleme):
    b = api("POST", f"/problemes/{probleme['id']}/ticket", json={})
    assert b["en_attente"] and probleme["id"] not in [t["probleme_id"] for t in api("GET", "/tickets")]
    r = api("POST", f"/brouillons/{b['fil']}/decision", json={"decision": "approuver", "titre": "Titre modifié"})
    assert r["ticket_id"] and next(t for t in api("GET", "/tickets") if t["id"] == r["ticket_id"])["titre"] == "Titre modifié"
    assert api("POST", f"/problemes/{probleme['id']}/ticket", json={})["decision"] == "doublon"
    with pytest.raises(ErreurAPI):
        api("POST", f"/brouillons/{b['fil']}/decision", json={"decision": "approuver"})


def test_brouillon_refuse(api, probleme):
    b = api("POST", f"/problemes/{probleme['id']}/ticket", json={})
    assert api("POST", f"/brouillons/{b['fil']}/decision", json={"decision": "refuser"})["ticket_id"] is None


def test_probleme_en_double_non_ajoute(api, probleme):
    assert api("POST", "/problemes", json={"titre": probleme["titre"], "equipement": "CB-203"})["deja_connu"]


# --- Sécurité ---

def test_session_obligatoire(api):
    assert api.http.get("/tickets").status_code == 401
    assert api.http.post("/sessions", json={"utilisateur": "x"}, headers={"X-Cle-API": "fausse"}).status_code == 401


@pytest.mark.parametrize("chemin", ["../.env", "..%2f.env", "../../.env", "C:/Windows/win.ini"])
def test_fichiers_hors_de_data_refuses(api, chemin):
    with pytest.raises(ErreurAPI):
        api.brut("GET", f"/fichiers/{chemin}")


def test_brouillon_d_un_autre_utilisateur(api, probleme):
    b = api("POST", f"/problemes/{probleme['id']}/ticket", json={})
    with pytest.raises(ErreurAPI, match="autre utilisateur"):
        ClientAPI("intrus", "test")("POST", f"/brouillons/{b['fil']}/decision", json={"decision": "approuver"})


def test_jeton_lie_au_contenu():
    contenu = {"equipement_id": "PC-101", "titre": "a", "description": "b"}
    jeton = approbation.signer(contenu, "t", "cle", "basse", None)
    assert approbation.verifier(jeton, contenu)["utilisateur"] == "t"
    with pytest.raises(PermissionError):
        approbation.verifier(jeton, {**contenu, "titre": "autre"})
    with pytest.raises(PermissionError):
        approbation.verifier(approbation.signer(contenu, "t", "cle", "basse", None, duree=-1), contenu)


def test_creation_directe_par_mcp_refusee():
    avant = client_mcp.appeler("get_open_tickets", {"equipment_id": "PC-101"})["tickets"]
    try:
        client_mcp.appeler("create_ticket", {"equipment_id": "PC-101", "title": "x", "description": "y", "approval_token": "faux"})
    except Exception:
        pass
    assert client_mcp.appeler("get_open_tickets", {"equipment_id": "PC-101"})["tickets"] == avant


def test_donnees_personnelles_masquees():
    assert securite.masquer("a@b.com, 0612345678, 5105-1051-0510-5100") == "[EMAIL], [TELEPHONE], [CARTE]"


# --- Bots (sans réseau) ---

def test_bots_commandes_et_acces(api, monkeypatch):
    from bots.commun import Assistant, autorises, decouper
    monkeypatch.setenv("TELEGRAM_AUTORISES", "12, 34")
    assert autorises("TELEGRAM_AUTORISES") == {"12", "34"} and autorises("INEXISTANT") == set()
    a = Assistant("test")
    assert "PC-101" in a.commande("1", "history", "PC-101")["texte"]
    assert a.commande("1", "approve")["texte"].startswith("Aucun brouillon")
    assert all(len(p) <= 50 for p in decouper("mot " * 100, 50))
