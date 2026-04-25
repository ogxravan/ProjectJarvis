import threading
import time
import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel
from pystray import Icon, Menu, MenuItem
from PIL import Image, ImageDraw
import os

# CPU only — AMD GPU compatible, no CUDA needed
print("Loading wake word detector...")
STT = WhisperModel("base", device="cpu", compute_type="int8")

RATE          = 16000
CHUNK_SECONDS = 2
CHUNK_SAMPLES = int(RATE * CHUNK_SECONDS)

interrupt_event = threading.Event()
wake_event      = threading.Event()
audio_buffer    = []
buffer_lock     = threading.Lock()


def audio_callback(indata, frames, time_info, status):
    with buffer_lock:
        audio_buffer.extend(indata[:, 0].tolist())


def process_loop():
    global audio_buffer
    while not interrupt_event.is_set():
        with buffer_lock:
            if len(audio_buffer) >= CHUNK_SAMPLES:
                chunk = np.array(audio_buffer[:CHUNK_SAMPLES], dtype='float32')
                audio_buffer = audio_buffer[CHUNK_SAMPLES:]
            else:
                chunk = None

        if chunk is not None:
            segs, _ = STT.transcribe(chunk, language="en", beam_size=1, best_of=1)
            text = " ".join([s.text for s in segs]).lower().strip()
            if text:
                print(f"[heard]: {text}", end="\r")
            if "jarvis" in text:
                print("\n[Wake word detected!]")
                wake_event.set()

        time.sleep(0.05)


def create_tray():
    img  = Image.new('RGB', (64, 64), color='black')
    draw = ImageDraw.Draw(img)
    draw.ellipse([8, 8, 56, 56], fill='cyan')

    def quit_jarvis(icon, item):
        interrupt_event.set()
        icon.stop()
        os._exit(0)

    icon = Icon("Jarvis", img, "Jarvis Active",
                menu=Menu(MenuItem("Quit Jarvis", quit_jarvis)))
    icon.run_detached()


if __name__ == "__main__":
    create_tray()

    process_thread = threading.Thread(target=process_loop, daemon=True)
    process_thread.start()

    print("Jarvis sleeping... say 'Jarvis' to wake\n")

    with sd.InputStream(callback=audio_callback, channels=1,
                        samplerate=RATE, dtype='float32',
                        blocksize=int(RATE * 0.1)):
        while not interrupt_event.is_set():
            if wake_event.wait(timeout=0.1):
                wake_event.clear()
                try:
                    from jarvis_v2 import run_session
                    run_session()
                except Exception as e:
                    print(f"[Session error]: {e}")
                print("\nJarvis sleeping again...\n")