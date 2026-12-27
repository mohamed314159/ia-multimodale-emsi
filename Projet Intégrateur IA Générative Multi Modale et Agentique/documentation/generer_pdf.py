"""Génère le PDF « équivalent » du support de cours, avec le vrai code du projet.

    uv run python documentation/generer_pdf.py ["C:/chemin/sortie.pdf"]
"""

import ast
import keyword
import re
import sys
import tokenize
from pathlib import Path

from reportlab.lib.colors import HexColor, white
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

RACINE = Path(__file__).resolve().parent.parent
L, H = 959.76, 540
ORANGE, BLEU, ROUGE = HexColor("#ed7d31"), HexColor("#4472c4"), HexColor("#d84a1f")
COULEURS = {"motcle": HexColor("#0000ff"), "texte": HexColor("#a31515"), "commentaire": HexColor("#008000"), "nombre": HexColor("#098658"), "normal": HexColor("#000000")}
FONTES = Path("C:/Windows/Fonts")
for nom, fichier in (("Titre", "calibril.ttf"), ("Corps", "calibri.ttf"), ("Gras", "calibrib.ttf"), ("Code", "consola.ttf")):
    pdfmetrics.registerFont(TTFont(nom, str(FONTES / fichier)))


def code_de(reference: str) -> str:
    """« fichier.py:objet,objet » -> code source exact ; « fichier » seul -> fichier entier."""
    fichier, _, objets = reference.partition(":")
    source = (RACINE / fichier).read_text(encoding="utf-8-sig")
    if not objets:
        return source.strip()
    lignes, noeuds = source.splitlines(), {}
    for n in ast.parse(source).body:
        noms = [n.name] if hasattr(n, "name") else [t.id for t in getattr(n, "targets", []) if isinstance(t, ast.Name)]
        for nom in noms:
            debut = min([n.lineno] + [d.lineno for d in getattr(n, "decorator_list", [])])
            noeuds[nom] = "\n".join(lignes[debut - 1:n.end_lineno])
    return "\n\n".join(noeuds[o] for o in objets.split(","))


def colorer(code: str) -> list[list[tuple[str, str]]]:
    """Découpe chaque ligne en morceaux (texte, genre)."""
    lignes = code.split("\n")
    genres = [["normal"] * len(l) for l in lignes]
    try:
        for t in tokenize.generate_tokens(iter([l + "\n" for l in lignes] + [""]).__next__):
            nom = tokenize.tok_name[t.type]
            genre = ("commentaire" if nom == "COMMENT" else "texte" if "STRING" in nom else "nombre" if nom == "NUMBER"
                     else "motcle" if nom == "NAME" and keyword.iskeyword(t.string) else None)
            if genre:
                for y in range(t.start[0] - 1, min(t.end[0], len(lignes))):
                    a = t.start[1] if y == t.start[0] - 1 else 0
                    b = t.end[1] if y == t.end[0] - 1 else len(lignes[y])
                    genres[y][a:b] = [genre] * (min(b, len(lignes[y])) - a)
    except (tokenize.TokenError, IndentationError, StopIteration):
        pass
    sortie = []
    for l, g in zip(lignes, genres):
        morceaux = []
        for c, x in zip(l, g):
            if morceaux and morceaux[-1][1] == x:
                morceaux[-1][0] += c
            else:
                morceaux.append([c, x])
        sortie.append(morceaux)
    return sortie


class Diapos:
    def __init__(self, sortie: str):
        self.c, self.n = Canvas(sortie, pagesize=(L, H)), 0
        self.c.setTitle("MaintiDoc - Assistant documentaire multimodal et agentique")

    def fin(self):
        self.n += 1
        self.c.setFont("Corps", 10)
        self.c.setFillColor(HexColor("#808080"))
        self.c.drawRightString(L - 14, 8, str(self.n))
        self.c.showPage()

    def section(self, titre: str, lignes: list[str]):
        c = self.c
        c.setStrokeColor(ROUGE)
        c.setLineWidth(10)
        c.rect(20, 20, L - 40, H - 40)
        c.setLineWidth(6)
        c.line(20, H - 150, L - 20, H - 150)
        c.setFillColor(HexColor("#000000"))
        c.setFont("Gras", 38)
        c.drawCentredString(L / 2, H - 105, titre)
        y = H - 200
        for l in lignes:
            c.setFont("Corps", 21)
            for part in simpleSplit(l, "Corps", 21, L - 180):
                c.drawString(90, y, part)
                y -= 28
            y -= 8
        self.fin()

    def titre(self, t: str, bandeau: str = "") -> float:
        c = self.c
        c.setFillColor(ORANGE)
        taille = 40
        while pdfmetrics.stringWidth(t, "Titre", taille) > L - 60:
            taille -= 1
        c.setFont("Titre", taille)
        c.drawString(34, H - 48, t)
        if not bandeau:
            return H - 66
        c.rect(14, H - 92, L - 28, 26, fill=1, stroke=0)
        c.setFillColor(white)
        c.setFont("Gras", 16)
        c.drawCentredString(L / 2, H - 85, bandeau)
        return H - 98

    def puces(self, y: float, lignes: list[str], x=26, largeur=L - 52, taille=15) -> float:
        c = self.c
        for l in lignes:
            for i, part in enumerate(simpleSplit(l, "Corps", taille, largeur - 16)):
                y -= taille * 1.28
                c.setFillColor(HexColor("#000000"))
                c.setFont("Corps", taille)
                c.drawString(x + 14, y, part)
                if i == 0:
                    c.setFillColor(ORANGE)
                    c.circle(x + 5, y + taille * 0.3, 2.4, fill=1, stroke=0)
            y -= 3
        return y

    def boite(self, x, haut, largeur, lignes, taille, etiquette=""):
        c, pas = self.c, taille * 1.22
        # Si une des premières lignes passe sous l'étiquette, le code commence plus bas
        reste = largeur - 40 - pdfmetrics.stringWidth(etiquette, "Corps", 13)
        marge = 18 if etiquette and any(pdfmetrics.stringWidth("".join(t for t, _ in l), "Code", taille) > reste for l in lignes[:2]) else 0
        hauteur = len(lignes) * pas + 10 + marge
        c.setStrokeColor(BLEU)
        c.setLineWidth(1)
        c.setFillColor(white)
        c.rect(x, haut - hauteur, largeur, hauteur, fill=1)
        y = haut - pas - marge
        for morceaux in lignes:
            cx = x + 7
            for texte, genre in morceaux:
                c.setFillColor(COULEURS[genre])
                c.setFont("Code", taille)
                c.drawString(cx, y, texte)
                cx += pdfmetrics.stringWidth(texte, "Code", taille)
            y -= pas
        if etiquette:
            w = pdfmetrics.stringWidth(etiquette, "Corps", 13) + 18
            c.setFillColor(ORANGE)
            c.rect(x + largeur - w - 4, haut - 20, w, 20, fill=1, stroke=0)
            c.setFillColor(white)
            c.setFont("Corps", 13)
            c.drawString(x + largeur - w + 5, haut - 15, etiquette)

    def code(self, titre: str, reference: str, lignes=(), bandeau: str = "", cours: str = ""):
        """Code du projet sur une ou deux colonnes, sur autant de pages que nécessaire."""
        fichier = reference.partition(":")[0]
        restant = colorer(re.sub(r"\n{3,}", "\n\n", code_de(reference)))
        page = 0
        while restant:
            haut = self.titre(titre + (" (suite)" if page else ""), bandeau) - 4
            if page == 0:
                texte = list(lignes) + ([f"Dans le cours : {cours}"] if cours else [])
                haut = self.puces(haut, texte) - 6 if texte else haut
            large = max(sum(len(t) for t, _ in l) for l in restant)
            dispo = haut - 42
            meilleur = None
            for colonnes in (1, 2):
                w = (L - 28 - 8 * (colonnes - 1)) / colonnes
                taille = min(13, (w - 14) / (large * 0.55))
                par_colonne = int((dispo - 10) / (taille * 1.22))
                if taille >= 6.4 or colonnes == 1:
                    note = min(taille, taille * min(1, colonnes * par_colonne / len(restant)) ** 0.5)
                    if meilleur is None or note > meilleur[0]:
                        meilleur = (note, colonnes, w, taille, par_colonne)
            _, colonnes, w, taille, par_colonne = meilleur
            besoin = -(-len(restant) // colonnes)
            if besoin > par_colonne and besoin * 1.22 * 8 <= dispo:  # réduire un peu plutôt que déborder
                taille = (dispo - 10) / (besoin * 1.22)
                par_colonne = besoin
            for i in range(colonnes):
                part, restant = restant[:par_colonne], restant[par_colonne:]
                if part:
                    self.boite(14 + i * (w + 8), haut, w, part, taille, fichier if i == colonnes - 1 or not restant else "")
            page += 1
            self.fin()

    def texte(self, titre: str, lignes: list[str], bandeau: str = "", taille=18):
        y = self.titre(titre, bandeau)
        self.puces(y - 6, lignes, taille=taille)
        self.fin()

    def tableau(self, titre: str, entete: list[str], lignes: list[list], bandeau: str = "", notes=(), largeurs=None):
        c, y = self.c, self.titre(titre, bandeau) - 10
        y = self.puces(y, list(notes)) - 12 if notes else y
        parts = largeurs or [1] * len(entete)
        ws = [(L - 40) * p / sum(parts) for p in parts]
        for n, ligne in enumerate([entete] + lignes):
            police, taille = ("Gras", 14) if n == 0 else ("Corps", 13)
            cellules = [simpleSplit(str(v), police, taille, w - 12) for v, w in zip(ligne, ws)]
            h = max(map(len, cellules)) * taille * 1.2 + 9
            x = 20
            for cel, w in zip(cellules, ws):
                c.setStrokeColor(BLEU)
                c.setLineWidth(0.8)
                c.setFillColor(ORANGE if n == 0 else white)
                c.rect(x, y - h, w, h, fill=1)
                c.setFillColor(white if n == 0 else HexColor("#000000"))
                c.setFont(police, taille)
                for i, t in enumerate(cel):
                    c.drawString(x + 6, y - taille * 1.2 * (i + 1), t)
                x += w
            y -= h
        self.fin()

    def image(self, titre: str, chemin: Path, lignes=(), bandeau: str = ""):
        haut = self.titre(titre, bandeau) - 4
        haut = self.puces(haut, list(lignes)) - 8 if lignes else haut
        im = ImageReader(str(chemin))
        w, h = im.getSize()
        r = min((L - 40) / w, (haut - 24) / h)
        self.c.drawImage(im, (L - w * r) / 2, haut - h * r, w * r, h * r)
        self.c.setStrokeColor(BLEU)
        self.c.rect((L - w * r) / 2, haut - h * r, w * r, h * r, fill=0)
        self.fin()

    def flux(self, titre: str, etapes: list[tuple[str, str]], lignes=(), bandeau: str = "", fleches=True):
        """Cases en rangées de quatre, reliées par des flèches si elles se suivent."""
        c, y = self.c, self.titre(titre, bandeau) - 4
        y = self.puces(y, list(lignes)) - 14 if lignes else y - 14
        w, h, ecart = 205, 84, 32
        for i, (nom, detail) in enumerate(etapes):
            rang, col = divmod(i, 4)
            x, haut = 22 + col * (w + ecart), y - rang * (h + 34)
            c.setStrokeColor(BLEU)
            c.setLineWidth(1.2)
            c.setFillColor(HexColor("#f2f0ff"))
            c.roundRect(x, haut - h, w, h, 7, fill=1)
            c.setFillColor(ORANGE)
            c.roundRect(x, haut - 24, w, 24, 7, fill=1, stroke=0)
            c.setFillColor(white)
            c.setFont("Gras", 14)
            c.drawCentredString(x + w / 2, haut - 17, nom)
            c.setFillColor(HexColor("#000000"))
            c.setFont("Corps", 12)
            for k, t in enumerate(simpleSplit(detail, "Corps", 12, w - 14)[:4]):
                c.drawString(x + 7, haut - 38 - k * 14, t)
            if fleches and i + 1 < len(etapes):
                c.setStrokeColor(HexColor("#404040"))
                c.setFillColor(HexColor("#404040"))
                if col < 3:
                    a = x + w + 3
                    c.line(a, haut - h / 2, a + ecart - 10, haut - h / 2)
                    p = c.beginPath(); p.moveTo(a + ecart - 6, haut - h / 2); p.lineTo(a + ecart - 14, haut - h / 2 + 5); p.lineTo(a + ecart - 14, haut - h / 2 - 5); p.close()
                    c.drawPath(p, fill=1, stroke=0)
                else:
                    m = haut - h - 17
                    c.line(x + w / 2, haut - h, x + w / 2, m)
                    c.line(x + w / 2, m, 22 + w / 2, m)
                    c.line(22 + w / 2, m, 22 + w / 2, m - 11)
                    p = c.beginPath(); p.moveTo(22 + w / 2, m - 17); p.lineTo(22 + w / 2 - 5, m - 9); p.lineTo(22 + w / 2 + 5, m - 9); p.close()
                    c.drawPath(p, fill=1, stroke=0)
        self.fin()


if __name__ == "__main__":
    sys.path.insert(0, str(RACINE))
    from documentation.contenu_pdf import remplir
    sortie = sys.argv[1] if len(sys.argv) > 1 else str(RACINE / "documentation" / "MaintiDoc - support technique.pdf")
    d = Diapos(sortie)
    remplir(d, RACINE)
    d.c.save()
    print(d.n, "pages :", sortie)
