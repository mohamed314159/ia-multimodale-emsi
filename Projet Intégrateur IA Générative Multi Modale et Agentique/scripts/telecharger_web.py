"""Télécharge les documents publics trouvés sur le web (non publiés dans le dépôt : droits des éditeurs).

    uv run python scripts/telecharger_web.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx

from maintidoc import config

DOCUMENTS = [
    ("pompes centrifuges", "KSB Movitec notice de service.pdf",
     "https://motralec.com/public/fichiers/docs/Ksb_Movitec_Notice_de_service.pdf"),
    ("convoyeurs a bande", "CCHST securite des convoyeurs.pdf",
     "https://www.cchst.ca/oshanswers/safety_haz/conveyor_safety.pdf"),
]

for famille, nom, url in DOCUMENTS:
    cible = config.DATA / famille / config.INITIAL / nom
    if cible.exists():
        print("déjà présent :", nom)
        continue
    try:
        r = httpx.get(url, timeout=60, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        if not r.content.startswith(b"%PDF"):
            raise ValueError("la réponse n'est pas un PDF")
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_bytes(r.content)
        print("téléchargé :", nom, len(r.content) // 1024, "Ko")
    except Exception as erreur:  # l'application marche aussi sans ces documents
        print("ignoré :", nom, "-", erreur)
