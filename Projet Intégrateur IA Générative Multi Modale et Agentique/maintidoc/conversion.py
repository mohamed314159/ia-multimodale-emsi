"""Conversion : tout document de « document initial » devient un PDF dans « conversion »."""

import re
import shutil
from pathlib import Path
from xml.sax.saxutils import escape

import pymupdf
from docx import Document
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

IMAGES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
ACCEPTES = IMAGES | {".pdf", ".docx", ".md", ".txt"}
_S = getSampleStyleSheet()


def _p(texte: str, style: str = "BodyText"):
    return Paragraph(escape(texte), _S[style])


def _blocs_docx(source: Path):
    for bloc in Document(source).iter_inner_content():
        if hasattr(bloc, "rows"):
            t = Table([[_p(c.text) for c in ligne.cells] for ligne in bloc.rows], repeatRows=1)
            t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                                   ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey)]))
            yield t
        elif bloc.text.strip():
            nom = bloc.style.name
            niveau = "Title" if nom == "Title" else f"Heading{nom[-1]}" if re.fullmatch(r"Heading [1-3]", nom) else "BodyText"
            yield _p(bloc.text, niveau)


def _blocs_texte(source: Path):
    for ligne in source.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        titre = re.match(r"(#{1,3})\s+(.*)", ligne)
        if titre:
            yield _p(titre[2], f"Heading{len(titre[1])}")
        elif re.fullmatch(r"CODE \S+", ligne.strip()):
            yield _p(ligne.strip(), "Heading2")
        elif ligne.strip():
            yield _p(ligne.strip())
        else:
            yield Spacer(1, 6)


def nom_pdf(source: Path) -> str:
    """« a.docx » et « a.txt » ne doivent pas s'écraser : l'extension reste dans le nom."""
    return f"{source.stem}.pdf" if source.suffix.lower() == ".pdf" else f"{source.stem} ({source.suffix[1:].lower()}).pdf"


def convertir(source: Path, dossier: Path) -> Path:
    dossier.mkdir(parents=True, exist_ok=True)
    cible, ext = dossier / nom_pdf(source), source.suffix.lower()
    if ext not in ACCEPTES:
        raise ValueError(f"Format non pris en charge : {source.name}")
    if ext == ".pdf":
        shutil.copyfile(source, cible)
    elif ext in IMAGES:
        with pymupdf.open(source) as image:
            cible.write_bytes(image.convert_to_pdf())
    else:
        blocs = list(_blocs_docx(source) if ext == ".docx" else _blocs_texte(source)) or [_p("(document vide)")]
        SimpleDocTemplate(str(cible), pagesize=A4, title=source.stem).build(blocs)
    return cible
