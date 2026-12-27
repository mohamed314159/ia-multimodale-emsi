# Brouillons, validation humaine et contrôle d'accès

- Sous le chat, deux listes : problèmes perçus par l'IA, problèmes ajoutés par le technicien. Chaque problème a un bouton « Générer le ticket ».
- Le brouillon peut être approuvé, corrigé, réécrit ou refusé.
- L'approbation produit un jeton signé, valable dix minutes, lié au contenu exact et à l'utilisateur. Le serveur MCP refuse tout autre contenu.
- Un problème ne donne qu'un ticket. Deux textes de même sens sur le même équipement sont traités comme des doublons ; le plus ancien est gardé.
- Problèmes et tickets se suppriment avec un bouton.
- Pas de rôles : seul le technicien utilise l'application. L'API demande quand même une clé et une session.
