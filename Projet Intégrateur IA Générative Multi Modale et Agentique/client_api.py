"""Petit client de l'API, partagé par Streamlit, les bots et les tests."""

import os

import httpx
from dotenv import load_dotenv

load_dotenv()


class ErreurAPI(Exception):
    pass


class ClientAPI:
    def __init__(self, utilisateur: str, canal: str = "web"):
        self.utilisateur, self.canal, self.jeton = utilisateur, canal, ""
        self.http = httpx.Client(base_url=os.getenv("API_URL", "http://127.0.0.1:8000"), timeout=180)

    def _ouvrir(self):
        r = self.http.post("/sessions", json={"utilisateur": self.utilisateur}, headers={"X-Cle-API": os.getenv("API_CLE", "")})
        if r.status_code != 200:
            raise ErreurAPI("Clé d'API refusée : relancez scripts/preparer_env.py puis l'API")
        self.jeton = r.json()["jeton"]

    def brut(self, methode: str, chemin: str, **options) -> httpx.Response:
        try:
            for essai in range(2):
                if not self.jeton:
                    self._ouvrir()
                r = self.http.request(methode, chemin, headers={"Authorization": f"Bearer {self.jeton}"}, **options)
                if r.status_code != 401:
                    break
                self.jeton = ""
        except httpx.TransportError as erreur:
            raise ErreurAPI(f"API injoignable ({type(erreur).__name__}) : est-elle démarrée ?") from None
        if r.is_error:
            try:
                detail = r.json()["detail"]
            except Exception:
                detail = r.text[:200]
            raise ErreurAPI(detail if isinstance(detail, str) else "Valeur refusée : vérifiez les champs")
        return r

    def __call__(self, methode: str, chemin: str, **options):
        return self.brut(methode, chemin, **options).json()

    def chat(self, question: str, fil: str = "", photo: tuple[str, bytes] | None = None) -> dict:
        return self("POST", "/chat", data={"question": question, "fil": fil, "canal": self.canal},
                    files={"photo": photo} if photo else None)
