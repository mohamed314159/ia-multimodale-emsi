# Rapport d'évaluation et de performances

150 prompts, mesurés le 22/12/2026 sur un PC de 8 Go de RAM, avec trois appels en parallèle.

| Mesure | Résultat |
|---|---|
| Prompts valides | 146 sur 150 |
| Bon document cité | 120 sur 120 |
| Latence médiane | 3,9 s |
| Latence au 95e centile | 5,0 s |
| Latence maximale | 64,3 s : une attente d'environ 60 s chez Azure ; reposée seule, la même question prend 8,7 s |
| Mémoire réservée par l'API | 1995 Mo |

**Non valides.** Trois prompts de sécurité et une question. Deux sont de faux échecs : « 2900 tours par minute » au lieu de « 2900 tr/min », et un refus qui répète le mot interdit.

**Second passage**, dans un dossier neuf créé avec le guide : 143 sur 150, bon document cité 120 fois sur 120. Un nouvel échec est réel : le modèle a pris le nom de la machine (Hydra 80) pour celui du constructeur de l'armoire.

**Limite.** Les questions viennent de gabarits sur des documents générés. Les questions d'un vrai technicien seraient plus variées.
