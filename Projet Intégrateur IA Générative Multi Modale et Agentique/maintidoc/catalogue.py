"""Équipements fictifs de démonstration : source unique des documents générés,
de l'historique en base et des réponses attendues de l'évaluation."""

FAMILLES = {"pompes centrifuges": "Pompe centrifuge", "convoyeurs a bande": "Convoyeur à bande"}


def _e(famille, id_, modele, zone, specs, pannes):
    return {"famille": famille, "id": id_, "modele": modele, "zone": zone, "specs": specs, "pannes": pannes}


# Une panne : (code, voyant, symptôme, cause probable, action, pièce)
_P, _C = "pompes centrifuges", "convoyeurs a bande"
EQUIPEMENTS = [
    _e(_P, "PC-101", "Hydra 50", "Station de pompage A",
       {"Débit nominal": "50 m3/h", "Pression de service": "4,5 bar", "Puissance moteur": "11 kW",
        "Vitesse": "2900 tr/min", "Graissage des roulements": "toutes les 2000 h", "Couple de serrage du corps": "45 N.m"},
       [("P01", "rouge fixe", "fuite au niveau de l'arbre", "garniture mécanique usée", "remplacer la garniture mécanique", "GM-50"),
        ("P02", "orange clignotant", "bruit de graviers et débit instable", "cavitation à l'aspiration", "ouvrir la vanne d'aspiration et nettoyer la crépine", "CR-50")]),
    _e(_P, "PC-102", "Hydra 80", "Station de pompage B",
       {"Débit nominal": "80 m3/h", "Pression de service": "6 bar", "Puissance moteur": "18,5 kW",
        "Vitesse": "2900 tr/min", "Graissage des roulements": "toutes les 1500 h", "Couple de serrage du corps": "60 N.m"},
       [("P11", "orange fixe", "température du palier supérieure à 85 °C", "manque de graisse dans le palier", "graisser le palier et contrôler l'alignement", "RL-80"),
        ("P12", "rouge clignotant", "déclenchement du relais thermique", "surcharge du moteur", "mesurer l'intensité et libérer la roue", "RT-32")]),
    _e(_P, "PC-103", "Aqua 30", "Circuit de refroidissement",
       {"Débit nominal": "30 m3/h", "Pression de service": "3 bar", "Puissance moteur": "5,5 kW",
        "Vitesse": "1450 tr/min", "Graissage des roulements": "toutes les 3000 h", "Couple de serrage du corps": "35 N.m"},
       [("P21", "orange clignotant", "vibrations supérieures à 7 mm/s", "désalignement de l'accouplement", "réaligner l'accouplement au comparateur", "AC-30"),
        ("P22", "rouge fixe", "absence de débit au refoulement", "pompe désamorcée", "réamorcer la pompe et purger l'air", "JT-30")]),
    _e(_P, "PC-104", "Chimio 25", "Atelier de dosage",
       {"Débit nominal": "25 m3/h", "Pression de service": "5 bar", "Puissance moteur": "7,5 kW",
        "Vitesse": "2900 tr/min", "Graissage des roulements": "toutes les 1000 h", "Couple de serrage du corps": "40 N.m"},
       [("P31", "rouge clignotant", "corrosion et suintement du corps", "joint incompatible avec le produit", "monter un joint en PTFE", "JP-25"),
        ("P32", "orange fixe", "baisse progressive de la pression", "roue érodée", "contrôler et remplacer la roue", "RO-25")]),
    _e(_C, "CB-201", "Trans 600", "Ligne d'emballage 1",
       {"Largeur de bande": "600 mm", "Vitesse de bande": "0,8 m/s", "Charge maximale": "120 kg/m",
        "Puissance moteur": "3 kW", "Tension de bande": "1,5 %", "Contrôle des rouleaux": "tous les mois"},
       [("C01", "orange clignotant", "déport de la bande vers la gauche", "rouleau de renvoi désaligné", "régler les tendeurs du rouleau de renvoi", "TE-60"),
        ("C02", "rouge fixe", "arrêt immédiat du convoyeur", "arrêt d'urgence à câble déclenché", "supprimer la cause puis réarmer le câble", "AU-01")]),
    _e(_C, "CB-202", "Trans 800", "Ligne d'emballage 2",
       {"Largeur de bande": "800 mm", "Vitesse de bande": "1,2 m/s", "Charge maximale": "200 kg/m",
        "Puissance moteur": "5,5 kW", "Tension de bande": "2 %", "Contrôle des rouleaux": "tous les 15 jours"},
       [("C11", "orange fixe", "patinage de la bande sur le tambour", "tension de bande insuffisante", "retendre la bande à la valeur nominale", "TB-80"),
        ("C12", "rouge clignotant", "échauffement du réducteur", "niveau d'huile trop bas", "compléter l'huile du réducteur", "HR-220")]),
    _e(_C, "CB-203", "Incline 400", "Alimentation du silo",
       {"Largeur de bande": "400 mm", "Vitesse de bande": "0,5 m/s", "Charge maximale": "80 kg/m",
        "Puissance moteur": "2,2 kW", "Tension de bande": "1,8 %", "Contrôle des rouleaux": "toutes les 3 semaines"},
       [("C21", "rouge fixe", "recul de la bande à l'arrêt", "antidévireur usé", "remplacer l'antidévireur", "AD-40"),
        ("C22", "orange clignotant", "accumulation de produit sous la bande", "racleur usé", "remplacer la lame du racleur", "RA-40")]),
    _e(_C, "CB-204", "Lourd 1000", "Quai d'expédition",
       {"Largeur de bande": "1000 mm", "Vitesse de bande": "0,6 m/s", "Charge maximale": "350 kg/m",
        "Puissance moteur": "11 kW", "Tension de bande": "2,2 %", "Contrôle des rouleaux": "toutes les semaines"},
       [("C31", "orange fixe", "grincement régulier d'un rouleau", "roulement de rouleau grippé", "remplacer le rouleau porteur", "RP-100"),
        ("C32", "rouge clignotant", "déchirure en bord de bande", "frottement contre le châssis", "réparer la bande et recentrer", "KB-100")]),
]
PAR_ID = {e["id"]: e for e in EQUIPEMENTS}
