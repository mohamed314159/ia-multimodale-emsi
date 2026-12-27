"""Configuration centrale, lue depuis le fichier .env."""

import os
from pathlib import Path

from dotenv import load_dotenv

RACINE = Path(__file__).resolve().parent.parent
load_dotenv(RACINE / ".env")

# --- Dossiers : une famille d'équipements = un dossier de data/ ---
DATA = Path(os.getenv("DATA_DIR", RACINE / "data"))
INITIAL, CONVERSION, DECOUPE = "document initial", "conversion", "document decoupe"
MODELES = Path(os.getenv("MODELES_DIR", RACINE / "modeles"))

# --- Modèle de chat et de vision : "azure" ou "ollama" (Qwen2.5-VL, poids ouverts) ---
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "azure").lower()
AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
AZURE_OPENAI_API_KEY = os.getenv("AZURE_OPENAI_API_KEY")
AZURE_OPENAI_DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4.1-mini")
AZURE_OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2024-12-01-preview")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen2.5:7b")
VISION_MODEL = os.getenv("VISION_MODEL", "qwen2.5vl:3b")

# --- Qdrant : vecteurs et métadonnées filtrables ---
QDRANT_URL = os.getenv("QDRANT_URL", "http://127.0.0.1:6333")
COLLECTION_TEXTE, COLLECTION_IMAGE = "maintidoc_texte", "maintidoc_image"
DIM_TEXTE, DIM_IMAGE = 1024, 512

# --- PostgreSQL : historique, problèmes, tickets, mémoire de l'agent ---
PG_DSN = "postgresql://{}:{}@{}:{}/{}".format(
    os.getenv("PG_USER", "postgres"), os.getenv("PG_PASSWORD", "postgres"),
    os.getenv("PG_HOST", "127.0.0.1"), os.getenv("PG_PORT", "5434"),
    os.getenv("PG_DATABASE", "maintidoc"))
