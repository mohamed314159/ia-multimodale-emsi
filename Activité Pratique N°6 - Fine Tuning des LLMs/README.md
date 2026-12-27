# Activité Pratique N°6 — Fine Tuning des LLMs

IA Générative Multi Modale — 5IAD G1, EMSI · BENHAYOUN SADAFI Mohamed

Fine-tuning LoRA de `Qwen/Qwen2.5-1.5B-Instruct` pour classer une tâche décrite en texte libre
et répondre uniquement par un objet JSON `{"categorie", "priorite", "bloquant"}`.

## Notebooks

Un notebook par étape de l'énoncé, exécuté et enregistré avec ses sorties.

| Notebook | Étape de l'énoncé |
|---|---|
| `Etape 1 - Évaluation du modèle de base.ipynb` | **Étape 1** : chargement du modèle de base, évaluation sur `val.jsonl` (référence) |
| `Etape 2 - Fine-tuning SFT avec LoRA.ipynb` | **Étape 2** : entraînement LoRA sur `train.jsonl`, sauvegarde et rechargement de l'adaptateur, évaluation et comparaison, fusion et sauvegarde du modèle fusionné |

Exécuter l'étape 1 avant l'étape 2 : elle enregistre la référence dans `resultats/base.json`.

## Fichiers

| Fichier / dossier | Contenu |
|---|---|
| `train.jsonl`, `val.jsonl` | Données fournies (24 exemples d'entraînement, 7 de validation) |
| `outils.py` | Chargement, prédiction et évaluation communs aux deux étapes (mêmes critères) |
| `resultats/` | Scores et sorties brutes de chaque modèle, courbes de loss |
| `adaptateur/` | Adaptateur LoRA entraîné (les poids `.safetensors` ne sont pas publiés) |
| `modele_fusionne/` | Modèle fusionné (≈ 3 Go, non publié, recréé par l'étape 2) |
| `Supports de cours/` | Énoncé, support PDF et notebooks du cours |

## Configuration

```bash
uv sync
```

Ouvrir les notebooks avec le noyau `.venv` de ce dossier. Le modèle (≈ 3 Go) est téléchargé depuis
Hugging Face au premier lancement.

Matériel utilisé : CPU Intel i7-1165G7, 8 Go de RAM, sans GPU exploitable. Le modèle est chargé en
`bfloat16` (≈ 3 Go) : en `float32` (≈ 6 Go) il ne tient pas en mémoire.
