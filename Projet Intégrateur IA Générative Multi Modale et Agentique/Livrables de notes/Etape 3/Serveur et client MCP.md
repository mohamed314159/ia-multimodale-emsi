# Serveur et client MCP

| Outil | Rôle | Visible par le modèle |
|---|---|---|
| `get_equipment_history` | Fiche et interventions | oui |
| `get_open_tickets` | Tickets ouverts | oui |
| `create_ticket` | Création avec jeton d'approbation | non |

Tester le serveur à la main : `npx @modelcontextprotocol/inspector`, puis l'adresse `http://localhost:23000/mcp`.

Si le serveur est arrêté, le chat répond quand même avec les documents.
