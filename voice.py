"""Optional, fully local speech services for Nyoh.

Models are never downloaded automatically. Configure a faster-whisper model
folder and Piper voice model files on disk before using these endpoints.
"""
import os
import importlib.util
import shutil
import subprocess
import tempfile
from pathlib import Path


class VoiceUnavailableError(RuntimeError):
    """Raised when a local speech model or executable is not configured."""


class VoiceService:
    def __init__(self):
        self._whisper = None
        self._whisper_path = Path(os.environ.get("NYOH_WHISPER_MODEL_PATH", "models/whisper-base"))
        self._piper_executable = os.environ.get("NYOH_PIPER_EXECUTABLE") or shutil.which("piper")
        self._voice_paths = {
            "male": os.environ.get("NYOH_PIPER_MALE_MODEL", "models/voices/male.onnx"),
            "female": os.environ.get("NYOH_PIPER_FEMALE_MODEL", "models/voices/female.onnx"),
        }

    def status(self):
        voices = {}
        for gender, configured_path in self._voice_paths.items():
            path = Path(configured_path)
            voices[gender] = {
                "available": bool(self._piper_executable and path.is_file() and Path(str(path) + ".json").is_file()),
                "name": path.stem if path.is_file() else ("Male voice" if gender == "male" else "Female voice"),
            }
        model_files = self._whisper_path.is_dir() and any((self._whisper_path / name).is_file() for name in ("model.bin", "config.json"))
        engine_installed = importlib.util.find_spec("faster_whisper") is not None
        return {
            "transcription_ready": bool(model_files and engine_installed),
            "transcription_model_present": bool(model_files),
            "transcription_engine_installed": engine_installed,
            "transcription_model": str(self._whisper_path),
            "piper_available": bool(self._piper_executable),
            "voices": voices,
        }

    def transcribe(self, audio_path):
        if not self._whisper_path.is_dir() or not any((self._whisper_path / name).is_file() for name in ("model.bin", "config.json")):
            raise VoiceUnavailableError(
                "Local Whisper model not found. Install faster-whisper and place a downloaded "
                "CTranslate2 model in models/whisper-base, or set NYOH_WHISPER_MODEL_PATH."
            )
        if self._whisper is None:
            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:
                raise VoiceUnavailableError("Install speech dependencies with: pip install faster-whisper piper-tts") from exc
            self._whisper = WhisperModel(str(self._whisper_path), device="cpu", compute_type="int8", local_files_only=True)
        segments, _info = self._whisper.transcribe(audio_path, beam_size=3, vad_filter=True)
        return " ".join(segment.text.strip() for segment in segments if segment.text.strip())

    def synthesize(self, text, voice):
        model_path = Path(self._voice_paths[voice])
        if not self._piper_executable:
            raise VoiceUnavailableError("Piper is not installed or its executable is not on PATH. Install piper-tts.")
        if not model_path.is_file() or not Path(str(model_path) + ".json").is_file():
            raise VoiceUnavailableError(
                f"The {voice} Piper voice is not configured. Place its .onnx and matching .onnx.json files "
                f"at {model_path}, or set NYOH_PIPER_{voice.upper()}_MODEL."
            )
        with tempfile.TemporaryDirectory(prefix="nyoh-piper-") as temp_dir:
            output_path = Path(temp_dir) / "response.wav"
            result = subprocess.run(
                [self._piper_executable, "--model", str(model_path), "--output_file", str(output_path)],
                input=text, text=True, capture_output=True, timeout=180, check=False,
            )
            if result.returncode != 0 or not output_path.is_file():
                detail = (result.stderr or result.stdout or "Piper returned no audio.").strip()[-500:]
                raise RuntimeError(detail)
            return output_path.read_bytes()
