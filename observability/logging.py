"""
Logging for application events
"""
import logging
from pathlib import Path
import sys
from config.constants import LOG_DIRECTORY, LOG_LEVEL

Path(LOG_DIRECTORY).mkdir(exist_ok=True)

numeric_level = getattr(logging, LOG_LEVEL.upper(), logging.INFO)

logging.basicConfig(
    level=numeric_level,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(f"{LOG_DIRECTORY}/studio.log", encoding='utf-8')
    ]
)

for noisy_logger in ("ddgs", "primp", "httpx", "httpcore", "urllib3"):
    logging.getLogger(noisy_logger).setLevel(logging.WARNING)
    
logger = logging.getLogger("studio")

def get_logger():
    return logger