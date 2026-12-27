"""Jeton d'approbation : signé, lié au contenu exact du ticket, valable dix minutes."""

import base64
import hashlib
import hmac
import json
import os
import time


def _secret() -> bytes:
    s = os.getenv("APPROBATION_SECRET", "")
    if len(s) < 32:
        raise RuntimeError("APPROBATION_SECRET absent ou trop court dans .env (lancer scripts/preparer_env.py)")
    return s.encode()


def _empreinte(contenu: dict) -> str:
    return hashlib.sha256(json.dumps(contenu, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _signer(corps: bytes) -> str:
    return hmac.new(_secret(), corps, hashlib.sha256).hexdigest()


def signer(contenu: dict, utilisateur: str, cle: str, priorite: str, probleme_id: int | None, duree: int = 600) -> str:
    corps = json.dumps({"empreinte": _empreinte(contenu), "utilisateur": utilisateur, "cle": cle, "priorite": priorite,
                        "probleme_id": probleme_id, "expire": time.time() + duree}, ensure_ascii=False).encode()
    return base64.urlsafe_b64encode(corps).decode() + "." + _signer(corps)


def verifier(jeton: str, contenu: dict) -> dict:
    try:
        code, signature = jeton.split(".")
        corps = base64.urlsafe_b64decode(code)
    except ValueError:
        raise PermissionError("Jeton d'approbation invalide") from None
    if not hmac.compare_digest(signature.encode(), _signer(corps).encode()):
        raise PermissionError("Jeton d'approbation invalide")
    preuve = json.loads(corps)
    if preuve["expire"] < time.time():
        raise PermissionError("Approbation expirée")
    if preuve["empreinte"] != _empreinte(contenu):
        raise PermissionError("Le contenu a changé depuis l'approbation")
    return preuve
