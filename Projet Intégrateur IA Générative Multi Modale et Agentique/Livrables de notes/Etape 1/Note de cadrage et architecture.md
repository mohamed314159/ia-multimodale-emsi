# Note de cadrage et architecture

**But.** Aider un technicien à trouver une réponse dans la documentation de maintenance, avec la source, et à préparer un ticket.

**Périmètre.** Deux familles : pompes centrifuges (PC-101 à PC-104) et convoyeurs à bande (CB-201 à CB-204). Un seul type d'utilisateur : le technicien.

**Hors périmètre.** Commander une machine, créer un ticket sans validation.

**Architecture.** Streamlit, Telegram et Discord appellent une API FastAPI. L'API lance deux graphes LangGraph (chat et ticket). Les vecteurs sont dans Qdrant ; l'historique, les problèmes, les tickets et la mémoire sont dans PostgreSQL ; les actions de maintenance passent par un serveur MCP.

**Choix.**
- Qdrant garde les vecteurs, car il filtre sur les métadonnées. PostgreSQL garde le reste, sans pgvector.
- BGE-M3, CLIP et le reranker tournent en ONNX quantifié : le PC a 8 Go de RAM.
- La vision et la rédaction utilisent `gpt-4.1-mini` sur Azure. Qwen2.5-VL reste possible avec `LLM_PROVIDER=ollama`.
