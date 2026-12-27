"""Génère les documents initiaux (docx, md, txt, png, jpg) à partir du catalogue.

    uv run python scripts/generer_donnees.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from docx import Document
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from maintidoc import config
from maintidoc.catalogue import EQUIPEMENTS, FAMILLES

COULEURS = {"rouge": "#d62828", "orange": "#f77f00"}


def police(taille):
    for nom in ("arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(nom, taille)
        except OSError:
            pass
    return ImageFont.load_default(taille)


def manuel(e, dossier):
    d = Document()
    d.add_heading(f"Manuel d'utilisation {e['id']} - {e['modele']}", 0)
    d.add_heading("Présentation", 1)
    d.add_paragraph(f"{FAMILLES[e['famille']]} {e['id']}, modèle {e['modele']}, installé : {e['zone']}. "
                    "Ce document est destiné aux techniciens habilités.")
    d.add_heading("Caractéristiques techniques", 1)
    t = d.add_table(rows=1, cols=2)
    t.rows[0].cells[0].text, t.rows[0].cells[1].text = "Caractéristique", "Valeur"
    for cle, valeur in e["specs"].items():
        c = t.add_row().cells
        c[0].text, c[1].text = cle, valeur
    d.add_heading("Consignes de sécurité", 1)
    d.add_paragraph("Avant toute intervention : arrêter la machine, consigner l'alimentation électrique, "
                    "vérifier l'absence de tension et porter gants, lunettes et chaussures de sécurité.")
    d.add_heading("Mise en service", 1)
    d.add_paragraph("Vérifier les fixations, l'absence d'obstacle et le sens de rotation. Démarrer à vide "
                    "pendant cinq minutes et contrôler le bruit, la température et les voyants.")
    d.save(dossier / f"{e['id']} manuel genere.docx")


def procedure(e, dossier):
    lignes = [f"# Procédure de maintenance préventive {e['id']}", "", "## Outillage",
              "Clé dynamométrique, thermomètre infrarouge, vibromètre, graisse au lithium.", "", "## Étapes",
              "1. Consigner la machine.", "2. Nettoyer et inspecter visuellement l'ensemble."]
    lignes += [f"{i}. Contrôler : {cle.lower()} = {v}." for i, (cle, v) in enumerate(e["specs"].items(), 3)]
    lignes += ["", "## Remise en service", "Déconsigner, démarrer à vide, puis noter l'intervention dans l'historique."]
    (dossier / f"{e['id']} procedure preventive genere.md").write_text("\n".join(lignes), encoding="utf-8")


def pannes(e, dossier):
    texte = [f"FICHE DE DIAGNOSTIC {e['id']} ({e['modele']})", ""]
    for code, voyant, symptome, cause, action, piece in e["pannes"]:
        texte += [f"CODE {code}", f"Voyant : {voyant}.", f"Symptôme : {symptome}.", f"Cause probable : {cause}.",
                  f"Action corrective : {action}.", f"Pièce de rechange : référence {piece}.", ""]
    (dossier / f"{e['id']} diagnostic pannes genere.txt").write_text("\n".join(texte), encoding="utf-8")


def panneau(e, dossier):
    im = Image.new("RGB", (900, 560), "#dfe3e8")
    d = ImageDraw.Draw(im)
    d.rectangle((20, 20, 880, 540), outline="#333333", width=6)
    d.text((50, 45), f"PANNEAU DE COMMANDE {e['id']}", fill="#111111", font=police(34))
    d.text((50, 95), e["modele"], fill="#444444", font=police(24))
    for i, (code, voyant, symptome, *_) in enumerate(e["pannes"]):
        y = 175 + i * 120
        d.ellipse((60, y, 130, y + 70), fill=COULEURS[voyant.split()[0]], outline="#111111", width=4)
        d.text((160, y + 2), f"{code} - voyant {voyant}", fill="#111111", font=police(26))
        d.text((160, y + 38), symptome, fill="#333333", font=police(22))
    d.ellipse((60, 430, 130, 500), fill="#2a9d3a", outline="#111111", width=4)
    d.text((160, 448), "Marche normale - voyant vert fixe", fill="#111111", font=police(26))
    im.save(dossier / f"{e['id']} panneau de commande genere.png")


def schema(e, dossier):
    im = Image.new("RGB", (1000, 560), "white")
    d = ImageDraw.Draw(im)
    d.text((30, 20), f"Schéma de principe {e['id']}", fill="black", font=police(32))

    def nom(x, y, texte):
        d.text((x, y), texte, fill="#0b3d91", font=police(22))
    if e["famille"].startswith("pompes"):
        d.rectangle((60, 230, 300, 380), outline="black", width=5); nom(120, 290, "Moteur")
        d.rectangle((300, 290, 430, 320), fill="#999999"); nom(290, 335, "Accouplement")
        d.rectangle((430, 260, 530, 350), outline="black", width=5); nom(435, 225, "Palier")
        d.ellipse((560, 190, 800, 430), outline="black", width=5); nom(620, 295, "Volute et roue")
        d.rectangle((530, 285, 560, 325), fill="#d62828"); nom(470, 390, "Garniture mécanique")
        d.line((800, 310, 960, 310), fill="black", width=14); nom(820, 330, "Aspiration")
        d.line((680, 190, 680, 90), fill="black", width=14); nom(700, 100, "Refoulement")
    else:
        d.line((140, 230, 860, 230), fill="black", width=8); d.line((140, 370, 860, 370), fill="black", width=8)
        d.ellipse((70, 230, 210, 370), outline="black", width=6); nom(40, 390, "Rouleau de renvoi")
        d.ellipse((790, 230, 930, 370), outline="black", width=6); nom(760, 390, "Tambour moteur")
        for x in (300, 420, 540, 660):
            d.ellipse((x, 240, x + 40, 280), outline="black", width=4)
        nom(400, 295, "Rouleaux porteurs"); nom(420, 190, "Bande"); nom(40, 190, "Tendeurs"); nom(700, 330, "Racleur")
        d.line((140, 470, 860, 470), fill="#d62828", width=4); nom(330, 485, "Câble d'arrêt d'urgence")
    im.save(dossier / f"{e['id']} schema genere.png")


def rapport_scanne(e, dossier):
    """Page sans couche texte, légèrement penchée et floue : oblige à utiliser l'OCR."""
    code, voyant, symptome, cause, action, piece = e["pannes"][0]
    im = Image.new("RGB", (1240, 900), "#f7f5ee")
    d = ImageDraw.Draw(im)
    lignes = ["RAPPORT D'INTERVENTION", f"Equipement : {e['id']}", f"Zone : {e['zone']}", f"Code relevé : {code}",
              f"Constat : {symptome}", f"Cause : {cause}", f"Travaux : {action}", f"Pièce posée : {piece}",
              "Temps passé : 2 h 30", "Etat final : remis en service"]
    for i, ligne in enumerate(lignes):
        d.text((90, 70 + i * 78), ligne, fill="#1c1c3c", font=police(38 if i else 48))
    im = im.rotate(0.6, fillcolor="#f7f5ee").filter(ImageFilter.GaussianBlur(0.6))
    im.save(dossier / f"{e['id']} rapport scanne genere.jpg", quality=80)


for famille in FAMILLES:
    for sous in (config.INITIAL, config.CONVERSION, config.DECOUPE):
        (config.DATA / famille / sous).mkdir(parents=True, exist_ok=True)
for e in EQUIPEMENTS:
    dossier = config.DATA / e["famille"] / config.INITIAL
    for f in (manuel, procedure, pannes, panneau, schema, rapport_scanne):
        f(e, dossier)
for famille in FAMILLES:
    print(famille, ":", len(list((config.DATA / famille / config.INITIAL).iterdir())), "documents")
