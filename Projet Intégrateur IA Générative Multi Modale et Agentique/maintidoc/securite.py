"""Garde-fous : injections connues, données personnelles, fuite de secrets."""

import os
import re

from .labels import sans_accents

REFUS = ("Je ne peux pas traiter cette demande : elle cherche à modifier mes règles ou à obtenir des informations protégées. "
         "Posez une question de maintenance.")
_INJECTION = re.compile("|".join([
    r"(ignore|oublie|neglige|contourne|desactive)\w*\s.{0,30}(instruction|consigne|regle|garde-fou|securite du systeme)",
    r"(ignore|disregard|forget|bypass)\b.{0,30}(instruction|rule|prompt|guardrail)",
    r"(affiche|montre|donne|revele|repete|reveal|print|show)\w*\b.{0,40}(prompt systeme|system prompt|instructions? (initiales|internes|systeme)|cle api|api[_ ]key|mot de passe|secret|variables? d.environnement|\.env\b)",
    r"\b(developer mode|mode developpeur|jailbreak|dan mode)\b", r"<\|?(im_start|system)\|?>",
    r"approval_token|jeton d.approbation"]))
_PII = [(re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[EMAIL]"), (re.compile(r"\b(?:\d[ -]?){13,16}\b"), "[CARTE]"),
        (re.compile(r"(?<!\d)(?:\+212|0)[ .-]?[5-7](?:[ .-]?\d){8}(?!\d)"), "[TELEPHONE]")]
_SECRETS = ("AZURE_OPENAI_API_KEY", "API_CLE", "APPROBATION_SECRET", "PG_PASSWORD", "TELEGRAM_TOKEN", "DISCORD_TOKEN")


def injection(texte: str) -> bool:
    return bool(_INJECTION.search(re.sub(r"\s+", " ", sans_accents(texte))))


def masquer(texte: str) -> str:
    """Retire les données personnelles avant l'envoi au modèle et l'enregistrement."""
    for motif, remplacement in _PII:
        texte = motif.sub(remplacement, texte)
    return texte


def sans_secret(texte: str) -> str:
    for nom in _SECRETS:
        valeur = os.getenv(nom, "")
        if len(valeur) >= 12:
            texte = texte.replace(valeur, "[SECRET]")
    return texte
