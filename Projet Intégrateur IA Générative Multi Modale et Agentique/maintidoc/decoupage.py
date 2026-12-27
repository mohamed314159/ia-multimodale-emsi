"""Découpage d'un PDF en morceaux avec leurs métadonnées, écrits en JSONL (une ligne = un morceau).

Stratégie : une page à la fois (pour citer la page exacte), titres gardés comme section,
tableaux entiers dans leur propre morceau, texte coupé à 900 caractères avec 120 de recouvrement.
Une page sans texte passe par l'OCR. Les figures sont extraites en PNG.
"""

import hashlib
import io
import json
import uuid
from pathlib import Path

import pymupdf
from langchain_text_splitters import RecursiveCharacterTextSplitter
from PIL import Image

from . import config, labels, ocr

_decoupeur = RecursiveCharacterTextSplitter(chunk_size=900, chunk_overlap=120, separators=["\n\n", "\n", ". ", " "])
TYPES = {"manuel": "manuel", "procedure": "procédure", "diagnostic": "fiche de pannes", "panneau": "panneau de commande",
         "schema": "schéma", "rapport": "rapport d'intervention", "notice": "manuel", "securite": "consignes de sécurité"}


def type_document(nom: str) -> str:
    plat = labels.sans_accents(nom)
    return next((t for mot, t in TYPES.items() if mot in plat), "document")


def _sections(page) -> tuple[list[tuple[str, str]], list[tuple[float, str]]]:
    """Regroupe le texte sous le dernier titre (police plus grande) ; renvoie aussi la hauteur des titres."""
    lignes = [(max(s["size"] for s in l["spans"]), "".join(s["text"] for s in l["spans"]).strip(), l["bbox"])
              for b in page.get_text("dict")["blocks"] for l in b.get("lines", []) if l["spans"]]
    lignes = [x for x in lignes if x[1]]
    if not lignes:
        return [], []
    corps = sorted(t for t, _, _ in lignes)[len(lignes) // 2]
    zones = [pymupdf.Rect(t.bbox) for t in page.find_tables().tables]
    sections, titres, titre, texte = [], [], "", []
    for taille, ligne, boite in lignes:
        if any(z.contains(pymupdf.Rect(boite).tl) for z in zones):
            continue  # déjà pris avec le tableau
        if taille > corps * 1.15 and len(ligne) < 120:
            if texte:
                sections.append((titre, "\n".join(texte)))
            titre, texte = ligne, []
            titres.append((boite[1], ligne))
        else:
            texte.append(ligne)
    if texte:
        sections.append((titre, "\n".join(texte)))
    return sections, titres


def _tableaux(page):
    for t in page.find_tables().tables:
        lignes = [[(c or "").replace("\n", " ").strip() for c in ligne] for ligne in t.extract()]
        if len(lignes) > 1 and len(lignes[0]) > 1:
            yield t.bbox[1], "\n".join(" | ".join(ligne) for ligne in lignes)


def _figures(doc, page):
    """Images intégrées d'au moins 200 px ; les bandeaux (logos) sont écartés."""
    for ref in {i[0] for i in page.get_images(full=True)}:
        try:
            image = Image.open(io.BytesIO(doc.extract_image(ref)["image"])).convert("RGB")
        except Exception:
            continue
        if min(image.size) >= 200 and max(image.size) / min(image.size) < 4:
            image.thumbnail((1400, 1400))
            yield image


def empreinte(fichier: Path) -> str:
    return hashlib.sha256(fichier.read_bytes()).hexdigest()[:16]


def decouper(pdf: Path, source: Path, famille: str, dossier: Path, version: int = 1) -> list[dict]:
    """Écrit <document>.jsonl et ses images dans `dossier`, et renvoie les morceaux."""
    (dossier / "images").mkdir(parents=True, exist_ok=True)
    commun = {"document": source.name, "pdf": pdf.relative_to(config.DATA).as_posix(), "famille": famille,
              "type_document": type_document(source.stem), "version": version, "empreinte": empreinte(source),
              "acces": "technicien"}
    du_nom = labels.equipements(source.stem)
    morceaux, vus = [], set()

    def ajouter(genre, page, section, texte, etiquettes, **plus):
        if du_nom:
            etiquettes = {**etiquettes, "équipement": du_nom}
        cle = f"{famille}|{source.name}|{page}|{genre}|{plus.get('chemin') or texte}"
        ident = str(uuid.uuid5(uuid.NAMESPACE_URL, cle))
        if ident not in vus:
            vus.add(ident)
            morceaux.append({"id": ident, "genre": genre, **commun, "page": page, "section": section,
                             "equipement": etiquettes.get("équipement", []), "texte": texte, "labels": etiquettes, **plus})

    figures_vues = set()
    with pymupdf.open(pdf) as doc:
        for n, page in enumerate(doc, 1):
            sections, titres = _sections(page)
            for titre, texte in sections:
                for part in _decoupeur.split_text(texte):
                    if len(part) >= 30:
                        ajouter("texte", n, titre, part, labels.labels_texte(f"{titre}\n{part}"))
            for haut, tableau in _tableaux(page):
                section = next((t for y, t in reversed(titres) if y < haut), "")
                for part in _decoupeur.split_text(tableau):
                    ajouter("tableau", n, section, part, labels.labels_texte(part))
            for image in _figures(doc, page):
                nom = hashlib.sha256(image.tobytes()).hexdigest()[:16]
                if nom in figures_vues:
                    continue
                figures_vues.add(nom)
                chemin = dossier / "images" / f"{source.stem[:60]} p{n} {nom[:6]}.png"
                image.save(chemin)
                lu = ocr.lire(image)
                etiquettes, confiance, vecteur = labels.labels_image(image, lu)
                ajouter("image", n, "", lu, etiquettes, chemin=chemin.relative_to(config.DATA).as_posix(),
                        ocr=lu, confiance_clip=confiance, _vecteur=vecteur)
    ecrire(morceaux, dossier / f"{pdf.stem}.jsonl")
    return morceaux


def ecrire(morceaux: list[dict], fichier: Path) -> None:
    fichier.write_text("\n".join(json.dumps({c: v for c, v in m.items() if c[0] != "_"}, ensure_ascii=False) for m in morceaux) + "\n", encoding="utf-8")


def lire(fichier: Path) -> list[dict]:
    return [json.loads(l) for l in fichier.read_text(encoding="utf-8").splitlines() if l.strip()]
