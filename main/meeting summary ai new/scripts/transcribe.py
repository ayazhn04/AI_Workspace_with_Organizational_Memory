import sys, json
from faster_whisper import WhisperModel

def main():
    audio_path = sys.argv[1]
    model_size = sys.argv[2] if len(sys.argv) > 2 else "small"

    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments, info = model.transcribe(audio_path, vad_filter=True)

    text = "".join(seg.text for seg in segments).strip()
    print(json.dumps({"text": text, "language": info.language}, ensure_ascii=False))

if __name__ == "__main__":
    main()