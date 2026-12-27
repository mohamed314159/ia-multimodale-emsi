"""Labels clé:valeur des images et des textes.

Ils aident la recherche sémantique (filtre et bonus), ils ne la remplacent pas.
- images : CLIP choisit la valeur la plus proche pour chaque clé, le technicien corrige ;
- textes : repérage par mots-clés, le technicien peut ajouter des notes de maintenance ;
- les valeurs de sens voisin sont fusionnées avec BGE-M3 (voir regrouper).
"""

import re
import unicodedata
from functools import lru_cache

import numpy as np
from PIL import Image

from . import modeles

# clé -> {valeur : phrase montrée à CLIP}
VOCABULAIRE_IMAGE = {
    "type d'image": {
        "panneau de commande": "un panneau de commande avec des voyants lumineux",
        "schéma": "un schéma technique avec des traits et des légendes",
        "rapport scanné": "une page de texte scannée",
        "photo d'équipement": "la photo d'une machine industrielle",
        "tableau ou courbe": "un graphique avec des courbes ou un tableau",
        "logo ou pictogramme": "un logo ou un pictogramme",
    },
    "famille": {
        "pompe centrifuge": "une pompe centrifuge avec son moteur",
        "convoyeur à bande": "un convoyeur à bande transporteuse",
    },
    "état visible": {
        "normal": "un équipement en bon état",
        "voyant allumé": "des voyants rouges et orange allumés",
        "fuite ou corrosion": "une fuite d'eau ou de la rouille",
        "pièce endommagée": "une pièce cassée ou déchirée",
        "non applicable": "un document ou un dessin sans équipement réel",
    },
}
COMPOSANTS = {
    "garniture mécanique": r"garnitures?\s*mecaniques?", "roulement": r"roulements?|paliers?", "roue": r"\broues?\b|impulseur",
    "accouplement": r"accouplements?", "moteur": r"moteurs?", "joint": r"joints?\b", "vanne": r"vannes?|robinets?",
    "bande": r"\bbandes?\b|courroies?", "rouleau": r"rouleaux?", "tambour": r"tambours?", "racleur": r"racleurs?",
    "tendeur": r"tendeurs?", "réducteur": r"reducteurs?", "arrêt d'urgence": r"arrets?\s*d.?urgence", "antidévireur": r"antidevireur",
}
SUJETS = {
    "sécurité": r"securite|consign|danger|protection individuelle", "caractéristiques": r"debit nominal|largeur de bande|puissance moteur",
    "maintenance préventive": r"graissage|preventive|controler", "panne": r"symptome|cause probable|\bpanne|defaut|dysfonctionnement",
}
_ID = re.compile(r"\b(PC|CB)[\s\-_]?(\d{3})\b", re.I)
_CODE = re.compile(r"\b([PC]\d{2})\b")


def sans_accents(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


def equipements(texte: str) -> list[str]:
    return sorted({f"{a.upper()}-{n}" for a, n in _ID.findall(texte)})


def labels_texte(texte: str) -> dict[str, list[str]]:
    plat = sans_accents(texte)
    trouves = {
        "équipement": equipements(texte),
        "code panne": sorted(set(_CODE.findall(texte))),
        "composant": [v for v, motif in COMPOSANTS.items() if re.search(motif, plat)],
        "sujet": [v for v, motif in SUJETS.items() if re.search(motif, plat)],
    }
    return {cle: valeurs for cle, valeurs in trouves.items() if valeurs}


@lru_cache(maxsize=1)
def _vecteurs_vocabulaire():
    return {cle: (list(v), np.array([modeles.vecteur_texte_clip(p) for p in v.values()]))
            for cle, v in VOCABULAIRE_IMAGE.items()}


def labels_image(image: Image.Image, texte_lu: str = "") -> tuple[dict[str, list[str]], dict[str, float], list[float]]:
    """Labels proposés par CLIP (équipement et code viennent de l'OCR), confiance et vecteur CLIP."""
    v = np.array(modeles.vecteur_image(image))
    labels, confiance = {}, {}
    for cle, (valeurs, vecteurs) in _vecteurs_vocabulaire().items():
        p = np.exp(100 * (vecteurs @ v - (vecteurs @ v).max()))
        i = int(p.argmax())
        labels[cle], confiance[cle] = [valeurs[i]], round(float(p[i] / p.sum()), 2)
    lus = labels_texte(texte_lu)
    labels.update({c: lus[c] for c in ("équipement", "code panne") if c in lus})
    return labels, confiance, v.tolist()


def regrouper(valeurs: dict[str, dict[str, int]], seuil: float = 0.76) -> dict[tuple[str, str], str]:
    """Pour chaque clé, remplace les valeurs de sens voisin par la plus fréquente.

    `valeurs` : clé -> {valeur : nombre d'usages}. Les identifiants (avec un chiffre)
    ne sont jamais fusionnés : P01 et P02 se ressemblent mais sont deux pannes.
    Sans mot commun, il faut une ressemblance très forte : « rouleau » n'est pas « roulement ».
    """
    def meme_sens(a: str, b: str, score: float) -> bool:
        communs = {m for m in re.findall(r"\w{4,}", sans_accents(a))} & {m for m in re.findall(r"\w{4,}", sans_accents(b))}
        return score >= (seuil if communs else 0.92)

    fusion = {}
    for cle, comptes in valeurs.items():
        mots = sorted((m for m in comptes if not re.search(r"\d", m)), key=lambda m: (-comptes[m], m))
        if len(mots) < 2:
            continue
        v = np.array(modeles.vecteurs_texte(mots))
        gardes: list[int] = []
        for i, mot in enumerate(mots):
            proche = max(gardes, key=lambda g: float(v[g] @ v[i]), default=None)
            if proche is not None and meme_sens(mots[proche], mot, float(v[proche] @ v[i])):
                fusion[(cle, mot)] = mots[proche]
            else:
                gardes.append(i)
    return fusion


def aplatir(labels: dict[str, list[str]]) -> list[str]:
    """Forme « clé:valeur » utilisée par le filtre de Qdrant."""
    return [f"{c}:{v}" for c, vs in labels.items() for v in vs]
