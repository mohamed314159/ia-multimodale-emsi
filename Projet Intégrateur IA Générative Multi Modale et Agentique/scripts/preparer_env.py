"""Crée .env s'il manque et y ajoute les réglages absents, sans toucher aux valeurs existantes.

    uv run python scripts/preparer_env.py
"""

import re
import secrets
from pathlib import Path

racine = Path(__file__).resolve().parent.parent
env, exemple = racine / ".env", (racine / ".env.example").read_text(encoding="utf-8")
texte = env.read_text(encoding="utf-8") if env.exists() else exemple
presentes = set(re.findall(r"^(\w+)\s*=", texte, re.M))
manquantes = [l for l in exemple.splitlines() if (m := re.match(r"(\w+)=", l)) and m[1] not in presentes]
if manquantes:
    texte = texte.rstrip() + "\n\n" + "\n".join(manquantes) + "\n"
for cle in ("API_CLE", "APPROBATION_SECRET", "MINIO_PASSWORD"):
    texte = re.sub(rf"^{cle}=[ \t]*$", f"{cle}={secrets.token_urlsafe(40)}", texte, flags=re.M)
env.write_text(texte, encoding="utf-8")
vides = [c for c in ("AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_API_KEY") if re.search(rf"^{c}=[ \t]*$", texte, re.M)]
print(".env prêt." + (f" À remplir : {', '.join(vides)}" if vides else ""))
