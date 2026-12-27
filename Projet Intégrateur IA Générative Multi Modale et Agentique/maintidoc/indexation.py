"""Indexation dans Qdrant et synchronisation automatique avec les dossiers « document initial ».

Deux collections : maintidoc_texte (BGE-M3) et maintidoc_image (CLIP). Chaque point porte ses
métadonnées ; celles de CHAMPS sont indexées pour servir de filtre.
"""

import logging
import threading
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from PIL import Image
from qdrant_client import QdrantClient, models

from . import archivage, bdd, config, decoupage, labels, modeles, ocr
from .conversion import ACCEPTES, convertir, nom_pdf

journal = logging.getLogger("maintidoc")
CHAMPS = ("famille", "equipement", "type_document", "genre", "document", "acces", "labels_plats")
PHOTOS = "photos technicien"
_verrou = threading.RLock()


@lru_cache(maxsize=1)
def client() -> QdrantClient:
    return QdrantClient(url=config.QDRANT_URL, timeout=30)


def preparer_collections() -> None:
    for nom, dim in ((config.COLLECTION_TEXTE, config.DIM_TEXTE), (config.COLLECTION_IMAGE, config.DIM_IMAGE)):
        if not client().collection_exists(nom):
            client().create_collection(nom, vectors_config=models.VectorParams(size=dim, distance=models.Distance.COSINE))
        for champ in CHAMPS:
            client().create_payload_index(nom, champ, field_schema=models.PayloadSchemaType.KEYWORD)


def _filtre(**egal) -> models.Filter:
    return models.Filter(must=[models.FieldCondition(key=c, match=models.MatchValue(value=v)) for c, v in egal.items()])


def supprimer_document(famille: str, nom: str) -> None:
    for collection in (config.COLLECTION_TEXTE, config.COLLECTION_IMAGE):
        client().delete(collection, points_selector=models.FilterSelector(filter=_filtre(famille=famille, document=nom)))


def texte_a_vectoriser(m: dict) -> str:
    """Le contexte (document, section) est ajouté au vecteur, pas au texte cité."""
    tete = f"{Path(m['document']).stem} - {m['section']}".strip(" -")
    return f"{tete}\n{m['texte']}\n{m.get('description', '')}".strip()


def inserer(morceaux: list[dict]) -> None:
    if not morceaux:
        return
    charges = [{**{c: v for c, v in m.items() if c[0] != "_"}, "labels_plats": labels.aplatir(m["labels"])} for m in morceaux]
    vecteurs = modeles.vecteurs_texte([texte_a_vectoriser(m) for m in morceaux])
    client().upsert(config.COLLECTION_TEXTE, [models.PointStruct(id=c["id"], vector=v, payload=c) for c, v in zip(charges, vecteurs)])
    images = [models.PointStruct(id=c["id"], payload=c, vector=m["_vecteur"]) for c, m in zip(charges, morceaux) if "_vecteur" in m]
    if images:
        client().upsert(config.COLLECTION_IMAGE, images)


def _decrire(m: dict) -> None:
    """Description de l'image par le modèle de vision ; sans lui, l'OCR et CLIP suffisent."""
    from .vision import decrire
    try:
        m["description"] = decrire(config.DATA / m["chemin"], m["ocr"])
    except Exception as erreur:
        journal.warning("Vision indisponible pour %s : %s", m["chemin"], type(erreur).__name__)
        m["description"] = ""


def preparer(source: Path, famille: str) -> tuple[list[dict], int]:
    """Conversion, découpage, OCR, labels CLIP et description : tout sauf l'embedding du texte."""
    base = config.DATA / famille
    ancien = bdd.lire("SELECT version FROM documents WHERE famille=%s AND nom=%s", famille, source.name)
    version = ancien[0]["version"] + 1 if ancien else 1
    pdf = convertir(source, base / config.CONVERSION)
    morceaux = decoupage.decouper(pdf, source, famille, base / config.DECOUPE, version)
    corriges = bdd.corrections()
    for m in morceaux:
        if m["genre"] == "image":
            _decrire(m)
        if m["id"] in corriges:
            m["labels"], m["labels_corriges"] = corriges[m["id"]], True
            m["equipement"] = m["labels"].get("équipement", [])
    decoupage.ecrire(morceaux, base / config.DECOUPE / f"{pdf.stem}.jsonl")
    return morceaux, version


def enregistrer(source: Path, famille: str, morceaux: list[dict], version: int) -> None:
    supprimer_document(famille, source.name)
    inserer(morceaux)
    bdd.ecrire("INSERT INTO documents(famille,nom,empreinte,version,morceaux) VALUES (%s,%s,%s,%s,%s) "
               "ON CONFLICT (famille,nom) DO UPDATE SET empreinte=EXCLUDED.empreinte, version=EXCLUDED.version, "
               "morceaux=EXCLUDED.morceaux, indexe_le=now()",
               famille, source.name, decoupage.empreinte(source), version, len(morceaux))


def synchroniser() -> dict[str, list[str]]:
    """Compare les dossiers à la base : indexe le nouveau et le modifié, retire le supprimé."""
    bilan: dict[str, list[str]] = {"indexes": [], "retires": [], "erreurs": []}
    with _verrou:
        preparer_collections()
        connus = {(d["famille"], d["nom"]): d["empreinte"] for d in bdd.lire("SELECT famille,nom,empreinte FROM documents")}
        presents, a_faire, prets = set(), [], []
        for source in sorted(config.DATA.glob(f"*/{config.INITIAL}/*")):
            famille = source.parent.parent.name
            if source.suffix.lower() not in ACCEPTES or source.name.startswith(("~", ".")):
                continue
            presents.add((famille, source.name))
            if connus.get((famille, source.name)) != decoupage.empreinte(source):
                a_faire.append((source, famille))
        # Deux passes : les modèles d'image d'abord, BGE-M3 ensuite, jamais ensemble en mémoire
        if len(a_faire) > 5:
            modeles.liberer("bge", "reranker")
        for source, famille in a_faire:
            try:
                prets.append((source, famille, *preparer(source, famille)))
                journal.info("Préparé : %s (%s morceaux)", source.name, len(prets[-1][2]))
            except Exception as erreur:
                journal.exception("Échec sur %s", source.name)
                bilan["erreurs"].append(f"{source.name} : {erreur}")
        if len(a_faire) > 5:
            ocr.liberer()
            modeles.liberer("clip_image", "clip_texte")
        for pret in prets:
            try:
                enregistrer(*pret)
                bilan["indexes"].append(pret[0].name)
            except Exception as erreur:
                journal.exception("Échec sur %s", pret[0].name)
                bilan["erreurs"].append(f"{pret[0].name} : {erreur}")
        for famille, nom in set(connus) - presents:
            supprimer_document(famille, nom)
            pdf = config.DATA / famille / config.CONVERSION / nom_pdf(Path(nom))
            for f in (pdf, config.DATA / famille / config.DECOUPE / f"{pdf.stem}.jsonl"):
                f.unlink(missing_ok=True)
            bdd.ecrire("DELETE FROM documents WHERE famille=%s AND nom=%s", famille, nom)
            bilan["retires"].append(nom)
        if bilan["indexes"] or bilan["retires"]:
            bilan["labels_fusionnes"] = fusionner_labels()
            archivage.archiver([p[0] for p in prets] + [config.DATA / m["chemin"] for p in prets for m in p[2] if "chemin" in m])
    return bilan


def tous(collection: str = config.COLLECTION_TEXTE, filtre=None) -> list[dict]:
    points, suite = [], None
    while True:
        lot, suite = client().scroll(collection, scroll_filter=filtre, limit=256, offset=suite, with_payload=True)
        points += [p.payload for p in lot]
        if suite is None:
            return points


def poser_labels(m: dict, nouveaux: dict[str, list[str]], corrige: bool) -> None:
    charge = {"labels": nouveaux, "labels_plats": labels.aplatir(nouveaux), "equipement": nouveaux.get("équipement", [])}
    if corrige:
        charge["labels_corriges"] = True
    for collection in [config.COLLECTION_TEXTE] + ([config.COLLECTION_IMAGE] if m["genre"] == "image" else []):
        # overwrite clé par clé : un label retiré doit disparaître
        client().set_payload(collection, payload=charge, points=[m["id"]])


def vocabulaire() -> dict[str, dict[str, int]]:
    comptes: dict = defaultdict(lambda: defaultdict(int))
    for m in tous():
        for cle, valeurs in m["labels"].items():
            for v in valeurs:
                comptes[cle][v] += 1
    return {c: dict(v) for c, v in comptes.items()}


def fusionner_labels() -> list[str]:
    """Passe sur tous les labels et remplace les synonymes par la valeur la plus fréquente."""
    fusion = labels.regrouper({c: v for c, v in vocabulaire().items() if c != "note de maintenance"})
    if fusion:
        for m in tous():
            nouveaux = {c: list(dict.fromkeys(fusion.get((c, v), v) for v in vs)) for c, vs in m["labels"].items()}
            if nouveaux != m["labels"]:
                poser_labels(m, nouveaux, False)
    return [f"{c} : {a} -> {b}" for (c, a), b in fusion.items()]


def corriger(element_id: str, nouveaux: dict[str, list[str]]) -> dict:
    """Correction du technicien : gardée en base, donc réappliquée si le document est réindexé."""
    trouve = client().retrieve(config.COLLECTION_TEXTE, [element_id], with_payload=True)
    if not trouve:
        raise KeyError(element_id)
    propres = {c.strip(): [v.strip() for v in vs if v.strip()] for c, vs in nouveaux.items() if c.strip()}
    propres = {c: vs for c, vs in propres.items() if vs}
    bdd.enregistrer_correction(element_id, propres)
    poser_labels(trouve[0].payload, propres, True)
    return {**trouve[0].payload, "labels": propres, "labels_corriges": True}


def indexer_photo(chemin: Path, description: str, lu: str) -> dict:
    """Photo envoyée dans le chat : labellisée par CLIP, indexée, corrigeable comme les autres."""
    image = Image.open(chemin).convert("RGB")
    etiquettes, confiance, vecteur = labels.labels_image(image, f"{lu}\n{description}")
    m = {"id": str(decoupage.uuid.uuid5(decoupage.uuid.NAMESPACE_URL, chemin.name)), "genre": "image", "document": chemin.name,
         "pdf": "", "famille": PHOTOS, "type_document": "photo du technicien", "version": 1, "empreinte": chemin.stem,
         "acces": "technicien", "page": 1, "section": "", "equipement": etiquettes.get("équipement", []), "texte": lu,
         "ocr": lu, "description": description, "labels": etiquettes, "confiance_clip": confiance, "_vecteur": vecteur,
         "chemin": chemin.relative_to(config.DATA).as_posix()}
    if (deja := bdd.corrections().get(m["id"])):
        m.update(labels=deja, equipement=deja.get("équipement", []), labels_corriges=True)
    inserer([m])
    return {c: v for c, v in m.items() if c[0] != "_"}
