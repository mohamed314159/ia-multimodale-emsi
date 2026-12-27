# Backend intégré et gestion des identités

- Une clé d'API ouvre une session de 12 heures. Chaque appel suivant porte le jeton de session.
- Chaque client a son identité : `technicien`, `telegram-<id>`, `discord-<id>`. Les conversations et les brouillons ne se mélangent pas.
- Limite : 30 questions par minute et par identité, 15 Mo par fichier.
