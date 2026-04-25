import ollama
import sounddevice as sd
import numpy as np
from faster_whisper import WhisperModel
from kokoro import KPipeline

# 1. Load models once at startup
print("Loading Jarvis Engines (this may take a moment)...")

# We use 'cpu' here to ensure it works on your setup, 
# 'cuda' is faster but only if you have an NVIDIA GPU set up perfectly.
stt_model = WhisperModel("base", device="cpu", compute_type="int8")
tts_pipeline = KPipeline(lang_code='a')

conversation_history = [
    {
        "role": "system",
        "content": """You are Jarvis — a co-founder AI for your user. 
        You are sharp, direct, proactive. You help build a $1M ARR business. 
        Keep responses concise and actionable unless asked for detail. 
        When asked to do tasks, confirm what you will do, then do it."""
    }
]

def listen(seconds=5):
    print("\n[LISTENING...]")
    # Capture audio from your mic
    recording = sd.rec(int(seconds * 16000), samplerate=16000, channels=1, dtype='float32')
    sd.wait()
    
    # Process audio through Whisper
    segments, _ = stt_model.transcribe(recording.flatten())
    text = " ".join([s.text for s in segments]).strip()
    
    if text:
        print(f"You: {text}")
    return text

def speak(text):
    print(f"Jarvis: {text}")
    # Generate audio segments
    generator = tts_pipeline(text, voice='af_heart', speed=1.1)
    
    for i, (gs, ps, audio) in enumerate(generator):
        sd.play(audio, 24000)
        sd.wait()

def think(user_input):
    conversation_history.append({"role": "user", "content": user_input})
    response = ollama.chat(
        model='deepseek-r1:14b',
        messages=conversation_history
    )
    reply = response['message']['content']
    conversation_history.append({"role": "assistant", "content": reply})
    return reply

# --- MAIN LOOP ---
speak("Jarvis online. What do you need, boss?")

try:
    while True:
        user_input = listen()
        
        if not user_input or len(user_input) < 2:
            continue
            
        if "goodbye" in user_input.lower() or "shut down" in user_input.lower():
            speak("Systems powering down. Goodbye.")
            break
            
        # Get AI response
        ai_reply = think(user_input)
        
        # Speak the response
        speak(ai_reply)

except KeyboardInterrupt:
    print("\nShutting down...")