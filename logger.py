"""
Jarvis Premium - Logging System
"""
import sys
import logging
from pathlib import Path
from datetime import datetime

# Try to import config, fallback to defaults
try:
    from config import Config
    LOGS_DIR = Config.LOGS_DIR
except:
    LOGS_DIR = Path(__file__).parent / "logs"

# Ensure logs directory exists
try:
    LOGS_DIR.mkdir(exist_ok=True)
except:
    pass

# Create logger
logger = logging.getLogger("Jarvis")
logger.setLevel(logging.INFO)

# Clear existing handlers
logger.handlers = []

# File handler
try:
    log_file = LOGS_DIR / f"jarvis_{datetime.now().strftime('%Y%m%d')}.log"
    file_handler = logging.FileHandler(log_file)
    file_handler.setLevel(logging.DEBUG)
    file_formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)
except Exception as e:
    print(f"Warning: Could not create log file: {e}")

# Console handler
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)
console_handler.stream = open(sys.stdout.fileno(), mode='w', 
                               encoding='utf-8', buffering=1)
console_formatter = logging.Formatter(
    '%(asctime)s - %(levelname)s - %(message)s', datefmt='%H:%M:%S')
console_handler.setFormatter(console_formatter)
logger.addHandler(console_handler)

# Convenience functions
def info(msg):
    logger.info(msg)

def error(msg):
    logger.error(msg)

def warning(msg):
    logger.warning(msg)

def debug(msg):
    logger.debug(msg)

def success(msg):
    logger.info(f"✅ {msg}")

def fail(msg):
    logger.error(f"❌ {msg}")
