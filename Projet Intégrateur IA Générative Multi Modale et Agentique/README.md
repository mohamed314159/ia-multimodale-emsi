# MaintiDoc

Assistant documentaire multimodal et agentique pour la maintenance : questions avec ou sans photo, réponses citées, labels d'images corrigeables, tickets validés par le technicien. Interface web, Telegram et Discord.

## Installer (Windows)

Il faut Git, [uv](https://docs.astral.sh/uv/), Docker Desktop ouvert et une ressource Azure OpenAI avec `gpt-4.1-mini`.

```powershell
uv sync
uv run python scripts/preparer_env.py
```

Remplir `AZURE_OPENAI_ENDPOINT` et `AZURE_OPENAI_API_KEY` dans `.env`, puis :

```powershell
uv run python scripts/telecharger_web.py
docker compose up -d
uv run python scripts/indexer.py
powershell -ExecutionPolicy Bypass -File scripts\demarrer.ps1
```

Ouvrir http://localhost:8501. La première indexation télécharge environ 1,3 Go de modèles.

Arrêter : `powershell -ExecutionPolicy Bypass -File scripts\arreter.ps1`

## Tout dans Docker

```powershell
docker compose --profile app up -d --build
```

## Bots

1. Telegram : créer un bot avec @BotFather, copier le jeton dans `TELEGRAM_TOKEN`.
2. Discord : créer une application sur https://discord.com/developers/applications, activer « Message Content Intent », copier le jeton dans `DISCORD_TOKEN`, inviter le bot avec les portées `bot` et `applications.commands`.
3. Mettre votre identifiant dans `TELEGRAM_AUTORISES` et `DISCORD_AUTORISES`. Si vous ne le connaissez pas, écrivez au bot : il vous le donne.
4. Relancer avec `scripts\demarrer.ps1 -Bots`.

## Tests

L'application doit être démarrée.

```powershell
uv run pytest -q
uv run python tests/evaluer.py injection
uv run python tests/evaluer.py integration
uv run python tests/evaluer.py qualite
uv run python -m evaluation.adapter_reranker
```

## Où est quoi

| Dossier | Contenu |
|---|---|
| `data/` | Une famille par dossier : document initial, conversion, document decoupe |
| `maintidoc/` | Pipeline, recherche, graphes, sécurité |
| `api.py`, `app.py`, `serveur_mcp.py`, `bots/` | API, interface, serveur MCP, bots |
| `tests/`, `evaluation/` | Tests, prompts, résultats, reranker adapté |
| `Livrables de notes/` | Notes de chaque étape |
