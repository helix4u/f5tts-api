import logging
import os
from typing import Optional

import soundfile as sf
import torch

from app.services.legacy_f5_infer import synthesize_with_legacy_logic

logger = logging.getLogger(__name__)


class F5TTSService:
    def __init__(self, model_dir: str, voice_profile: str):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        logger.info("Using device: %s", self.device)

        checkpoint_candidates = [
            os.path.join("/app", model_dir, "final_finetuned_model.pt"),
            os.path.join("/app", model_dir, "model_1200000.pt"),
        ]
        vocab_candidates = [
            os.path.join("/app", model_dir, "F5TTS_Base_vocab.txt"),
            os.path.join("/app", model_dir, "vocab.txt"),
        ]

        self.checkpoint_path = next((path for path in checkpoint_candidates if os.path.exists(path)), checkpoint_candidates[0])
        self.vocab_path = next((path for path in vocab_candidates if os.path.exists(path)), vocab_candidates[0])
        self.voice_profile_dir = os.path.join("/app/voice_profiles", voice_profile)
        self.ref_audio_path = None
        self.ref_text = None

        self._validate_paths()
        self._load_reference_audio()

    def _validate_paths(self):
        if not os.path.exists(self.checkpoint_path):
            raise ValueError(f"Checkpoint not found: {self.checkpoint_path}")
        if not os.path.exists(self.vocab_path):
            raise ValueError(f"Vocabulary file not found: {self.vocab_path}")
        if not os.path.exists(self.voice_profile_dir):
            raise ValueError(f"Voice profile not found: {self.voice_profile_dir}")

    def _load_reference_audio(self):
        samples_file = os.path.join(self.voice_profile_dir, "samples.txt")
        if not os.path.exists(samples_file):
            raise FileNotFoundError(f"Voice profile samples not found: {samples_file}")

        with open(samples_file, "r", encoding="utf-8") as f:
            first_sample = f.readline().strip().split("|")
            if len(first_sample) != 2:
                raise ValueError("Invalid sample format in samples.txt")

        audio_file, text = first_sample
        if not os.path.isabs(audio_file):
            audio_file = os.path.join(self.voice_profile_dir, audio_file)
        if not os.path.exists(audio_file):
            raise FileNotFoundError(f"Audio file not found: {audio_file}")

        self.ref_audio_path = audio_file
        self.ref_text = text

    def synthesize(self, text: str) -> Optional[str]:
        if not text:
            logger.error("Empty text provided")
            return None

        output_dir = os.path.join(self.voice_profile_dir, "generated")
        os.makedirs(output_dir, exist_ok=True)
        output_path = os.path.join(output_dir, f"speech_{hash(text)}.wav")

        try:
            logger.info("Synthesizing text with legacy F5-TTS path: %s...", text[:50])
            audio, sample_rate, _ = synthesize_with_legacy_logic(
                ref_audio_path=self.ref_audio_path,
                ref_text=self.ref_text,
                gen_text=text,
                ckpt_path=self.checkpoint_path,
                vocab_path=self.vocab_path,
            )

            if audio is None or len(audio) == 0:
                logger.error("Generated audio is empty")
                return None

            sf.write(output_path, audio, sample_rate, "PCM_16", format="WAV")
            logger.info("Audio saved to: %s", output_path)
            return output_path
        except Exception as e:
            logger.error("Error synthesizing speech: %s", e)
            return None

    def cleanup(self):
        try:
            output_dir = os.path.join(self.voice_profile_dir, "generated")
            if os.path.exists(output_dir):
                for file in os.listdir(output_dir):
                    try:
                        os.remove(os.path.join(output_dir, file))
                    except Exception as e:
                        logger.warning("Failed to remove file %s: %s", file, e)
        except Exception as e:
            logger.error("Error during cleanup: %s", e)
