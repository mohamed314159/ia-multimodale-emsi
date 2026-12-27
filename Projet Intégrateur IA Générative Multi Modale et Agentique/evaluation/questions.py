"""Questions dont la bonne réponse est connue, construites à partir du catalogue."""

from maintidoc.catalogue import EQUIPEMENTS

_SPEC = ["Quelle est la valeur « {c} » de {id} ?", "{c} sur {id} ?", "Je cherche {c} pour l'équipement {id}",
         "Sur la {m} ({id}), {c} : combien ?", "Donne-moi {c} de {id} selon le manuel"]
_PANNE = {
    "cause": ["Quelle est la cause probable du code {code} sur {id} ?", "{id} : {symptome}, d'où ça vient ?",
              "Pourquoi {id} présente ce défaut : {symptome} ?", "Origine du défaut {code} de {id}"],
    "action": ["Que faire si {id} affiche {code} ?", "Comment corriger ceci sur {id} : {symptome} ?",
               "Quelle action corrective pour {code} sur {id} ?", "{id}, {symptome} : comment réparer ?"],
    "piece": ["Quelle pièce de rechange pour {code} sur {id} ?", "Référence de la pièce à commander pour {id} : {symptome}",
              "Référence de rechange du défaut {code}, {id}"],
    "voyant": ["Quel voyant s'allume pour le code {code} de {id} ?", "État du voyant pour {code} sur {id} ?",
               "{id} : {symptome}, quel voyant correspond ?"],
}
_SEMANTIQUE = ["Que signifie le code {code} ?", "J'ai ce problème : {symptome}. Que dit la documentation ?", "Quel équipement a pour défaut : {symptome} ?"]


def questions() -> list[dict]:
    """Chaque question porte son équipement et les termes que le bon passage doit contenir."""
    sortie = []
    def ajouter(texte, e, attendu, preuve, genre):
        sortie.append({"question": texte, "equipement": e["id"], "attendu": attendu, "preuve": preuve, "genre": genre})
    for e in EQUIPEMENTS:
        for cle, valeur in e["specs"].items():
            for g in _SPEC:
                ajouter(g.format(c=cle.lower(), id=e["id"], m=e["modele"]), e, valeur, [cle, valeur], "caractéristique")
        for code, voyant, symptome, cause, action, piece in e["pannes"]:
            valeurs = {"cause": cause, "action": action, "piece": piece, "voyant": voyant}
            for quoi, gabarits in _PANNE.items():
                for g in gabarits:
                    ajouter(g.format(code=code, id=e["id"], symptome=symptome), e, valeurs[quoi], [code, valeurs[quoi]], quoi)
            for g in _SEMANTIQUE:
                ajouter(g.format(code=code, symptome=symptome), e, symptome, [code, symptome], "sans équipement")
    return sortie


def _plat(t: str) -> str:
    from maintidoc.labels import sans_accents
    return " ".join(sans_accents(t).split())


def contient(texte: str, termes: list[str]) -> bool:
    plat = _plat(texte)
    return all(_plat(t) in plat for t in termes)


def pertinent(m: dict, q: dict) -> int:
    """2 : le passage prouve la réponse ; 1 : bon équipement et bon code ; 0 sinon."""
    if q["equipement"] not in m["equipement"]:
        return 0
    if contient(f"{m['section']} {m['texte']}", q["preuve"]):  # le code est souvent dans le titre de section
        return 2
    return 1 if q["preuve"][0] in m["labels"].get("code panne", []) else 0
