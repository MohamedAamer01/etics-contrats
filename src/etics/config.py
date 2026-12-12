"""Configuration centralisée (lue depuis les variables d'environnement / .env)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

try:  # python-dotenv est optionnel
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

DB_PATH = Path(os.getenv("ETICS_DB_PATH", ROOT / "data" / "etics.db"))
SCHEMA_PATH = ROOT / "sql" / "schema.sql"

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY", "")

# Fournisseur du LLM : "anthropic" (Claude) ou "gemini" (Google)
LLM_PROVIDER = os.getenv("ETICS_LLM_PROVIDER", "anthropic").strip().lower()
DEFAULT_MODELS = {"anthropic": "claude-sonnet-5-5", "gemini": "gemini-flash-latest"}
API_KEYS = {"anthropic": ANTHROPIC_API_KEY, "gemini": GEMINI_API_KEY}
KEY_NAMES = {"anthropic": "ANTHROPIC_API_KEY", "gemini": "GEMINI_API_KEY"}
LLM_MODEL = os.getenv("ETICS_LLM_MODEL") or DEFAULT_MODELS.get(LLM_PROVIDER, "")
LLM_API_KEY = API_KEYS.get(LLM_PROVIDER, "")

# Taille maximale d'un morceau envoyé au LLM (en caractères)
MAX_CHUNK_CHARS = int(os.getenv("ETICS_MAX_CHUNK_CHARS", "3000"))
# Seuil de risk_score au-dessus duquel un document est déclaré toxique
TOXIC_THRESHOLD = float(os.getenv("ETICS_TOXIC_THRESHOLD", "30"))
