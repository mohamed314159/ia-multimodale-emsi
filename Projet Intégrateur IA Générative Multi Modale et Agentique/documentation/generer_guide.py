"""Écrit le guide final : toutes les commandes et tous les fichiers complets, dans l'ordre.

    uv run python documentation/generer_guide.py ["C:/chemin/sortie.md"]
"""

import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
LANGAGES = {".py": "python", ".toml": "toml", ".yml": "yaml", ".ps1": "powershell", ".md": "markdown"}
morceaux, fichiers, numero = [], [], 0


def titre(genre: str, sujet: str) -> None:
    global numero
    numero += 1
    morceaux.append(f"### Étape {numero} · {genre} · {sujet}\n")


def terminal(sujet: str, *commandes: str, attendu: str = "") -> None:
    titre("TERMINAL", sujet)
    for c in commandes:
        morceaux.append(f"```powershell\n{c}\n```\n")
    if attendu:
        morceaux.append(f"Attendu : {attendu}\n")


def code(*chemins: str) -> None:
    """Fichiers à remplir ; le contenu est lu dans le projet, donc identique."""
    for chemin in chemins:
        fichiers.append(chemin)
        contenu = (RACINE / chemin).read_text(encoding="utf-8-sig").rstrip("\n")
        titre("CODE", f"`{chemin}`")
        if not contenu:
            morceaux.append("Laisser ce fichier vide.\n")
            continue
        cloture = "`" * max(3, 1 + max((len(m) for m in re.findall(r"`{3,}", contenu)), default=2))
        morceaux.append(f"{cloture}{LANGAGES.get(Path(chemin).suffix, 'text')}\n{contenu}\n{cloture}\n")


def navigateur(sujet: str, texte: str) -> None:
    titre("NAVIGATEUR", sujet)
    morceaux.append(texte + "\n")


def partie(nom: str) -> None:
    morceaux.append(f"## {nom}\n")


NOTES = sorted(p.relative_to(RACINE).as_posix() for p in (RACINE / "Livrables de notes").rglob("*.md"))

partie("Partie 0 · Préparer")
terminal("Vérifier les outils", "git --version", "uv --version", "docker info --format '{{.ServerVersion}}'",
         attendu="trois numéros de version. Si la dernière commande échoue, ouvrir Docker Desktop et attendre qu'il soit prêt.")
terminal("Libérer les ports si le projet terminé tourne déjà",
         "$p = \"$HOME\\Desktop\\projet integrateur multimodale version non final 1\"; if (Test-Path \"$p\\scripts\\arreter.ps1\") { powershell -ExecutionPolicy Bypass -File \"$p\\scripts\\arreter.ps1\" }",
         attendu="rien, ou l'arrêt des conteneurs.")
MARQUE = "@@CREATION@@"
titre("TERMINAL", "Créer le dossier et les fichiers vides")
morceaux.append(MARQUE)
titre("VS CODE", "Ouvrir le projet")
morceaux.append("Fichier > Ouvrir le dossier > `Bureau\\maintidoc-guide`, puis Terminal > Nouveau terminal. Toutes les commandes suivantes se lancent dans ce terminal. "
                "Pour chaque étape CODE : ouvrir le fichier, coller le bloc, enregistrer avec Ctrl+S.\n")
code("pyproject.toml", ".gitignore", ".dockerignore", ".env.example", ".streamlit/config.toml", "docker-compose.yml")
terminal("Installer", "uv sync", attendu="une longue liste de paquets, sans erreur. Durée : quelques minutes selon la connexion.")

partie("Partie 1 · Documents, découpage, index")
code("scripts/preparer_env.py")
terminal("Créer `.env`", "uv run python scripts/preparer_env.py", attendu="`.env prêt. À remplir : AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY`")
titre("CODE", "`.env`")
morceaux.append("Écrire vos deux valeurs Azure après le signe `=` de `AZURE_OPENAI_ENDPOINT` et `AZURE_OPENAI_API_KEY`. Vérifier que `AZURE_OPENAI_DEPLOYMENT` est le nom de votre déploiement. Enregistrer.\n")
code("maintidoc/__init__.py", "maintidoc/config.py", "maintidoc/catalogue.py", "scripts/generer_donnees.py", "scripts/telecharger_web.py")
terminal("Créer les données", "uv run python scripts/generer_donnees.py", "uv run python scripts/telecharger_web.py",
         attendu="`pompes centrifuges : 24 documents`, `convoyeurs a bande : 24 documents`, puis deux lignes `téléchargé`. Si une ligne dit `ignoré`, continuer : l'application marche sans.")
code("maintidoc/conversion.py", "maintidoc/ocr.py", "maintidoc/modeles.py", "maintidoc/labels.py", "maintidoc/decoupage.py", "maintidoc/llm.py",
     "maintidoc/vision.py", "maintidoc/bdd.py", "maintidoc/archivage.py", "maintidoc/indexation.py", "scripts/indexer.py")
terminal("Démarrer Qdrant et PostgreSQL", "docker compose up -d", attendu="`qdrant` et `postgres` avec `Started`.")
terminal("Indexer", "uv run python scripts/indexer.py",
         attendu="une ligne `Préparé` par document, puis `indexes : 50`, `erreurs : 0`. Compter 10 à 20 minutes la première fois : 1,3 Go de modèles à télécharger, puis l'OCR.")

partie("Partie 2 · Recherche multimodale")
code("maintidoc/recherche.py", "evaluation/__init__.py", "evaluation/questions.py", "evaluation/suivi.py", "evaluation/adapter_reranker.py")
terminal("Adapter et comparer les rerankers", "uv run python -m evaluation.adapter_reranker", attendu="`@@EXEMPLES@@ exemples, reranker v1`, puis six lignes de mesures.")

partie("Partie 3 · Agent, MCP, tickets")
code("maintidoc/securite.py", "maintidoc/approbation.py", "maintidoc/problemes.py", "maintidoc/client_mcp.py", "maintidoc/graphe.py",
     "maintidoc/graphe_ticket.py", "maintidoc/surveillance.py", "serveur_mcp.py", "api.py", "client_api.py", "app.py",
     "scripts/arreter.ps1", "scripts/demarrer.ps1")
terminal("Enregistrer les scripts avec accents pour PowerShell 5.1",
         "foreach ($f in 'scripts\\arreter.ps1','scripts\\demarrer.ps1') { $t = [IO.File]::ReadAllText(\"$PWD\\$f\"); [IO.File]::WriteAllText(\"$PWD\\$f\", $t, (New-Object Text.UTF8Encoding $true)) }", attendu="rien.")
terminal("Démarrer l'application", "powershell -ExecutionPolicy Bypass -File scripts\\demarrer.ps1", attendu="`MaintiDoc est prêt : http://localhost:8501`")
navigateur("Essayer", "Ouvrir http://localhost:8501 et suivre ces actions :\n\n"
           "1. Écrire `La PC-101 fuit au niveau de l'arbre, que faire ?`. Attendu : garniture mécanique, pièce GM-50, sources citées.\n"
           "2. Descendre. Attendu : un problème dans « Problèmes perçus par l'IA ».\n"
           "3. « Générer le ticket », puis « Approuver et créer ». Attendu : `Ticket n°1`.\n"
           "4. Page « Corriger les labels » : survoler une valeur, la changer, « Enregistrer ». Attendu : « Vérifié par le technicien ».")

partie("Partie 4 · Bots, tests, Docker, GitHub")
code("bots/__init__.py", "bots/commun.py", "bots/telegram_bot.py", "bots/discord_bot.py")
navigateur("Créer les bots (facultatif)", "- Telegram : écrire `/newbot` à @BotFather, copier le jeton dans `TELEGRAM_TOKEN` de `.env`.\n"
           "- Discord : https://discord.com/developers/applications > New Application > Bot > Reset Token, copier dans `DISCORD_TOKEN`, activer « Message Content Intent ». "
           "Puis OAuth2 > URL Generator, cocher `bot` et `applications.commands`, ouvrir l'adresse obtenue et inviter le bot.")
terminal("Lancer les bots (seulement si les jetons sont remplis)", "powershell -ExecutionPolicy Bypass -File scripts\\demarrer.ps1 -Bots",
         attendu="`MaintiDoc est prêt`. Écrire au bot : il répond avec votre identifiant. Le mettre dans `TELEGRAM_AUTORISES` ou `DISCORD_AUTORISES`, puis relancer cette commande.")
code("tests/integration/test_integration.py", "tests/generer_prompts.py", "tests/evaluer.py")
terminal("Tests automatisés", "uv run pytest -q", attendu="`25 passed`")
terminal("Prompts", "uv run python tests/generer_prompts.py", "uv run python tests/evaluer.py injection", "uv run python tests/evaluer.py integration",
         "uv run python tests/evaluer.py qualite",
         attendu="`25`, `20` et `150` prompts, puis un bilan par dossier. Le modèle ne répond pas toujours pareil : le nombre de tests valides varie un peu. Résultat observé : @@OBSERVE@@.")
code("Dockerfile", "README.md")
terminal("Tout lancer dans Docker (facultatif)", "powershell -ExecutionPolicy Bypass -File scripts\\arreter.ps1", "docker compose --profile app up -d --build",
         attendu="`mcp`, `api` et `web` avec `Started`. Au premier démarrage, attendre que http://localhost:8501 réponde. La première question prend environ 4 minutes : les modèles se téléchargent dans le conteneur.")
morceaux.append("Livrables de notes : un fichier par note.\n")
code(*NOTES)
terminal("Publier sur GitHub", "git init -b main", "git add -A", "git status --short .env", attendu="la dernière commande n'affiche rien : `.env` n'est pas publié.")
terminal("Commit et push", 'git commit -m "MaintiDoc"', "gh repo create maintidoc-guide --private --source=. --push", attendu="l'adresse du dépôt privé.")
morceaux.append("## Vérification finale\n\n| Contrôle | Commande ou page | Attendu |\n|---|---|---|\n"
                "| API | http://localhost:8000/sante | `\"etat\":\"ok\"` |\n| Index | http://localhost:6333/dashboard | `maintidoc_texte` et `maintidoc_image` |\n"
                "| Tests | `uv run pytest -q` | `25 passed` |\n| Interface | http://localhost:8501 | question, ticket et labels fonctionnent |\n")


def main() -> None:
    dossiers = sorted({str(Path(f).parent).replace("/", "\\") for f in fichiers} - {"."})
    listes = lambda noms: ",\n  ".join("'" + n.replace("'", "''").replace("/", "\\") + "'" for n in noms)
    creation = ("```powershell\nNew-Item -ItemType Directory -Path \"$HOME\\Desktop\\maintidoc-guide\" | Out-Null; Set-Location \"$HOME\\Desktop\\maintidoc-guide\"\n```\n\n"
                f"```powershell\n@(\n  {listes(dossiers)}\n) | ForEach-Object {{ New-Item -ItemType Directory -Force -Path $_ | Out-Null }}\n```\n\n"
                f"```powershell\n@(\n  {listes(fichiers)}\n) | ForEach-Object {{ New-Item -ItemType File -Path $_ | Out-Null }}\n```\n\n"
                f"```powershell\n(Get-ChildItem -Recurse -File -Force).Count\n```\n\nAttendu : `{len(fichiers)}`\n")
    exemples = sum(1 for _ in open(RACINE / "evaluation" / "jeu_adaptation.jsonl", encoding="utf-8"))
    observe = ", ".join(re.search(r"Valides : (\d+ sur \d+)", p.read_text(encoding="utf-8"))[1] for p in (
        next((RACINE / "tests" / d).glob("bilan *.md")) for d in ("injection", "integration", "latence, qualite des citations, securite et ressources")))
    texte = "# Guide final · MaintiDoc\n\nWindows, PowerShell 5.1. Suivre les étapes dans l'ordre, de haut en bas.\n\n" + "\n".join(morceaux)
    texte = texte.replace(MARQUE, creation).replace("@@EXEMPLES@@", str(exemples)).replace("@@OBSERVE@@", observe)
    sortie = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "documentation" / "Guide final MaintiDoc.md"
    sortie.write_text(texte, encoding="utf-8")
    print(numero, "étapes,", len(fichiers), "fichiers :", sortie)


if __name__ == "__main__":
    main()
