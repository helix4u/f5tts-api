import argparse
import logging
import os
import re
import shutil
from pathlib import Path

import torch
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor, pipeline


logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Transcribe flat voice clips into per-voice profiles that match the "
            "FastAPI service layout."
        )
    )
    parser.add_argument(
        "--source-dir",
        default="voice_profiles",
        help="Directory containing the flat input clips and output voice folders.",
    )
    parser.add_argument(
        "--model",
        default="openai/whisper-large-v3-turbo",
        help="Whisper model id or local path to use for transcription.",
    )
    parser.add_argument(
        "--language",
        default="en",
        help="Language hint passed to Whisper during transcription.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Rebuild transcript and samples files even if they already exist.",
    )
    parser.add_argument(
        "--move",
        action="store_true",
        help="Move source clips into the generated voice folders instead of copying them.",
    )
    return parser.parse_args()


def sanitize_voice_name(file_stem: str) -> str:
    voice_name = re.sub(r"^\d+[_\-\s]+", "", file_stem).strip()
    voice_name = re.sub(r"\s+", "_", voice_name)
    voice_name = re.sub(r"[^A-Za-z0-9_\-]", "", voice_name)
    return voice_name or file_stem


def collect_audio_files(source_dir: Path) -> list[Path]:
    return sorted(
        path
        for path in source_dir.iterdir()
        if path.is_file() and path.suffix.lower() in AUDIO_EXTENSIONS
    )


def build_transcriber(model_name: str):
    device = 0 if torch.cuda.is_available() else -1
    dtype = torch.float16 if torch.cuda.is_available() else torch.float32
    logger.info(
        "Loading Whisper model '%s' using %s",
        model_name,
        "CUDA" if torch.cuda.is_available() else "CPU",
    )
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        model_name,
        local_files_only=True,
        torch_dtype=dtype,
    )
    processor = AutoProcessor.from_pretrained(
        model_name,
        local_files_only=True,
    )
    return pipeline(
        task="automatic-speech-recognition",
        model=model,
        tokenizer=processor.tokenizer,
        feature_extractor=processor.feature_extractor,
        dtype=dtype,
        device=device,
    )


def transcribe_clip(transcriber, audio_path: Path, language: str) -> str:
    result = transcriber(
        str(audio_path),
        generate_kwargs={"task": "transcribe", "language": language},
        return_timestamps=False,
    )
    if isinstance(result, dict):
        text = result.get("text", "")
    else:
        text = str(result)
    return " ".join(text.split()).strip()


def ensure_profile(
    transcriber,
    audio_path: Path,
    source_dir: Path,
    language: str,
    force: bool,
    move: bool,
) -> tuple[str, Path]:
    voice_name = sanitize_voice_name(audio_path.stem)
    voice_dir = source_dir / voice_name
    voice_dir.mkdir(exist_ok=True)
    (voice_dir / "generated").mkdir(exist_ok=True)

    target_audio = voice_dir / audio_path.name
    transcript_path = voice_dir / f"{audio_path.stem}.txt"
    samples_path = voice_dir / "samples.txt"

    if move:
        if audio_path.resolve() != target_audio.resolve():
            if target_audio.exists():
                target_audio.unlink()
            shutil.move(str(audio_path), str(target_audio))
    elif not target_audio.exists():
        shutil.copy2(audio_path, target_audio)

    if force or not transcript_path.exists():
        logger.info("Transcribing %s -> %s", target_audio.name, transcript_path.name)
        transcript = transcribe_clip(transcriber, target_audio, language)
        if not transcript:
            raise ValueError(f"Whisper returned empty transcript for {target_audio}")
        transcript_path.write_text(transcript + "\n", encoding="utf-8")
    else:
        transcript = transcript_path.read_text(encoding="utf-8").strip()

    if force or not samples_path.exists():
        samples_path.write_text(
            f"{target_audio.name}|{transcript}\n",
            encoding="utf-8",
        )

    return voice_name, voice_dir


def main() -> None:
    args = parse_args()
    source_dir = Path(args.source_dir)

    if not source_dir.exists():
        raise FileNotFoundError(f"Source directory not found: {source_dir}")

    audio_files = collect_audio_files(source_dir)
    if not audio_files:
        logger.warning("No flat audio clips found in %s", source_dir)
        return

    transcriber = build_transcriber(args.model)

    created_profiles: list[tuple[str, Path]] = []
    for audio_path in audio_files:
        profile = ensure_profile(
            transcriber=transcriber,
            audio_path=audio_path,
            source_dir=source_dir,
            language=args.language,
            force=args.force,
            move=args.move,
        )
        created_profiles.append(profile)

    logger.info("Built %d voice profiles", len(created_profiles))
    for voice_name, voice_dir in created_profiles:
        logger.info("  %s -> %s", voice_name, voice_dir)


if __name__ == "__main__":
    main()
