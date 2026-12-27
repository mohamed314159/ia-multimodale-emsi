# Bots Telegram et Discord

Les deux bots appellent la même API que Streamlit. Le format change : boutons sous le message pour Telegram, commandes `/` et boutons pour Discord. Les messages longs sont coupés à la limite de chaque plateforme.

**Accès.** Seuls les identifiants listés dans `TELEGRAM_AUTORISES` et `DISCORD_AUTORISES` sont servis. Une personne refusée voit son identifiant : l'ajouter dans `.env`, séparé par une virgule, puis relancer le bot.

**Commandes.** `/start`, `/ask`, `/analyze`, `/history`, `/problems`, `/tickets`, `/create_ticket`, `/approve`, `/cancel`, `/new`.
