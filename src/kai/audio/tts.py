"""Text-to-speech engines.

- ``pyttsx3`` (default): fully offline, uses the OS's installed voices,
  switching to a voice for the reply's language when the OS has one.
- ``piper``: fully offline neural voices, one per language you set up
  (kai/audio/piper.py). Languages without a Piper voice use pyttsx3.
- ``yarngpt``: Nigerian voices via the YarnGPT cloud API (yarngpt.ai).
  Opt-in — the text Kai speaks is sent to the API; mic audio never is.

All run on a background worker thread so speech never blocks listening.
Every ``say`` takes the language of the text ("fr"), so an engine can pick
a matching voice.
"""

from __future__ import annotations

import io
import logging
import queue
import threading
import wave
from typing import Any

log = logging.getLogger(__name__)


class _QueueSpeaker:
    """Base: serial background playback queue with sync/async speak."""

    def __init__(self) -> None:
        self._queue: queue.Queue[tuple[str, str | None, threading.Event | None] | None] = queue.Queue()
        self._thread = threading.Thread(target=self._worker, daemon=True, name="kai-tts")
        self._thread.start()

    def _worker(self) -> None:
        while True:
            item = self._queue.get()
            if item is None:
                return
            text, language, done = item
            try:
                self._speak(text, language)
            except Exception:
                log.exception("TTS playback failed")
            finally:
                if done is not None:
                    done.set()

    def _speak(self, text: str, language: str | None = None) -> None:
        raise NotImplementedError

    def _interrupt(self) -> None:
        pass

    def say(self, text: str, language: str | None = None) -> None:
        self._queue.put((text, language, None))

    def say_sync(self, text: str, timeout: float = 30.0, language: str | None = None) -> None:
        """Speak and block until playback finishes — used for wake
        acknowledgments so the mic doesn't record Kai's own voice."""
        done = threading.Event()
        self._queue.put((text, language, done))
        done.wait(timeout)

    def stop(self) -> None:
        """Drop queued speech and interrupt the current utterance."""
        while not self._queue.empty():
            try:
                item = self._queue.get_nowait()
                if item and item[2] is not None:
                    item[2].set()
            except queue.Empty:
                break
        try:
            self._interrupt()
        except Exception:
            pass

    def close(self) -> None:
        self.stop()
        self._queue.put(None)


class Pyttsx3Speaker(_QueueSpeaker):
    """Offline TTS using the OS voices."""

    def __init__(self, config: dict[str, Any]) -> None:
        try:
            import pyttsx3
        except ImportError as exc:
            raise RuntimeError(
                "TTS requires pyttsx3 — install with: pip install kai[desktop]"
            ) from exc

        self._engine = pyttsx3.init()
        self._engine.setProperty("rate", config.get("rate", 180))
        self._engine.setProperty("volume", config.get("volume", 1.0))
        # `voice` (explicit) wins over `voice_hints` (persona preference list).
        hints = [config["voice"]] if config.get("voice") else list(config.get("voice_hints") or [])
        self._voices = list(self._engine.getProperty("voices") or [])
        for hint in hints:
            chosen = next((v for v in self._voices if hint.lower() in v.name.lower()), None)
            if chosen:
                self._engine.setProperty("voice", chosen.id)
                break
        self._default_voice = self._engine.getProperty("voice")
        self._current_voice = self._default_voice
        # Language the chosen/default voice speaks; replies in it keep that voice.
        self._base_language = str(config.get("base_language") or "en")
        self._by_language: dict[str, str | None] = {}
        super().__init__()

    def _voice_for(self, language: str | None) -> str | None:
        """Id of an installed voice for *language*, or None (keep default)."""
        from kai.lang import base_code, get_pack

        code = base_code(language)
        if not code or code == base_code(self._base_language):
            return None
        if code not in self._by_language:
            pack = get_pack(code)
            self._by_language[code] = find_voice(
                self._voices, code, pack.name if pack else None
            )
        return self._by_language[code]

    def _speak(self, text: str, language: str | None = None) -> None:
        voice = self._voice_for(language) or self._default_voice
        if voice != self._current_voice:
            self._engine.setProperty("voice", voice)
            self._current_voice = voice
        self._engine.say(text)
        self._engine.runAndWait()

    def _interrupt(self) -> None:
        self._engine.stop()


def _voice_languages(voice: Any) -> list[str]:
    """A pyttsx3 voice's language tags as lowercase strings ("fr-fr")."""
    out = []
    for tag in getattr(voice, "languages", None) or []:
        if isinstance(tag, bytes):  # espeak: b"\x05fr-fr"
            tag = tag.decode("utf-8", "ignore").lstrip("\x00\x01\x02\x03\x04\x05\x06")
        out.append(str(tag).lower().replace("_", "-"))
    return out


def find_voice(voices: list[Any], code: str, name: str | None = None) -> str | None:
    """Id of the first OS voice for language *code* ("fr"), matched by its
    language tags, then by the language *name* ("French") in its name or id."""
    code = code.lower()
    for voice in voices:
        if any(tag == code or tag.startswith(code + "-") for tag in _voice_languages(voice)):
            return voice.id
    if name:
        for voice in voices:
            label = f"{getattr(voice, 'name', '')} {getattr(voice, 'id', '')}".lower()
            if name.lower() in label:
                return voice.id
    return None


def play_wav(wav_bytes: bytes) -> None:
    """Play WAV audio through the default output device (blocking)."""
    import numpy as np
    import sounddevice as sd

    with wave.open(io.BytesIO(wav_bytes)) as w:
        frames = w.readframes(w.getnframes())
        dtype = {1: np.uint8, 2: np.int16, 4: np.int32}[w.getsampwidth()]
        data = np.frombuffer(frames, dtype=dtype)
        channels = w.getnchannels()
        if channels > 1:
            data = data.reshape(-1, channels)
        sd.play(data, w.getframerate())
        sd.wait()


# Backwards-compatible name
Speaker = Pyttsx3Speaker


def make_speaker(config: dict[str, Any], persona: Any = None):
    """Build the configured TTS engine; None if disabled or unavailable.

    Falls back from yarngpt to pyttsx3 (with a warning) so a missing API key
    or network problem never silences the assistant entirely.
    """
    if not config.get("enabled", True):
        return None

    engine = str(config.get("engine", "pyttsx3")).lower()
    if engine == "yarngpt":
        try:
            from kai.audio.yarn import YarnSpeaker

            return YarnSpeaker(config, persona)
        except RuntimeError as exc:
            log.warning("%s — falling back to local pyttsx3 voices", exc)

    cfg = dict(config)
    if not cfg.get("voice") and persona is not None and getattr(persona, "voice_hints", None):
        cfg["voice_hints"] = list(persona.voice_hints)
    try:
        local = Pyttsx3Speaker(cfg)
    except RuntimeError as exc:
        log.warning("%s — continuing without speech output", exc)
        local = None

    if engine == "piper":
        try:
            from kai.audio.piper import PiperSpeaker

            return PiperSpeaker(config, fallback=local)
        except RuntimeError as exc:
            log.warning("%s — falling back to local pyttsx3 voices", exc)
    return local
