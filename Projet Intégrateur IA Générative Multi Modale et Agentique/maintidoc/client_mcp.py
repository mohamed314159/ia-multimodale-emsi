"""Client MCP : charge les outils du serveur de maintenance et les exécute."""

import asyncio
import json
import os
import time

from langchain_mcp_adapters.client import MultiServerMCPClient

URL = os.getenv("MCP_URL", "http://127.0.0.1:23000/mcp")
_cache: dict = {"outils": None, "essai": 0.0}


def _charger() -> dict:
    if _cache["outils"] is None:
        client = MultiServerMCPClient({"maintenance": {"transport": "streamable_http", "url": URL}})
        _cache["outils"] = {o.name: o for o in asyncio.run(client.get_tools())}
    return _cache["outils"]


def outils_de_lecture() -> list:
    """Outils montrés au modèle. create_ticket n'y est jamais : seul le graphe l'appelle, après validation."""
    if _cache["outils"] is None and time.time() - _cache["essai"] < 15:
        return []  # serveur absent : on ne retente pas à chaque question
    _cache["essai"] = time.time()
    try:
        return [o for nom, o in _charger().items() if nom != "create_ticket"]
    except Exception:
        return []


def appeler(nom: str, arguments: dict) -> dict:
    sortie = asyncio.run(_charger()[nom].ainvoke(arguments))
    if isinstance(sortie, list):  # blocs de contenu MCP
        sortie = "".join(b.get("text", "") for b in sortie)
    try:
        return json.loads(sortie)
    except (TypeError, ValueError):
        return {"texte": str(sortie)}
