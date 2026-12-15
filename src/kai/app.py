"""Application orchestrator: wires config -> registry -> audio -> execution."""

from __future__ import annotations

import logging
import random
import time
from pathlib import Path
from typing import Any

from kai import config as config_module
from kai import lang
from kai.actions import custom as custom_actions
from kai.actions import dictation, launcher, media, reader, search, system
from kai.actions.registry import ActionRegistry
from kai.intent import Context, Match, fold, normalize, strip_filler
from kai.personas import get_persona
from kai.plugins.loader import load_plugins

log = logging.getLogger(__name__)

# "Did you mean ...?" state: the guess waits this long for a yes or no.
PENDING_KEY = "_pending_suggestion"
PENDING_TTL_SECONDS = 30.0
# English yes/no words; every loaded language pack adds its own.
_YES, _NO = lang.answer_words([lang.ENGLISH])


class KaiApp:
    def __init__(self, config: dict[str, Any] | None = None, enable_tts: bool = True) -> None:
        self.config = config if config is not None else config_module.load_config()
        self.persona = get_persona(self.config.get("persona"))
        self.matching = self.config.get("matching", {}) or {}
        self.lang_cfg = self.config.get("language", {}) or {}
        self.default_language = lang.base_code(self.lang_cfg.get("default")) or "en"
        self.packs = lang.select_packs(self.lang_cfg.get("packs", "auto"))
        self.registry = ActionRegistry()
        engine = self.registry.engine
        engine.strip_filler = bool(self.matching.get("strip_filler", True))
        # Leftover wake words ("kai, pause it") are filler too.
        wake_names = [self.persona.name, *self.persona.wake_aliases]
        engine.extra_filler = tuple(
            [*(f"hey {n}" for n in wake_names), *wake_names, *(self.matching.get("filler") or [])]
        )

        speaker = None
        if enable_tts:
            from kai.audio.tts import make_speaker

            speaker = make_speaker(self.config.get("tts", {}), persona=self.persona)
        self.ctx = Context(self.config, speaker=speaker, language=self.default_language)

        # Built-in action packs (their phrases are English)
        for pack in (media, launcher, search, dictation, reader, system):
            pack.register(self.registry)
        for intent in self.registry.list_intents():
            if intent.language is None:
                intent.language = "en"

        # User custom commands
        n_custom = custom_actions.register(self.registry, self.config.get("commands", []))
        if n_custom:
            log.info("Registered %d custom command(s)", n_custom)

        # Plugins
        plugins_cfg = self.config.get("plugins", {})
        if plugins_cfg.get("enabled", True):
            plugin_dir = plugins_cfg.get("dir")
            plugin_dir = Path(plugin_dir) if plugin_dir else config_module.config_dir() / "plugins"
            n_plugins = load_plugins(self.registry, self.ctx, plugin_dir)
            if n_plugins:
                log.info("Loaded %d plugin(s)", n_plugins)

        self._apply_languages()
        self._yes, self._no = lang.answer_words(self.packs)
        self._heard_language: str | None = None  # what speech recognition detected
        self._semantic = None  # SemanticMatcher, built on first use; False if unavailable

    # ------------------------------------------------------------- languages

    def _apply_languages(self) -> None:
        """Add every loaded pack's phrases, filler and small words, then the
        user's own phrases from ``language.phrases``."""
        engine = self.registry.engine
        prefixes: list[str] = []
        suffixes: list[str] = []
        stopwords: list[str] = []
        for pack in self.packs:
            for name, phrases in pack.intents.items():
                intent = engine.get(name)
                if intent is not None:
                    intent.add_patterns(phrases, pack.code)
            prefixes += pack.filler_prefixes
            suffixes += pack.filler_suffixes
            stopwords += pack.stopwords

        for code, by_intent in (self.lang_cfg.get("phrases") or {}).items():
            if not isinstance(by_intent, dict):
                log.warning("language.phrases.%s should map command names to phrases", code)
                continue
            for name, phrases in by_intent.items():
                intent = engine.get(name)
                if intent is None:
                    log.warning("language.phrases.%s: no command named %r (see `kai commands`)", code, name)
                    continue
                if isinstance(phrases, str):
                    phrases = [phrases]
                intent.add_patterns([str(p) for p in phrases or []], lang.base_code(code))

        engine.extra_filler = (*engine.extra_filler, *prefixes)
        engine.extra_filler_suffixes = (*engine.extra_filler_suffixes, *suffixes)
        engine.stopwords = engine.stopwords | frozenset(fold(normalize(w)) for w in stopwords)

    def _reply_language(self, match: Match | None) -> str:
        """Which language to answer in.

        ``language.reply: auto`` (default): the language speech recognition
        heard, if Kai has replies for it; else the language of the phrase
        that matched; else whatever Kai answered in last.
        """
        policy = self.lang_cfg.get("reply", "auto")
        if policy not in (None, "", "auto"):
            return lang.base_code(policy) or self.default_language
        heard = self._heard_language
        if heard and lang.has_replies(heard):
            return heard
        if match is not None and match.language and lang.has_replies(match.language):
            return match.language
        if heard:  # heard a language Kai has no replies for
            return self.default_language
        return self.ctx.language

    def _say_line(self, key: str, **values) -> str:
        """A persona line ("unknown", "suggest", ...) in the current language."""
        return lang.persona_text(self.persona, key, self.ctx.language, **values)

    def _semantic_match(self, text: str) -> Match | None:
        """Meaning-based match (optional, ``language.semantic``)."""
        sem_cfg = self.lang_cfg.get("semantic") or {}
        if not sem_cfg.get("enabled"):
            return None
        if self._semantic is None:
            try:
                from kai.semantic import SemanticMatcher

                self._semantic = SemanticMatcher.from_config(sem_cfg)
            except RuntimeError as exc:
                log.warning("%s — meaning-based matching is off", exc)
                self._semantic = False
        if not self._semantic:
            return None
        if not self._semantic.indexed:
            self._semantic.index(self.registry.list_intents())
        return self._semantic.match(text, min_score=float(sem_cfg.get("suggest_threshold", 0.75)))

    # ------------------------------------------------------------------ text

    def execute(self, text: str) -> str | None:
        """Run one command. In dictation mode, type the text instead —
        unless it's the stop-dictation phrase."""
        if self.ctx.state.get(dictation.DICTATION_KEY):
            match = self.registry.resolve(text)
            if match and match.intent.name == "dictation.stop":
                return match.intent.handler(match.slots, self.ctx)
            dictation.type_text(text + " ")
            return None

        answer = self._answer_pending(text)
        if answer is not None:
            return answer

        match = self.registry.resolve(text)
        auto = 1.0
        if match is None and self.matching.get("fuzzy", True):
            match = self.registry.suggest(
                text, min_score=float(self.matching.get("suggest_threshold", 0.72))
            )
            auto = float(self.matching.get("auto_threshold", 0.9))
        if match is None:
            match = self._semantic_match(text)
            auto = float((self.lang_cfg.get("semantic") or {}).get("auto_threshold", 0.9))
        if match is None:
            raise LookupError(f"No command matches: {text!r}")
        self.ctx.language = self._reply_language(match)
        if not match.exact and (match.confidence < auto or match.intent.confirm_fuzzy):
            self.ctx.state[PENDING_KEY] = (match, time.monotonic())
            return self._say_line("suggest", phrase=match.phrase())
        return self.registry.run(match, self.ctx)

    def _answer_pending(self, text: str) -> str | None:
        """Handle a yes/no to the last "did you mean ...?". Any other reply
        drops the guess and is treated as a fresh command (returns None)."""
        pending: tuple[Match, float] | None = self.ctx.state.pop(PENDING_KEY, None)
        if pending is None:
            return None
        match, asked_at = pending
        if time.monotonic() - asked_at > PENDING_TTL_SECONDS:
            return None
        reply = fold(strip_filler(normalize(text), ()))
        if reply in self._yes:
            return self.registry.run(match, self.ctx) or self.ctx.t("done")
        if reply in self._no:
            return self._say_line("never_mind")
        return None

    def respond(self, text: str, language: str | None = None) -> str:
        """Execute and produce the user-facing/spoken reply.

        *language* is what speech recognition heard ("fr"), if known; Kai
        answers in it when it can (see ``language.reply``).
        """
        self._heard_language = lang.base_code(language)
        try:
            reply = self.execute(text)
        except LookupError:
            self.ctx.language = self._reply_language(None)
            reply = self._say_line("unknown", text=text)
        except Exception as exc:
            log.exception("Command failed: %s", text)
            reply = self._say_line("error", error=exc)
        finally:
            self._heard_language = None
        if reply:
            self.ctx.say(reply)
        return reply or ""

    # ----------------------------------------------------------------- voice

    def listen_once(self) -> str:
        """Record one utterance, transcribe it, execute it. Returns the reply."""
        from kai.audio.mic import record_utterance
        from kai.audio.stt import Transcriber

        stt_cfg = self.config.get("stt", {})
        transcriber = self.ctx.state.setdefault("_transcriber", Transcriber(stt_cfg))
        audio = record_utterance(
            max_seconds=float(stt_cfg.get("max_seconds", 10)),
            silence_seconds=float(stt_cfg.get("silence_seconds", 1.2)),
            device=self.config.get("microphone", {}).get("device"),
        )
        heard = transcriber.transcribe_detailed(audio)
        if not heard.text:
            return ""
        print(f"» {heard.text}" + (f"  [{heard.language}]" if heard.language else ""))
        return self.respond(heard.text, language=heard.language)

    def wake_config(self) -> dict[str, Any]:
        """The wake_word config section with persona name/aliases filled in."""
        wake_cfg = dict(self.config.get("wake_word", {}))
        if not wake_cfg.get("keyword"):
            wake_cfg["keyword"] = self.persona.name
        wake_cfg.setdefault("aliases", list(self.persona.wake_aliases))
        wake_cfg.setdefault("device", self.config.get("microphone", {}).get("device"))
        return wake_cfg

    def run_voice_loop(self) -> None:
        """Main assistant loop: wake word if configured, else push-to-talk."""
        wake_cfg = self.wake_config()
        listener = None
        if wake_cfg.get("enabled", True):
            try:
                from kai.audio.wake import create_listener

                listener = create_listener(wake_cfg)
                print(self._say_line("greeting") if self.persona.tagline else "Ready.")
                print(f"Listening for wake word: '{listener.keyword}' (Ctrl+C to quit)")
            except RuntimeError as exc:
                log.warning("%s — falling back to push-to-talk", exc)

        if listener is not None:
            try:
                while True:
                    listener.wait()
                    print(f"({listener.keyword})")
                    self._acknowledge()
                    self.listen_once()
            finally:
                listener.close()
        else:
            self._run_push_to_talk()

    def _acknowledge(self) -> None:
        """Speak a short persona ack, blocking so it isn't recorded as the command."""
        ack = random.choice(lang.persona_acks(self.persona, self.ctx.language))
        if self.ctx.speaker is not None:
            self.ctx.speaker.say_sync(ack, timeout=5.0, language=self.ctx.language)
        else:
            print(ack)

    def _run_push_to_talk(self) -> None:
        hotkey = self.config.get("push_to_talk", {}).get("hotkey", "ctrl+shift+space")
        try:
            import keyboard
        except ImportError as exc:
            raise RuntimeError(
                "Push-to-talk requires the 'keyboard' package — "
                "install with: pip install kai[voice]"
            ) from exc
        print(f"Push-to-talk: press {hotkey}, speak, pause (Ctrl+C to quit)")
        while True:
            keyboard.wait(hotkey)
            print("(listening)")
            self.listen_once()
