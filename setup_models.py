from __future__ import annotations

import argparse
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def download_piper(voice: str) -> bool:
    from gayb.tts import TTSEngine

    engine = TTSEngine(voice_name=voice, voices_dir=ROOT / ".gayb" / "piper_voices")
    ok, message = engine.download_voice(voice)
    print(message)
    return ok


def download_whisper(model_size: str) -> bool:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        print(f"faster-whisper est absent : {exc}")
        return False
    try:
        print(f"Téléchargement du modèle Whisper '{model_size}'...")
        WhisperModel(model_size, device="cpu", compute_type="int8")
        print("Modèle Whisper prêt.")
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"Téléchargement Whisper impossible : {exc}")
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Prépare les modèles vocaux locaux GAYB.")
    parser.add_argument("--voice", default="fr_FR-siwis-medium")
    parser.add_argument("--whisper", default="small")
    parser.add_argument("--skip-piper", action="store_true")
    parser.add_argument("--skip-whisper", action="store_true")
    args = parser.parse_args()
    results = []
    if not args.skip_piper:
        results.append(download_piper(args.voice))
    if not args.skip_whisper:
        results.append(download_whisper(args.whisper))
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
