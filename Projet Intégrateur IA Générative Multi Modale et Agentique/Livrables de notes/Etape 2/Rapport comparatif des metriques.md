# Rapport comparatif des métriques

Mesuré le 22/12/2026 sur PC-104 et CB-204, jamais vus à l'apprentissage. Jeu d'adaptation : 1152 exemples.

| Reranker | Questions | nDCG@5 | MRR@10 | ms par question |
|---|---|---|---|---|
| Aucun (fusion RRF) | 128 | 0,740 | 0,678 | 0 |
| Initial (mMiniLM) | 128 | 0,946 | 0,910 | 2024 |
| Adapté v1 | 128 | 0,892 | 0,957 | 2026 |
| Aucun, échantillon | 40 | 0,727 | 0,654 | 0 |
| Adapté v1, échantillon | 40 | 0,901 | 0,963 | 2025 |
| Azure `gpt-4.1-mini`, échantillon | 40 | 0,945 | 0,875 | 1369 |

**Lecture.** Tout reranking fait mieux que la fusion seule. L'adapté place plus souvent la preuve en premier (MRR), mais classe moins bien les cinq premiers que le modèle initial (nDCG). Azure est le réglage par défaut : plus rapide sur ce PC, sans modèle de plus en mémoire.

**Limites.** L'adaptation porte sur une couche ajoutée au modèle, pas sur le modèle entier. Les questions viennent de gabarits, et l'échantillon Azure est petit.
