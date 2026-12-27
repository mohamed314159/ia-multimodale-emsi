# Pipeline RAG multimodale

1. **Reformulation** : la question devient autonome et reçoit les labels connus qui correspondent.
2. **Recherche** : jusqu'à quatre listes (texte, texte filtré par labels, images par CLIP, images proches de la photo).
3. **Fusion** : Reciprocal Rank Fusion, qui additionne 1 / (60 + rang).
4. **Reranking** : Azure note chaque passage de 0 à 10. Les six meilleurs sont gardés.
5. **Réponse structurée** (Pydantic) : texte, citations, incertitudes, précision demandée, problèmes perçus.

**Labels.** Clé et valeur, sur les images (CLIP) et les textes (mots-clés). Les valeurs de sens voisin sont fusionnées à l'indexation. Ils aident la recherche, ils ne la remplacent pas : la liste « texte » n'utilise aucun label.

**Corrections.** La réponse annonce les labels posés par CLIP. Le technicien les corrige dans « Corriger les labels » ; la correction est gardée en base.
