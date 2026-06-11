import whisper

print("Loading Whisper...")

model = whisper.load_model("base")

print("Model Loaded!")

result = model.transcribe(
    "sample.mp4"
)

print(
    "TRANSCRIPT:"
)

print(
    result["text"]
)