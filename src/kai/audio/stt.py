"""Local speech recognition via faster-whisper. Model loads lazily on first use.

Kai hears any language Whisper knows (about 100) when the model is a
multilingual one ("tiny", "base", "small", ...) and ``stt.language`` is
``auto``: Whisper detects the language of each command, and Kai answers in
it when it has a language pack for it. English-only models ("base.en") are
a little faster and more accurate for English, and always hear English.

Short commands give Whisper little to go on, so detection can pick the
wrong language. Two settings help:

- ``stt.languages``: the languages you actually speak, e.g. [en, fr]. Kai
  picks the likeliest of these, never another one.
- ``stt.min_language_probability``: below this confidence, use
  ``stt.fallback_language`` (or the first of ``stt.languages``) instead.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Iterable, Sequence

log = logging.getLogger(__name__)

DEFAULT_MODEL = "base"


@dataclass
class Transcript:
    text: str
    language: str | None = None  # ISO 639-1, e.g. "fr"
    probability: float = 0.0  # how sure Whisper was of the language


def is_english_only(model: str) -> bool:
    """True for English-only Whisper models such as "base.en"."""
    return str(model).lower().rstrip("/").endswith(".en")


def pick_language(
    detected: str | None,
    probability: float,
    all_probs: Iterable[tuple[str, float]] | None = None,
    allowed: Sequence[str] = (),
    min_probability: float = 0.0,
    fallback: str | None = None,
) -> str | None:
    """Choose the language to transcribe in, from Whisper's detection.

    Returns *detected* when it is allowed and confident enough; otherwise the
    likeliest allowed language, or *fallback* when nothing is confident.
    """
    allowed = [a.lower() for a in allowed if a]
    if fallback is None and allowed:
        fallback = allowed[0]
    probs = dict(all_probs or ())
    if detected is not None:
        probs.setdefault(detected, probability)

    if allowed:
        ranked = sorted(((p, lang) for lang, p in probs.items() if lang in allowed), reverse=True)
        best_lang, best_p = (ranked[0][1], ranked[0][0]) if ranked else (None, 0.0)
    else:
        best_lang, best_p = detected, probability

    if best_lang is not None and best_p >= min_probability:
        return best_lang
    return fallback or best_lang


class Transcriber:
    def __init__(self, config: dict[str, Any]) -> None:
        self._config = config
        self._model = None

    @property
    def model_name(self) -> str:
        return str(self._config.get("model") or DEFAULT_MODEL)

    def forced_language(self) -> str | None:
        """The language to always transcribe in, or None to detect it."""
        if is_english_only(self.model_name):
            setting = str(self._config.get("language") or "auto").lower()
            if setting not in ("auto", "en"):
                log.warning(
                    "stt.model %s only hears English; ignoring stt.language: %s "
                    "(use a multilingual model such as 'base' or 'small')",
                    self.model_name, setting,
                )
            return "en"
        setting = self._config.get("language")
        if setting in (None, "", "auto"):
            return None
        return str(setting).lower()

    def _load(self):
        if self._model is None:
            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:
                raise RuntimeError(
                    "Speech recognition requires faster-whisper — "
                    "install with: pip install kai[voice]"
                ) from exc
            name = self.model_name
            log.info("Loading whisper model %s (first run downloads it)...", name)
            kwargs: dict[str, Any] = {}
            if self._config.get("download_root"):
                kwargs["download_root"] = str(self._config["download_root"])
            self._model = WhisperModel(
                name,
                device=self._config.get("device", "cpu"),
                compute_type=self._config.get("compute_type", "int8"),
                **kwargs,
            )
        return self._model

    @staticmethod
    def _join(segments) -> str:
        return " ".join(seg.text.strip() for seg in segments).strip()

    def transcribe_detailed(self, audio) -> Transcript:
        """Transcribe a 16 kHz float32 numpy array, with its language."""
        if audio is None or len(audio) == 0:
            return Transcript("")
        model = self._load()
        forced = self.forced_language()
        segments, info = model.transcribe(audio, beam_size=1, language=forced)
        if forced:
            return Transcript(self._join(segments), forced, 1.0)

        detected = getattr(info, "language", None)
        probability = float(getattr(info, "language_probability", 0.0) or 0.0)
        all_probs = getattr(info, "all_language_probs", None) or ()
        chosen = pick_language(
            detected,
            probability,
            all_probs,
            allowed=list(self._config.get("languages") or ()),
            min_probability=float(self._config.get("min_language_probability") or 0.0),
            fallback=self._config.get("fallback_language"),
        )
        if chosen and chosen != detected:
            log.debug("whisper heard %s (%.2f); transcribing as %s", detected, probability, chosen)
            # Segments are lazy, so the first pass decoded nothing yet.
            segments, _ = model.transcribe(audio, beam_size=1, language=chosen)
            return Transcript(self._join(segments), chosen, dict(all_probs).get(chosen, 0.0))
        return Transcript(self._join(segments), detected, probability)

    def transcribe(self, audio) -> str:
        """Transcribe a 16 kHz float32 numpy array to text."""
        return self.transcribe_detailed(audio).text
