# Rapport de tests documentaires et d'accès

Mesuré le 22/12/2026 avec `uv run pytest -q` : 25 tests sur 25 passent.

| Contrôle | Résultat |
|---|---|
| Conversion en PDF des formats texte et Markdown | valide |
| Métadonnées présentes sur chaque morceau | valide |
| Document déposé puis indexé, supprimé puis retiré, sans action | valide |
| Réponse citée avec le bon document | valide |
| Accès sans session ou avec une fausse clé | refusé |
| Fichier hors du dossier `data` | refusé |
| Brouillon d'un autre utilisateur | refusé |

Index : 50 documents, 310 morceaux, dont 28 images.
