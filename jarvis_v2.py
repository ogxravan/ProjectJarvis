import os
import threading
import json
import time
import requests
import numpy as np
import ollama
import sounddevice as sd
from faster_whisper import WhisperModel
from kokoro import KPipeline
from skill_router import SkillRouter
from skills.pc_control import handle_pc_command

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# ── Model loading ──────────────────────────────────────────────
print("Loading Jarvis brain...")

# CPU only — works on AMD GPU machines, no CUDA needed
STT = WhisperModel("base", device="cpu", compute_type="int8")
TTS = KPipeline(lang_code='a')
router = SkillRouter()
stop_speaking = threading.Event()

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

# ── Paths ──────────────────────────────────────────────────────
os.makedirs("memory", exist_ok=True)
MEMORY_FILE = "memory/followups.json"
LOG_FILE    = "memory/conversation_log.txt"

# ── System prompt ──────────────────────────────────────────────
YOUR_NAME = "Rohan"

SYSTEM_PROMPT = """You are Jarvis — a sharp, direct voice AI assistant.
You speak OUT LOUD so always respond in short natural spoken sentences.
Maximum 2 sentences. Never write essays.
Never say "I don't have access to the internet" or "I'm a static knowledge base".
Never say "Certainly", "Of course", "Sure", "Absolutely".

IMPORTANT: When web context is provided in the user message, use it to answer.
Treat it as real information and summarize it naturally in 1-2 spoken sentences.

For PC control ONLY output this JSON:
{"type":"skill","skill":"pc_control","action":"open_app","params":{"app_name":"APPNAME"}}

For everything else speak naturally in 1-2 short sentences."""
THINKING_PHRASES = [
    "On it.", "Give me a sec.", "Let me think.",
    "One moment.", "Working on it.", "Processing."
]

# ── Memory ─────────────────────────────────────────────────────
def load_memory():
    if os.path.exists(MEMORY_FILE):
        with open(MEMORY_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_memory(data: dict):
    with open(MEMORY_FILE, 'w') as f:
        json.dump(data, f, indent=2)

def log(role: str, message: str):
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(f"[{ts}] {role.upper()}: {message}\n")

# ── TTS ────────────────────────────────────────────────────────
def speak(text: str):
    stop_speaking.clear()
    print(f"\nJarvis: {text}")
    log("jarvis", text)
    gen = TTS(text, voice='af_heart', speed=1.15)
    for _, _, audio in gen:
        if stop_speaking.is_set():
            sd.stop()
            return
        sd.play(audio, samplerate=24000)
        sd.wait()

# ── STT ────────────────────────────────────────────────────────
def listen(seconds=6) -> str:
    print("\n[Listening...]")
    audio = sd.rec(int(seconds * 16000), samplerate=16000,
                   channels=1, dtype='float32')
    sd.wait()
    segs, _ = STT.transcribe(audio.flatten(), language="en")
    text = " ".join([s.text for s in segs]).strip()
    if text:
        print(f"You: {text}")
        log("you", text)
    return text

# ── LLM ────────────────────────────────────────────────────────
def think(user_input: str, history: list) -> tuple:
    import random
    thinking = random.choice(THINKING_PHRASES)
    print(f"\nJarvis: {thinking}")
    log("jarvis", thinking)

    history.append({"role": "user", "content": user_input})
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages += history[-6:]

    # Try Groq first (free cloud, much faster)
    if GROQ_API_KEY:
        try:
            resp = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {GROQ_API_KEY}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": "llama-3.1-8b-instant",
                    "messages": messages,
                    "max_tokens": 120,
                    "temperature": 0.7
                },
                timeout=8
            )
            reply = resp.json()["choices"][0]["message"]["content"].strip()
            history.append({"role": "assistant", "content": reply})
            if len(history) > 20:
                history = history[-20:]
            return reply, history
        except Exception as e:
            print(f"[Groq failed, using Ollama]: {e}")

    # Fallback to local Ollama
    try:
        resp = ollama.chat(model="qwen2.5:3b", messages=messages)
        reply = resp['message']['content'].strip()
        if "<think>" in reply and "</think>" in reply:
            reply = reply.split("</think>")[-1].strip()
        history.append({"role": "assistant", "content": reply})
        if len(history) > 20:
            history = history[-20:]
        return reply, history
    except Exception as e:
        return f"Error: {e}", history

# ── Main session ───────────────────────────────────────────────
def run_session():
    history = []
    memory  = load_memory()
    speak("Yes?")

    while True:
        user_input = listen()

        if not user_input or len(user_input) < 2:
            continue

        if any(x in user_input.lower() for x in ["stop", "shut up", "quiet"]):
            stop_speaking.set()
            continue

        if any(x in user_input.lower() for x in
               ["goodbye", "that's all", "dismiss", "sleep", "go to sleep"]):
            speak("On it. Call me when you need me.")
            save_memory(memory)
            break

        if any(x in user_input.lower() for x in ["follow up", "remind", "remember"]):
            ts = time.strftime("%Y-%m-%d %H:%M:%S")
            memory[ts] = user_input
            save_memory(memory)

        # PC control — instant, no LLM
        pc_result = handle_pc_command(user_input)
        if pc_result:
            speak(pc_result)
            continue

        # LLM
        # Auto web search for current topics
        live_keywords = ["news", "latest", "today", "current", "now",
                         "happening", "war", "price", "market", "2025",
                         "2026", "update", "iran", "election", "stock"]

        if any(w in user_input.lower() for w in live_keywords):
            from skills.web_search import search_web
            web = search_web(user_input).get("message", "")
            augmented = f"""The user asked: "{user_input}"

Here are real search results from the internet RIGHT NOW. 
Read these and summarize the key points in 2 spoken sentences.
Mention the source names. Do NOT make anything up.

{web}"""
            reply, history = think(augmented, history)
        else:
            reply, history = think(user_input, history)

        result = router.route(reply)
        speak(result["content"])


if __name__ == "__main__":
    run_session()