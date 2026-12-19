"""Zero-leak Telugu TTS generator using Thanushttk/pocket-tts-multilingual."""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

import numpy as np
import scipy.io.wavfile
from cryptography.fernet import Fernet
from pocket_tts import TTSModel


def decrypt_text_from_env() -> str:
    """Decrypt TTS_TEXT_ENC using TTS_SECRET_KEY from environment variables."""
    token = os.environ.get("TTS_TEXT_ENC", "").strip()
    key = os.environ.get("TTS_SECRET_KEY", "").strip()
    if not token or not key:
        raise RuntimeError("Missing TTS_TEXT_ENC or TTS_SECRET_KEY environment variable.")
    fernet = Fernet(key.encode("utf-8"))
    return fernet.decrypt(token.encode("utf-8")).decode("utf-8")


def chunk_text(text: str, max_chars: int = 320) -> list[str]:
    """Split Telugu/code-mixed script into clean sentence-sized chunks."""
    chunks: list[str] = []
    for paragraph in re.split(r"\n+", text.strip()):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        sentences = re.split(r"(?<=[.!?।])\s+", paragraph)
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
            if len(sentence) <= max_chars:
                chunks.append(sentence)
                continue
            # Split overly long unpunctuated lines on commas or whitespace.
            words = re.split(r"(?<=,)\s+|\s+", sentence)
            current = ""
            for word in words:
                candidate = f"{current} {word}".strip() if current else word
                if len(candidate) <= max_chars:
                    current = candidate
                else:
                    if current:
                        chunks.append(current)
                    current = word
            if current:
                chunks.append(current)
    return chunks


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate Telugu TTS audio.")
    parser.add_argument(
        "--voice",
        default="voice_ref.wav",
        help="Path to reference voice WAV (24 kHz mono, 5-10s).",
    )
    parser.add_argument(
        "--output",
        default="output.wav",
        help="Path to write the generated 24 kHz WAV file.",
    )
    parser.add_argument(
        "--model-dir",
        default="./pocket-tts-multilingual",
        help="Directory containing config.yaml, model.safetensors, and tokenizer.model.",
    )
    parser.add_argument(
        "--temp",
        type=float,
        default=0.3,
        help="Sampling temperature (0.3 recommended for pocket-tts-multilingual).",
    )
    parser.add_argument(
        "--text",
        default=None,
        help="Plaintext input for local testing only. In CI, use TTS_TEXT_ENC + TTS_SECRET_KEY.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    # Resolve all paths before chdir so relative --voice/--output paths stay valid.
    voice_path = Path(args.voice).resolve()
    output_path = Path(args.output).resolve()
    model_dir = Path(args.model_dir).resolve()

    if not voice_path.is_file():
        print("Error: voice reference file not found.", file=sys.stderr)
        return 1
    if not (model_dir / "config.yaml").is_file():
        print("Error: model config.yaml not found in model directory.", file=sys.stderr)
        return 1

    try:
        text = args.text if args.text is not None else decrypt_text_from_env()
    except Exception:
        print("Error: failed to obtain or decrypt input text.", file=sys.stderr)
        return 1

    chunks = chunk_text(text)
    if not chunks:
        print("Error: input text is empty after normalization.", file=sys.stderr)
        return 1

    os.chdir(model_dir)

    print("Loading TTS model...")
    tts_model = TTSModel.load_model(config="config.yaml", temp=args.temp)
    voice_state = tts_model.get_state_for_audio_prompt(str(voice_path))

    print(f"Synthesizing {len(chunks)} chunk(s)...")
    pause = np.zeros(int(tts_model.sample_rate * 0.15), dtype=np.float32)
    segments: list[np.ndarray] = []

    for idx, chunk in enumerate(chunks):
        audio_tensor = tts_model.generate_audio(voice_state, chunk)
        audio_np = audio_tensor.detach().cpu().numpy().astype(np.float32).squeeze()
        segments.append(audio_np)
        if idx < len(chunks) - 1:
            segments.append(pause)

    combined = np.concatenate(segments) if len(segments) > 1 else segments[0]
    combined = np.clip(combined, -1.0, 1.0)
    pcm16 = (combined * 32767.0).astype(np.int16)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    scipy.io.wavfile.write(str(output_path), tts_model.sample_rate, pcm16)
    print("Audio synthesis complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
