import sounddevice as sd
import numpy as np
from faster_whisper import WhisperModel

model = WhisperModel("base", device="cpu", compute_type="int8")

print("Recording... speak now (5 seconds)")
recording = sd.rec(int(5 * 16000), samplerate=16000, channels=1, dtype='float32')
sd.wait()
audio = recording.flatten()

segments, _ = model.transcribe(audio)
text = " ".join([s.text for s in segments])
print(f"You said: {text}")