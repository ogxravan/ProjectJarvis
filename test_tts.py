from kokoro import KPipeline
import soundfile as sf
import sounddevice as sd

pipeline = KPipeline(lang_code='a')  # 'a' = American English

text = "Jarvis online. Ready to work."
generator = pipeline(text, voice='af_heart', speed=1.1)

for i, (gs, ps, audio) in enumerate(generator):
    sd.play(audio, samplerate=24000)
    sd.wait()
    