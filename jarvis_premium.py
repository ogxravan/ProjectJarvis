import sys
import io
import threading
import time
import requests
import os

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

try:
    import ollama
    import sounddevice as sd
    import numpy as np
    from faster_whisper import WhisperModel
    from kokoro import KPipeline
except ImportError as e:
    print(f"Missing dependency: {e}")
    sys.exit(1)

try:
    from config import Config
    from logger import info, error, warning, success
    from memory_manager import memory
    from skill_router import router
    from skills.pc_control import handle_pc_command
    from jarvis_server import start_ui_server, broadcast
except ImportError as e:
    print(f"Import error: {e}")
    sys.exit(1)

# ── Global flags ───────────────────────────────────────────────
shutdown_event  = threading.Event()
stop_speaking   = threading.Event()
interrupt_flag  = threading.Event()

EXIT_WORDS  = ["goodbye", "bye", "shut down", "exit", "sleep", "go to sleep"]
STOP_WORDS  = ["stop", "quiet", "shut up", "wait", "pause"]

THINKING_PHRASES = [
    "On it.",
    "Give me a sec.",
    "Let me think.",
    "One moment.",
    "Working on it.",
    "Processing.",
]

# ── Audio Engine ───────────────────────────────────────────────
class AudioEngine:
    def __init__(self):
        self.stt = None
        self.tts = None
        self._load_models()

    def _load_models(self):
        try:
            # CPU only — works on AMD, Intel, NVIDIA, anything
            self.stt = WhisperModel(
                Config.Audio.STT_MODEL,
                device="cpu",
                compute_type="int8"
            )
            self.tts = KPipeline(lang_code=Config.TTS.LANG_CODE)
            success("Audio models loaded.")
        except Exception as e:
            error(f"Model load failed: {e}")

    def speak(self, text: str) -> None:
        broadcast({"type": "status", "value": "speaking"})
        broadcast({"type": "jarvis", "text": text})
        print(f"\nJarvis: {text}\n")

        if not self.tts:
            return

        stop_speaking.clear()
        interrupt_flag.clear()

        listener = threading.Thread(target=self._interrupt_listener, daemon=True)
        listener.start()

        try:
            gen = self.tts(text, voice=Config.TTS.VOICE, speed=Config.TTS.SPEED)
            for _, _, aud in gen:
                if interrupt_flag.is_set():
                    sd.stop()
                    return
                sd.play(aud, samplerate=24000)
                duration = len(aud) / 24000
                start_t = time.time()
                while time.time() - start_t < duration:
                    if interrupt_flag.is_set():
                        sd.stop()
                        return
                    time.sleep(0.02)
        except Exception as e:
            error(f"TTS Error: {e}")
        finally:
            stop_speaking.set()

    def _interrupt_listener(self):
        if not self.stt:
            return
        while not stop_speaking.is_set():
            try:
                frames = []
                with sd.InputStream(samplerate=16000, channels=1,
                                    dtype='float32', blocksize=8000) as stream:
                    for _ in range(2):
                        if stop_speaking.is_set():
                            break
                        data, _ = stream.read(8000)
                        frames.append(data)
                if frames:
                    audio_data = np.concatenate(frames).flatten()
                    segs, _ = self.stt.transcribe(audio_data, language="en", beam_size=1)
                    text = " ".join([s.text for s in segs]).lower().strip()
                    if any(w in text for w in STOP_WORDS):
                        info(f"Interrupt: {text}")
                        interrupt_flag.set()
                        break
            except Exception:
                pass

    def listen(self, seconds: int = None):
        broadcast({"type": "status", "value": "listening"})
        if not self.stt:
            return "", None
        duration = seconds or Config.Audio.LISTEN_DURATION
        try:
            aud = sd.rec(int(duration * 16000), samplerate=16000,
                         channels=1, dtype='float32')
            sd.wait()
            audio_flat = aud.flatten()
            segments, _ = self.stt.transcribe(audio_flat, language="en")
            text = " ".join([s.text for s in segments]).strip()
            if text:
                broadcast({"type": "user", "text": text})
                info(f"Heard: {text}")
            return text, audio_flat
        except Exception as e:
            error(f"STT Error: {e}")
            return "", None

    def stop(self):
        interrupt_flag.set()
        stop_speaking.set()
        sd.stop()


# ── LLM Engine ─────────────────────────────────────────────────
class LLMEngine:

    @staticmethod
    def _show_thinking():
        """Broadcast a random thinking phrase to the UI."""
        import random
        phrase = random.choice(THINKING_PHRASES)
        broadcast({"type": "status", "value": "thinking"})
        broadcast({"type": "jarvis", "text": phrase})
        print(f"\nJarvis: {phrase}")

    @staticmethod
    def think(user_input: str, history: list, emotion: str = "neutral") -> str:
        LLMEngine._show_thinking()

        history.append({"role": "user", "content": user_input})

        messages = [{"role": "system", "content": Config.SYSTEM_PROMPT}]
        messages += history[-Config.LLM.HISTORY_LIMIT:]

        # ── Try Groq first (cloud, free, runs on H100s) ────────
        if Config.GROQ_API_KEY:
            try:
                resp = requests.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {Config.GROQ_API_KEY}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": Config.LLM.GROQ_MODEL,
                        "messages": messages,
                        "max_tokens": Config.LLM.MAX_TOKENS,
                        "temperature": Config.LLM.TEMPERATURE
                    },
                    timeout=8
                )
                reply = resp.json()["choices"][0]["message"]["content"].strip()
                history.append({"role": "assistant", "content": reply})
                info(f"[Groq] Response: {reply[:60]}...")
                return reply
            except Exception as e:
                warning(f"Groq failed, using Ollama: {e}")

        # ── Fallback: local Ollama ─────────────────────────────
        try:
            resp = ollama.chat(
                model=Config.LLM.LOCAL_MODEL,
                messages=messages
            )
            reply = resp['message']['content'].strip()

            # Strip any DeepSeek think blocks if present
            if "<think>" in reply and "</think>" in reply:
                reply = reply.split("</think>")[-1].strip()

            history.append({"role": "assistant", "content": reply})
            info(f"[Ollama] Response: {reply[:60]}...")
            return reply

        except Exception as e:
            error(f"LLM Error: {e}")
            return "I had an error. Try again."


# ── Session Manager ────────────────────────────────────────────
# In jarvis_premium.py, enhance the session manager to handle background music scenarios:

class SessionManager:
    def __init__(self, audio_engine: AudioEngine):
        self.audio = audio_engine
        self.history = []

    def run(self) -> None:
        from skills.greeting import get_boot_greeting
        self.audio.speak(get_boot_greeting("Xraven"))

        while not shutdown_event.is_set():
            try:
                user_input, _ = self.audio.listen()

                if not user_input or len(user_input.strip()) < 2:
                    continue

                user_lower = user_input.lower()

                if any(x in user_lower for x in EXIT_WORDS):
                    self.audio.speak("Shutting down. Call me when you need me.")
                    shutdown_event.set()
                    break

                if any(x in user_lower for x in STOP_WORDS):
                    self.audio.stop()
                    self.audio.speak("Stopped. What now?")
                    continue
                # ── Circle Wallet Commands ─────────────────────
                wallet_triggers = ["wallet balance", "my balance", "how much usdc",
                   "send usdc", "transfer usdc", "check wallet",
                   "wallet status", "how much do i have",
                   "send", "transfer", "pay usdc"]

                from circle_wallet import get_balance, send_usdc, KNOWN_WALLETS
                is_wallet = (any(t in user_lower for t in wallet_triggers) or
                    ("send" in user_lower and "usdc" in user_lower) or
                    ("send" in user_lower and any(k in user_lower for k in KNOWN_WALLETS)))
                if is_wallet:
                    from circle_wallet import get_balance, send_usdc
                    try:
                        if any(x in user_lower for x in ["send", "transfer", "pay"]):
                            words = user_lower.split()
                            amount = next((words[i-1] for i, w in enumerate(words) if w == "usdc"), "1")
                            address = next((v for k, v in KNOWN_WALLETS.items() if k in user_lower), None)
                            wallet_name = next((k for k, v in KNOWN_WALLETS.items() if k in user_lower), "the wallet")
                            if address:
                                result = send_usdc(address, amount)
                                tx_id = result.get("data", {}).get("id", "unknown")
                                reply = f"Done. Sent {amount} USDC to {wallet_name}."
                            else:
                                reply = "Which wallet should I send to? Say my second wallet or backup wallet."
                        else:
                            data = get_balance()
                            print(f"[DEBUG WALLET] Raw API response: {data}")
                            tokens = data.get("data", {}).get("tokenBalances", [])
                            if tokens:
                                parts = [f"{t['token']['symbol']}: {t['amount']}" for t in tokens]
                                reply = f"Your Circle wallet on Arc Testnet has {', '.join(parts)}."
                            else:
                                reply = "Wallet is empty or I couldn't reach it."
                    except Exception as e:
                        reply = f"Wallet error: {str(e)}"
                    self.audio.speak(reply)
                    memory.add_user(user_input)
                    memory.add_assistant(reply, skill="circle_wallet")
                    continue

                # Enhanced PC control with background music support
                pc_result = handle_pc_command(user_input)
                if pc_result:
                    self.audio.speak(pc_result)
                    memory.add_user(user_input)
                    memory.add_assistant(pc_result, skill="pc_control")
                    continue

                # Enhanced file search
                search_triggers = ["find", "search for", "where is", "locate", "look for"]
                if any(t in user_lower for t in search_triggers):
                    from skills.pc_control import find_file
                    query = user_lower
                    for word in search_triggers + ["the", "file", "folder", "my", "a"]:
                        query = query.replace(word, "").strip()
                    result_msg = find_file(query)
                    self.audio.speak(result_msg)
                    memory.add_user(user_input)
                    memory.add_assistant(result_msg)
                    continue

                # Enhanced automation builder
                automation_triggers = ["automate", "automation", "create a workflow",
                                       "build a workflow", "make a workflow",
                                       "n8n", "when someone", "whenever", "every time",
                                       "customer inquiry", "form submission"]
                if any(t in user_lower for t in automation_triggers):
                    from skills.n8n_builder import deploy_to_n8n
                    result_data = deploy_to_n8n(user_input)
                    self.audio.speak(result_data["message"])
                    memory.add_user(user_input)
                    memory.add_assistant(result_data["message"])
                    continue
                

                # Enhanced web search for current topics
                live_keywords = ["news", "latest", "today", "current", "now",
                                 "happening", "war", "price", "market", "2025",
                                 "2026", "update", "iran", "election", "dead",
                                 "killed", "attack", "strike", "khamenei"]

                if any(w in user_lower for w in live_keywords):
                    try:
                        from ddgs import DDGS
                        with DDGS() as ddgs:
                            results = list(ddgs.news(user_input, max_results=4))
                            if not results:
                                results = list(ddgs.text(user_input, max_results=4))
                                context = "\n".join([
                                    f"- {r['title']} ({r['href'][:40]}): {r['body'][:200]}"
                                    for r in results
                                ])
                            else:
                                context = "\n".join([
                                    f"- {r['title']} ({r['source']}, {r['date'][:10]}): {r['body']}"
                                    for r in results
                                ])
                        augmented = f"""LIVE NEWS CONTEXT (trust this over your training data):
                        {context}

                        User asked: "{user_input}"

                        Instructions: Answer ONLY using the above sources. 2 sentences max. State the source name. Do not contradict the sources above."""
                        reply = LLMEngine.think(augmented, self.history)
                    except Exception as e:
                        error(f"News search failed: {e}")
                        reply = LLMEngine.think(user_input, self.history)
                else:
                    reply = LLMEngine.think(user_input, self.history)

                result = router.route(reply)
                self.audio.speak(result["content"])
                memory.add_user(user_input)
                memory.add_assistant(
                    result["content"],
                    skill=result.get("skill"),
                    action=result.get("action")
                )

            except KeyboardInterrupt:
                break
            except Exception as e:
                error(f"Session error: {e}")



# ── Entry point ────────────────────────────────────────────────
def main():
    Config.print_summary()

    validation = Config.validate()
    for w in validation["warnings"]:
        warning(w)
    for e in validation["errors"]:
        error(e)

    # Start WebSocket UI server + open browser
    start_ui_server()

    # Boot audio
    audio = AudioEngine()

    # Run
    session = SessionManager(audio)
    session.run()


if __name__ == "__main__":
    main()