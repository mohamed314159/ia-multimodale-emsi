"""Fonctions communes aux deux étapes de l'AP6 : configuration, chargement, prédiction et évaluation.

Les deux notebooks importent ce module pour que le modèle de base (étape 1) et le modèle
fine-tuné (étape 2) soient évalués avec exactement les mêmes critères.
"""

import json
import os
from pathlib import Path

os.environ.setdefault("HF_HUB_VERBOSITY", "error")   # pas d'avertissement « HF_TOKEN » à chaque chargement

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from transformers.utils import logging as hf_logging

hf_logging.disable_progress_bar()   # pas de barre « Loading weights » dans les sorties des notebooks

DOSSIER = Path(__file__).resolve().parent
BASE = "Qwen/Qwen2.5-1.5B-Instruct"
TRAIN_FILE = DOSSIER / "train.jsonl"
VAL_FILE = DOSSIER / "val.jsonl"
ADAPTATEUR = DOSSIER / "adaptateur"
FUSIONNE = DOSSIER / "modele_fusionne"
RESULTATS = DOSSIER / "resultats"

CLES = ["categorie", "priorite", "bloquant"]
METRIQUES = ["json_valide", "categorie", "priorite", "bloquant", "exact"]

device = "cuda" if torch.cuda.is_available() else "cpu"
# bfloat16 : moitié moins de mémoire que float32. Sur ce PC (CPU, 8 Go de RAM), le modèle
# 1.5B en float32 (~6 Go) ne tient pas en mémoire, d'où bfloat16 aussi sur CPU.
dtype = torch.bfloat16 if (device == "cpu" or torch.cuda.is_bf16_supported()) else torch.float32


def lire_jsonl(chemin):
    with open(chemin, encoding="utf-8") as f:
        return [json.loads(ligne) for ligne in f if ligne.strip()]


def charger_base(source=BASE):
    """Retourne (tokenizer, modèle) depuis le modèle de base ou un modèle fusionné."""
    tok = AutoTokenizer.from_pretrained(source)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    mod = AutoModelForCausalLM.from_pretrained(source, dtype=dtype).to(device)
    mod.eval()
    return tok, mod


def predire(model, tokenizer, messages_prompt, max_new_tokens=64):
    """Génère la réponse au format du chat template, en décodage glouton, sans répéter le prompt."""
    texte = tokenizer.apply_chat_template(messages_prompt, tokenize=False, add_generation_prompt=True)
    entree = tokenizer(texte, return_tensors="pt", add_special_tokens=False).to(device)
    with torch.no_grad():
        sortie = model.generate(**entree, max_new_tokens=max_new_tokens, do_sample=False,
                                pad_token_id=tokenizer.pad_token_id)
    nouveaux = sortie[0][entree["input_ids"].shape[1]:]
    return tokenizer.decode(nouveaux, skip_special_tokens=True).strip()


def evaluer(model, tokenizer, exemples, nom="", afficher_erreurs=3):
    """Mesure JSON valide (parsing strict), exactitude par champ et correspondance exacte.

    Retourne (scores, details) : details contient la sortie brute de chaque exemple."""
    n = len(exemples)
    ok = dict.fromkeys(METRIQUES, 0)
    details, erreurs = [], []

    for ex in exemples:
        msgs = ex["messages"]
        attendu = json.loads(msgs[-1]["content"])
        brut = predire(model, tokenizer, msgs[:-1])
        ligne = {"tache": msgs[1]["content"], "obtenu": brut, "attendu": attendu}
        details.append(ligne)

        try:
            pred = json.loads(brut)
            if not isinstance(pred, dict):
                raise ValueError("pas un objet JSON")
        except Exception:
            erreurs.append(ligne)
            continue

        ok["json_valide"] += 1
        bons = {k: pred.get(k) == attendu[k] for k in CLES}
        for k in CLES:
            ok[k] += bons[k]
        ok["exact"] += all(bons.values())
        if not all(bons.values()):
            erreurs.append(ligne)

    scores = {k: v / n for k, v in ok.items()}
    print(f"\n=== {nom} ({n} exemples) ===")
    print(f"  JSON valide           : {scores['json_valide']:.0%}")
    print(f"  catégorie correcte    : {scores['categorie']:.0%}")
    print(f"  priorité correcte     : {scores['priorite']:.0%}")
    print(f"  bloquant correct      : {scores['bloquant']:.0%}")
    print(f"  correspondance exacte : {scores['exact']:.0%}")
    for e in erreurs[:afficher_erreurs]:
        print(f"  ✗ {e['tache']}\n      obtenu  : {e['obtenu']}\n"
              f"      attendu : {json.dumps(e['attendu'], ensure_ascii=False)}")
    return scores, details


def tableau(colonnes):
    """Affiche un tableau de comparaison {nom_colonne: scores}."""
    noms = list(colonnes)
    print(f"{'métrique':<16}" + "".join(f"{n:>14}" for n in noms))
    for m in METRIQUES:
        print(f"{m:<16}" + "".join(f"{colonnes[n][m]:>14.0%}" for n in noms))
