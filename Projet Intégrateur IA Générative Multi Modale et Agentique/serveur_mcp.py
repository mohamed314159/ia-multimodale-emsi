"""Serveur MCP de maintenance : historique, tickets ouverts, création de ticket approuvé.

    uv run python serveur_mcp.py          (http://localhost:23000/mcp)
"""

import os

from mcp.server.fastmcp import FastMCP

from maintidoc import approbation, bdd

mcp = FastMCP(name="maintidoc-maintenance", host=os.getenv("MCP_HOST", "127.0.0.1"), port=int(os.getenv("MCP_PORT", "23000")), stateless_http=True)


def _equipement(equipment_id: str) -> str:
    ident = equipment_id.strip().upper()
    if not bdd.lire("SELECT 1 FROM equipements WHERE id=%s", ident):
        raise ValueError(f"Équipement inconnu : {ident[:20]}")
    return ident


@mcp.tool()
def get_equipment_history(equipment_id: str) -> dict:
    """Fiche et historique des interventions d'un équipement, par exemple PC-101 ou CB-201."""
    ident = _equipement(equipment_id)
    fiche = bdd.lire("SELECT * FROM equipements WHERE id=%s", ident)[0]
    passe = bdd.lire("SELECT jour::text, intervention FROM historique WHERE equipement_id=%s ORDER BY jour DESC LIMIT 20", ident)
    return {**fiche, "historique": passe}


@mcp.tool()
def get_open_tickets(equipment_id: str) -> dict:
    """Tickets de maintenance encore ouverts sur un équipement."""
    ident = _equipement(equipment_id)
    return {"equipement": ident, "tickets": bdd.lire(
        "SELECT id, titre, description, priorite, cree_le::text FROM tickets WHERE equipement_id=%s AND statut='ouvert' ORDER BY id", ident)}


@mcp.tool()
def create_ticket(equipment_id: str, title: str, description: str, approval_token: str) -> dict:
    """Crée un ticket. Exige le jeton remis après validation humaine de ce contenu exact."""
    ident = _equipement(equipment_id)
    contenu = {"equipement_id": ident, "titre": title, "description": description}
    preuve = approbation.verifier(approval_token, contenu)
    ligne = bdd.ecrire(
        "INSERT INTO tickets(equipement_id,titre,description,priorite,probleme_id,cle_idempotence,approuve_par) "
        "VALUES (%s,%s,%s,%s,(SELECT id FROM problemes WHERE id=%s),%s,%s) ON CONFLICT (cle_idempotence) DO NOTHING RETURNING id",
        ident, title, description, preuve["priorite"], preuve["probleme_id"], preuve["cle"], preuve["utilisateur"])
    if ligne:
        return {"ticket_id": ligne["id"], "deja_cree": False}
    return {"ticket_id": bdd.lire("SELECT id FROM tickets WHERE cle_idempotence=%s", preuve["cle"])[0]["id"], "deja_cree": True}


if __name__ == "__main__":
    bdd.initialiser()
    mcp.run(transport="streamable-http")
