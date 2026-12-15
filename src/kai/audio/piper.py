"""Piper text-to-speech: offline neural voices in many languages.

Each language gets its own voice (an .onnx model plus its .onnx.json
config), set up once under ``tts.piper.voices``::

    tts:
      engine: piper
      piper:
        voices:
          en: en_US-lessac-medium
          fr: fr_FR-siwis-medium
          es: es_ES-davefx-medium

A voice is a name looked up in ``tts.piper.voices_dir`` (default: Kai's
data folder, see ``kai languages``) or a path to an .onnx file. Download
voices once, then Piper runs with no internet:

    python -m piper.download_voices fr_FR-siwis-medium --data-dir <voices_dir>

Browse voices at https://rhasspy.github.io/piper-samples/. A reply in a
language with no Piper voice goes to the OS voices (pyttsx3) when they're
available, else to the default language's Piper voice.

Requires ``pip install kai[piper]``. Note: piper-tts 1.3 and later is
GPL-3.0 licensed; Kai itself is MIT and only uses it when you install it.
"""

from __future__ import annotations

import io
import logging
import wave
from pathlib import Path
from typing import Any

from platformdirs import user_data_dir

from kai.audio.tts import _QueueSpeaker, play_wav

log = logging.getLogger(__name__)


def default_voices_dir() -> Path:
    return Path(user_data_dir("kai", appauthor=False)) / "piper-voices"


def resolve_voice_path(spec: str, voices_dir: Path) -> Path:
    """Path of the .onnx model for *spec* (a voice name or a path).

    Raises RuntimeError with the download command when it isn't there.
    """
    path = Path(str(spec)).expanduser()
    if path.suffix == ".onnx" and path.exists():
        return path
    candidate = voices_dir / f"{spec}.onnx"
    if candidate.exists():
        return candidate
    raise RuntimeError(
        f"Piper voice '{spec}' isn't downloaded. Get it once with: "
        f"python -m piper.download_voices {spec} --data-dir \"{voices_dir}\""
    )


def _import_piper_voice():
    try:
        from piper_tts import PiperVoice  # piper-tts >= 1.4
    except ImportError:
        try:
            from piper import PiperVoice
        except ImportError as exc:
            raise RuntimeError(
                "Piper voices require piper-tts — install with: pip install kai[piper]"
            ) from exc
    return PiperVoice


class PiperSpeaker(_QueueSpeaker):
    def __init__(self, config: dict[str, Any], fallback: Any = None) -> None:
        try:
            import numpy  # noqa: F401
            import sounddevice  # noqa: F401
        except ImportError as exc:
            raise RuntimeError(
                "Piper voices require numpy and sounddevice — install with: pip install kai[piper]"
            ) from exc
        self._PiperVoice = _import_piper_voice()

        from kai.lang import base_code

        piper_cfg = config.get("piper") or {}
        self._voice_specs: dict[str, str] = {
            base_code(code) or str(code): str(spec)
            for code, spec in (piper_cfg.get("voices") or {}).items()
            if spec
        }
        if not self._voice_specs:
            raise RuntimeError(
                "Piper needs at least one voice: set tts.piper.voices, e.g. "
                "{en: en_US-lessac-medium} (see `kai languages`)"
            )
        self._voices_dir = Path(piper_cfg.get("voices_dir") or default_voices_dir()).expanduser()
        self._default = base_code(piper_cfg.get("default_language")) or next(iter(self._voice_specs))
        self._loaded: dict[str, Any] = {}
        self._fallback = fallback
        # Fail now, not on the first reply, if the default voice is missing.
        self._voice(self._default)
        super().__init__()

    def _voice(self, language: str) -> Any:
        if language not in self._loaded:
            path = resolve_voice_path(self._voice_specs[language], self._voices_dir)
            log.info("Loading Piper voice %s", path.name)
            self._loaded[language] = self._PiperVoice.load(str(path))
        return self._loaded[language]

    def _synthesize(self, voice: Any, text: str) -> bytes:
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wav_file:
            if hasattr(voice, "synthesize_wav"):  # piper-tts >= 1.3
                voice.synthesize_wav(text, wav_file)
            else:  # piper-tts 1.2
                voice.synthesize(text, wav_file)
        return buf.getvalue()

    def _speak(self, text: str, language: str | None = None) -> None:
        from kai.lang import base_code

        code = base_code(language) or self._default
        if code not in self._voice_specs:
            if self._fallback is not None:
                self._fallback._speak(text, code)  # OS voices may cover it
                return
            code = self._default
        try:
            voice = self._voice(code)
        except RuntimeError as exc:
            log.warning("%s", exc)
            voice = self._voice(self._default)
        play_wav(self._synthesize(voice, text))

    def _interrupt(self) -> None:
        import sounddevice as sd

        sd.stop()
        if self._fallback is not None:
            self._fallback._interrupt()

    @property
    def languages(self) -> list[str]:
        return list(self._voice_specs)
