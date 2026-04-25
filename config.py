import os
import sys
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

class Config:

    class Audio:
        STT_MODEL = "small"
        STT_DEVICE = "cpu"
        STT_COMPUTE = "int8"
        LISTEN_DURATION = 6
        WAKE_WORD = "jarvis"
        INTERRUPT_KEYWORDS = ["stop", "shut up", "quiet", "wait"]
        EXIT_KEYWORDS = ["goodbye", "that's all", "dismiss", "sleep", "go to sleep"]

    class TTS:
        LANG_CODE = "a"
        VOICE = "af_heart"
        SPEED = 1.2

    class LLM:
        GROQ_MODEL = "llama-3.1-8b-instant"
        LOCAL_MODEL = "qwen2.5:3b"
        MAX_TOKENS = 120
        TEMPERATURE = 0.7
        HISTORY_LIMIT = 6

    class Memory:
        ENABLED = True
        FILE_PATH = "data/jarvis_memory.json"
        MAX_ENTRIES = 100

    BASE_DIR = Path(__file__).parent
    CREDENTIALS_PATH = os.getenv("GOOGLE_CREDENTIALS_PATH", "credentials/google_credentials.json")
    LOGS_DIR = BASE_DIR / "logs"
    DATA_DIR = BASE_DIR / "data"

    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

    SYSTEM_PROMPT = """You are Jarvis — a sharp, direct voice AI assistant for Rohan.
    You speak OUT LOUD so respond in 1-2 short natural spoken sentences ONLY.
    Never output JSON, code, markdown or lists in your response.
    Never say "Certainly", "Of course", "Sure", "Absolutely".
    For math: just say the answer.
    For facts: one sentence.
    For goodbyes: one short farewell.
    If you don't know something current: say "Let me check" — don't make things up.
    Never repeat what you said in the previous message."""
    @classmethod
    def validate(cls):
        errors = []
        warnings = []
        try:
            cls.LOGS_DIR.mkdir(exist_ok=True)
            cls.DATA_DIR.mkdir(exist_ok=True)
        except Exception as e:
            errors.append(f"Failed to create directories: {e}")
        if not cls.GROQ_API_KEY:
            warnings.append("GROQ_API_KEY not set — will use local Ollama only")
        return {"errors": errors, "warnings": warnings}

    @classmethod
    def print_summary(cls):
        print("\n" + "=" * 50)
        print("JARVIS CONFIGURATION")
        print("=" * 50)
        print(f"STT Device : {cls.Audio.STT_DEVICE} ({cls.Audio.STT_COMPUTE})")
        print(f"TTS Voice  : {cls.TTS.VOICE}")
        print(f"Groq Key   : {'SET' if cls.GROQ_API_KEY else 'NOT SET (using Ollama)'}")
        print(f"Local Model: {cls.LLM.LOCAL_MODEL}")
        print("=" * 50 + "\n")