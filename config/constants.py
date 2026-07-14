"""
Application configuration settings
"""

import os
from dotenv import load_dotenv

load_dotenv()

# APPLICATION SETTINGS
APP_NAME = "Agentic Content Studio"
APP_VERSION = "1.0.0"
ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
HOST = "0.0.0.0"
PORT = 8000
DEBUG = True
RELOAD = True

# Base Directories
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUTPUT_DIR = os.path.join(DATA_DIR, "outputs")
DB_DIR = os.path.join(DATA_DIR, "db")
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
os.makedirs(DB_DIR, exist_ok=True)

AUDIO_SUBDIR = "audio"

# Database Paths 
CHECKPOINTS_DB_PATH = os.path.join(DB_DIR, "checkpoints.db")
RUNS_DB_PATH = os.path.join(DB_DIR, "runs.db")

# Fonts (place actual font files inside assets/fonts)
FONT_DIR = os.path.join(ASSETS_DIR, "fonts")
THUMBNAIL_FONT_PATH = os.path.join(FONT_DIR, "arialbd.ttf")
CAPTION_FONT_PATH = os.path.join(FONT_DIR, "segoeuib.ttf")
WATERMARK_FONT_PATH = os.path.join(FONT_DIR, "OpenSans-SemiBold.ttf")

# Character Assets
CHARACTERS_DIR = os.path.join(ASSETS_DIR, "characters")

# LLM / Model Config
GROQ_MODEL_NAME = "openai/gpt-oss-120b"
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
DEFAULT_TEMPERATURE = 0.3
DEFAULT_MAX_TOKENS = 3000

# TTS Config
TTS_VOICE = "en-IN-NeerjaExpressiveNeural"

# Visual Agent Config (Pexels)
PEXELS_API_KEY = os.getenv("PEXELS_API_KEY")
PEXELS_URL = "https://api.pexels.com/v1/search"

# YouTube Upload Config
YOUTUBE_SCOPES = ['https://www.googleapis.com/auth/youtube.upload']
YOUTUBE_CLIENT_SECRET_FILE = os.path.join(BASE_DIR, "client_secret.json")
YOUTUBE_TOKEN_FILE = os.path.join(BASE_DIR, "token.pickle")
UPLOAD_ENABLED = os.getenv("UPLOAD_ENABLED", "false").lower() == "true"

# Video Config
VIDEO_FPS = int(os.getenv("VIDEO_FPS", "24"))
VIDEO_CODEC = "libx264"
AUDIO_CODEC = "aac"
VIDEO_PRESET = "ultrafast"
VIDEO_THREADS = 4
WATERMARK_TEXT = "Agentic Content Studio"

# Logging
LOG_DIRECTORY = os.path.join(BASE_DIR, "logs")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")