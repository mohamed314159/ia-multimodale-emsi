"""Jeu d'adaptation, reranker adapté et versionné, comparaison des métriques.

    uv run python -m evaluation.adapter_reranker

Adaptation : le modèle mMiniLM multilingue reste figé ; une couche logistique apprend à combiner
son score avec les accords de labels (équipement, code, composant) et le rang de fusion. Un affinage complet
du modèle demande un GPU ; cette couche s'entraîne en quelques secondes sur le processeur.
Séparation par équipement : ceux du test ne servent jamais à l'apprentissage.
"""

import json
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from evaluation.questions import pertinent, questions
from maintidoc import config, modeles, recherche
from maintidoc.labels import labels_texte

sys.stdout.reconfigure(encoding="utf-8")
SORTIE = config.RACINE / "evaluation"
TEST = {"PC-104", "CB-204"}
QUESTIONS_AZURE = 40


def candidats(q: dict, vecteur) -> list[dict]:
    """Même recherche que l'application, sans l'appel de reformulation."""
    l = labels_texte(q["question"])
    r = recherche.Requete(question=q["question"], labels=[f"{c}:{v}" for c in ("équipement", "code panne") for v in l.get(c, [])])
    return recherche.fusionner(recherche.listes(r, vecteur_question=vecteur))[:14]


def ndcg(notes: list[int], k: int = 5) -> float:
    def dcg(x):
        return sum((2 ** n - 1) / np.log2(i + 2) for i, n in enumerate(x[:k]))
    ideal = dcg(sorted(notes, reverse=True))
    return dcg(notes) / ideal if ideal else 0.0


def mrr(notes: list[int], k: int = 10) -> float:
    return next((1 / (i + 1) for i, n in enumerate(notes[:k]) if n == 2), 0.0)


def entrainer(X: np.ndarray, y: np.ndarray) -> dict:
    mu, s = X.mean(0), X.std(0)
    s[s == 0] = 1
    Z, w, b = (X - mu) / s, np.zeros(X.shape[1]), 0.0
    poids = np.where(y == 1, (y == 0).sum() / max(1, (y == 1).sum()), 1.0)  # classes équilibrées
    for _ in range(3000):
        p = 1 / (1 + np.exp(-(Z @ w + b)))
        g = (p - y) * poids / poids.sum()
        w -= 0.5 * (Z.T @ g + 1e-3 * w)
        b -= 0.5 * g.sum()
    return {"poids": w.tolist(), "biais": float(b), "moyennes": mu.tolist(), "ecarts": s.tolist()}


def main() -> None:
    random.seed(7)
    debut, qs = time.time(), questions()
    vecteurs = []
    for q, v in zip(qs, modeles.vecteurs_texte([q["question"] for q in qs], lot=16)):
        vecteurs.append(v)
    exemples, X, y, essais = [], [], [], []
    for q, v in zip(qs, vecteurs):
        c = candidats(q, v)
        notes = [pertinent(m, q) for m in c]
        if q["equipement"] in TEST:
            essais.append((q, c, notes))
            continue
        if 2 not in notes:
            continue
        positif = notes.index(2)
        # un positif prouvé et deux négatifs bien classés, donc difficiles
        choix = [positif] + [i for i, n in enumerate(notes) if n < 2][:2]
        bruts = dict(zip(choix, modeles.scores_reranker(q["question"], [recherche.passage(c[i]) for i in choix])))
        for i in choix:
            exemples.append({"question": q["question"], "passage_id": c[i]["id"], "document": c[i]["document"], "page": c[i]["page"],
                             "texte": c[i]["texte"][:500], "pertinent": int(i == positif), "preuve": q["preuve"]})
            X.append(recherche.traits(q["question"], c[i], bruts[i]))
            y.append(int(i == positif))
    (SORTIE / "jeu_adaptation.jsonl").write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in exemples) + "\n", encoding="utf-8")
    couche = entrainer(np.array(X), np.array(y))
    numero = 1 + max([int(d.name.split("-v")[1]) for d in config.MODELES.glob("reranker-v*")], default=0)
    dossier = config.MODELES / f"reranker-v{numero}"
    dossier.mkdir(parents=True)
    couche |= {"version": numero, "base": modeles.RERANKER, "exemples": len(exemples), "equipements_test": sorted(TEST),
               "traits": ["score mMiniLM", "équipement", "code panne", "composant", "sujet", "est une image", "fusion"]}
    (dossier / "poids.json").write_text(json.dumps(couche, ensure_ascii=False, indent=1), encoding="utf-8")
    recherche._adapte.cache_clear()
    print(f"{len(exemples)} exemples, reranker v{numero}, {time.time() - debut:.0f} s")

    echantillon = random.sample(essais, QUESTIONS_AZURE)
    # Le score mMiniLM sert à « initial » et à « adapté » : il est calculé une fois, son temps est compté pour les deux
    t = time.time()
    bruts_test = {q["question"]: modeles.scores_reranker(q["question"], [recherche.passage(m) for m in c]) for q, c, _ in essais}
    ms_modele = 1000 * (time.time() - t) / len(essais)
    modeles.scores_reranker = lambda question, passages: bruts_test[question]
    def ordre(methode, q, c, notes):
        s = recherche.noter(q["question"], c, methode)
        return [notes[i] for i in sorted(range(len(c)), key=lambda i: (-s[i], i))]
    lignes = []
    def mesurer(nom, methode, jeu, paralleles=1):
        t = time.time()
        with ThreadPoolExecutor(paralleles) as ex:
            classes = list(ex.map(lambda x: x[2] if methode == "aucun" else ordre(methode, *x), jeu))
        lignes.append({"reranker": nom, "questions": len(jeu), "nDCG@5": round(float(np.mean([ndcg(n) for n in classes])), 3),
                       "MRR@10": round(float(np.mean([mrr(n) for n in classes])), 3),
                       "ms_par_question": round(1000 * (time.time() - t) * paralleles / len(jeu) + (ms_modele if methode in ("initial", "adapte") else 0))})
        print(lignes[-1], flush=True)
    for nom, m in [("aucun (fusion RRF)", "aucun"), ("initial (mMiniLM)", "initial"), (f"adapté v{numero}", "adapte")]:
        mesurer(nom, m, essais)
    for nom, m, p in [("aucun, même échantillon", "aucun", 1), ("adapté, même échantillon", "adapte", 1), ("Azure gpt-4.1-mini", "azure", 4)]:
        mesurer(nom, m, echantillon, p)
    (SORTIE / "comparaison_rerankers.json").write_text(json.dumps(lignes, ensure_ascii=False, indent=1), encoding="utf-8")
    from evaluation.suivi import enregistrer
    enregistrer(f"reranker-v{numero}", {"version": numero, "exemples": len(exemples)},
                {f"{c}_{i}": l[k] for i, l in enumerate(lignes) for c, k in (("ndcg5", "nDCG@5"), ("mrr10", "MRR@10"))})


if __name__ == "__main__":
    main()
