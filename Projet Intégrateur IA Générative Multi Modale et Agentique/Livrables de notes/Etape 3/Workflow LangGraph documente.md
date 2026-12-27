# Workflow LangGraph

**Chat** (`maintidoc/graphe.py`)

```mermaid
graph LR
  D((début)) --> garde -->|suite| analyser_photo --> reformuler --> rechercher --> agent
  garde -->|bloqué| F((fin))
  agent --> outils --> agent
  agent --> finaliser --> F
```

**Ticket** (`maintidoc/graphe_ticket.py`)

```mermaid
graph LR
  D((début)) --> rediger --> chercher_doublon -->|doublon| F((fin))
  chercher_doublon --> validation -->|approuver| creer --> F
  validation -->|modifier| rediger
  validation -->|refuser| F
```

`validation` met le graphe en pause avec `interrupt`. L'état est dans PostgreSQL : le brouillon survit à un redémarrage de l'API.
