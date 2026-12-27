"""Bot Discord : commandes slash et messages privés.

    uv run python -m bots.discord_bot
"""

import asyncio
import io
import os

import discord
from discord import app_commands

from .commun import Assistant, autorises, decouper

assistant = Assistant("discord")
intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)
arbre = app_commands.CommandTree(client)


def permis(utilisateur) -> bool:
    return str(utilisateur.id) in autorises("DISCORD_AUTORISES")


class Boutons(discord.ui.View):
    def __init__(self, choix: list[tuple[str, str, discord.ButtonStyle]]):
        super().__init__(timeout=900)
        for libelle, commande, style in choix:
            b = discord.ui.Button(label=libelle[:80], style=style)
            b.callback = self._action(commande)
            self.add_item(b)

    def _action(self, commande: str):
        async def clic(interaction: discord.Interaction):
            if not permis(interaction.user):
                await interaction.response.send_message("Accès non autorisé.", ephemeral=True)
                return
            await interaction.response.edit_message(view=None)
            nom, _, reste = commande.partition(" ")
            await envoyer(interaction.followup.send, await asyncio.to_thread(assistant.commande, str(interaction.user.id), nom, reste))
        return clic


async def envoyer(envoi, r: dict) -> None:
    if r.get("brouillon"):
        choix = [("Approuver", "approve", discord.ButtonStyle.success), ("Refuser", "cancel", discord.ButtonStyle.danger)]
    else:
        choix = [(f"Générer le ticket n°{p['id']} : {p['titre']}", f"create_ticket {p['id']}", discord.ButtonStyle.primary)
                 for p in r.get("problemes", []) if not p.get("ticket_id")]
    parts = decouper(r["texte"], 1900)
    for i, part in enumerate(parts):
        options = {}
        if i == len(parts) - 1:
            if choix:
                options["view"] = Boutons(choix)
            if r.get("images"):
                options["files"] = [discord.File(io.BytesIO(c), filename=f"image{n}.png", description=nom[:100]) for n, (nom, c) in enumerate(r["images"], 1)]
        await envoi(part, **options)


async def _repondre(interaction: discord.Interaction, nom: str, reste: str = "", photo: discord.Attachment | None = None) -> None:
    if not permis(interaction.user):
        await interaction.response.send_message(f"Accès non autorisé. Votre identifiant : {interaction.user.id}", ephemeral=True)
        return
    await interaction.response.defer(thinking=True)
    fichier = (photo.filename, await photo.read()) if photo else None
    await envoyer(interaction.followup.send, await asyncio.to_thread(assistant.commande, str(interaction.user.id), nom, reste, fichier))


def _simple(nom: str, description: str) -> None:
    async def action(interaction: discord.Interaction):
        await _repondre(interaction, nom)
    arbre.add_command(app_commands.Command(name=nom, description=description, callback=action))


for _nom, _description in [("start", "Afficher l'aide"), ("problems", "Problèmes perçus"), ("tickets", "Tickets ouverts"),
                           ("approve", "Approuver le brouillon"), ("cancel", "Refuser le brouillon"), ("new", "Nouvelle conversation")]:
    _simple(_nom, _description)


@arbre.command(name="ask", description="Interroger les documents")
async def ask(interaction: discord.Interaction, question: str):
    await _repondre(interaction, "ask", question)


@arbre.command(name="analyze", description="Analyser une photo")
async def analyze(interaction: discord.Interaction, photo: discord.Attachment, question: str = ""):
    await _repondre(interaction, "analyze", question, photo)


@arbre.command(name="history", description="Historique d'un équipement")
async def history(interaction: discord.Interaction, equipement: str):
    await _repondre(interaction, "history", equipement)


@arbre.command(name="create_ticket", description="Brouillon de ticket pour un problème")
async def create_ticket(interaction: discord.Interaction, probleme: int, equipement: str = ""):
    await _repondre(interaction, "create_ticket", f"{probleme} {equipement}")


@client.event
async def on_ready():
    await arbre.sync()
    print("Bot Discord démarré :", client.user)


@client.event
async def on_message(message: discord.Message):
    """En message privé, ou si le bot est mentionné, le message est traité comme dans le chat."""
    if message.author.bot or not (message.guild is None or client.user in message.mentions):
        return
    if not permis(message.author):
        await message.reply(f"Accès non autorisé. Votre identifiant : {message.author.id}")
        return
    photo = next(((a.filename, await a.read()) for a in message.attachments if (a.content_type or "").startswith("image/")), None)
    texte = message.content.replace(f"<@{client.user.id}>", "").strip()
    async with message.channel.typing():
        r = await asyncio.to_thread(assistant.commande, str(message.author.id), "ask", texte, photo)
    await envoyer(message.reply, r)


if __name__ == "__main__":
    if not os.getenv("DISCORD_TOKEN"):
        raise SystemExit("DISCORD_TOKEN est vide dans .env : créez le bot sur discord.com/developers.")
    client.run(os.environ["DISCORD_TOKEN"])
