"""Bot Telegram.

    uv run python -m bots.telegram_bot
"""

import asyncio
import io
import logging
import os

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ChatAction
from telegram.ext import Application, CallbackQueryHandler, ContextTypes, MessageHandler, filters

from .commun import Assistant, autorises, decouper

logging.basicConfig(level=logging.WARNING)
assistant = Assistant("telegram")


async def envoyer(message, r: dict) -> None:
    boutons = []
    if r.get("brouillon"):
        boutons = [[InlineKeyboardButton("Approuver", callback_data="approve"), InlineKeyboardButton("Refuser", callback_data="cancel")]]
    else:
        boutons = [[InlineKeyboardButton(f"Générer le ticket n°{p['id']} : {p['titre']}"[:60], callback_data=f"create_ticket {p['id']}")]
                   for p in r.get("problemes", []) if not p.get("ticket_id")]
    parts = decouper(r["texte"].replace("**", ""), 4000)
    for i, part in enumerate(parts):
        await message.reply_text(part, reply_markup=InlineKeyboardMarkup(boutons) if boutons and i == len(parts) - 1 else None)
    for nom, contenu in r.get("images", []):
        await message.reply_photo(io.BytesIO(contenu), caption=nom[:1000])


def permis(update: Update) -> bool:
    return str(update.effective_user.id) in autorises("TELEGRAM_AUTORISES")


async def recevoir(update: Update, contexte: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if not permis(update):
        # L'identifiant est affiché pour que le propriétaire puisse l'ajouter à TELEGRAM_AUTORISES
        await message.reply_text(f"Accès non autorisé. Votre identifiant : {update.effective_user.id}")
        return
    texte, photo = (message.text or message.caption or "").strip(), None
    if message.photo:
        fichier = await message.photo[-1].get_file()
        photo = ("photo.jpg", bytes(await fichier.download_as_bytearray()))
    nom, reste = "ask", texte
    if texte.startswith("/"):
        nom, _, reste = texte[1:].partition(" ")
        nom = nom.split("@")[0].lower()
    await message.reply_chat_action(ChatAction.TYPING)
    await envoyer(message, await asyncio.to_thread(assistant.commande, str(update.effective_user.id), nom, reste, photo))


async def bouton(update: Update, contexte: ContextTypes.DEFAULT_TYPE) -> None:
    clic = update.callback_query
    await clic.answer()
    if not permis(update):
        return
    await clic.edit_message_reply_markup(None)  # évite un double clic
    nom, _, reste = clic.data.partition(" ")
    await envoyer(clic.message, await asyncio.to_thread(assistant.commande, str(update.effective_user.id), nom, reste))


def main() -> None:
    jeton = os.getenv("TELEGRAM_TOKEN")
    if not jeton:
        raise SystemExit("TELEGRAM_TOKEN est vide dans .env : créez le bot avec @BotFather.")
    app = Application.builder().token(jeton).build()
    app.add_handler(MessageHandler((filters.TEXT | filters.PHOTO) & filters.UpdateType.MESSAGE, recevoir))
    app.add_handler(CallbackQueryHandler(bouton))
    print("Bot Telegram démarré")
    app.run_polling(allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    main()
