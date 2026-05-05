"""
JARVIS Configuration
Configuración centralizada para todos los módulos
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ============= PATHS =============
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
LOGS_DIR = PROJECT_ROOT / "logs"
MODELS_DIR = PROJECT_ROOT / "models"

for directory in [DATA_DIR, LOGS_DIR, MODELS_DIR]:
    directory.mkdir(exist_ok=True)

# ============= OLLAMA (CEREBRO) =============
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL_PRIMARY = os.getenv("OLLAMA_MODEL_PRIMARY", "qwen2.5:7b")
OLLAMA_MODEL_SECONDARY = os.getenv("OLLAMA_MODEL_SECONDARY", "deepseek-r1:7b")
OLLAMA_MODEL_VISION = os.getenv("OLLAMA_MODEL_VISION", "llava-phi3")   # modelo con visión
OLLAMA_TIMEOUT = 120

# ============= WHISPER (OÍDOS) =============
WHISPER_MODEL = "base"        # tiny, base, small, medium, large
WHISPER_DEVICE = "cuda"       # cuda o cpu
WHISPER_LANGUAGE = "es"

# ============= PIPER TTS (VOZ) =============
PIPER_VOICE = "es_ES-olea-medium"
PIPER_SPEED = 1.0

# ============= CHROMADB (MEMORIA) =============
CHROMADB_PATH = str(DATA_DIR / "chromadb")
CHROMADB_COLLECTION = "jarvis_memories"
MEMORY_MAX_HISTORY = 20

# ============= INTERFAZ (TUI) =============
INTERFACE_THEME = "dark"
INTERFACE_ACCENT_COLOR = "amber"

# ============= LOGGING =============
LOG_FILE = LOGS_DIR / "jarvis.log"
LOG_LEVEL = "INFO"

# ============= TOOLS PERMISSIONS =============
TOOLS_ALLOWED = {
    "file_read": True,
    "file_write": True,
    "shell_execute": True,
    "git_commands": True,
    "web_search": False,
}

# ============= CONTEXTO DEL USUARIO =============
USER_NAME = "Emiliano"
USER_PROJECTS = ["Filo", "GOTY"]
USER_TIMEZONE = "Europe/Madrid"

# ============= HARDWARE =============
HARDWARE = {
    "cpu": "AMD Ryzen 7 8845HS",
    "gpu": "NVIDIA RTX 4070",
    "gpu_vram_gb": 8,
    "ram_gb": 32,
}

# ============= API KEYS =============
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
OPENAI_API_KEY    = os.getenv("OPENAI_API_KEY", "")

# ============= FILO =============
FILO_URL         = os.getenv("FILO_URL", "")           # URL de producción, ej: https://filo.app
FILO_GITHUB_REPO = os.getenv("FILO_GITHUB_REPO", "")   # ej: emiur/filo
FILO_SUPABASE_URL = os.getenv("FILO_SUPABASE_URL", "")
FILO_SUPABASE_KEY = os.getenv("FILO_SUPABASE_KEY", "")  # service_role key
FILO_STRIPE_KEY  = os.getenv("FILO_STRIPE_KEY", "")    # sk_live_...

# ============= DEVELOPMENT =============
DEBUG = os.getenv("DEBUG", "False").lower() == "true"
DEV_MODE = os.getenv("DEV_MODE", "False").lower() == "true"
