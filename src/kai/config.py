"""YAML-based configuration.

Config lives at <user config dir>/kai/config.yaml and is deep-merged over
built-in defaults, so a user file only needs the keys it overrides.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml
from platformdirs import user_config_dir

APP_NAME = "kai"

DEFAULTS: dict[str, Any] = {
    "persona": "kai",  # only kai for now; more personas can be added later
    "wake_word": {
        "enabled": True,
        "engine": "auto",  # auto | namespot | openwakeword | porcupine
        "keyword": None,  # None = the persona's name; any name works via namespot
        "access_key": "",  # Porcupine only (Picovoice retired its free tier 2026-06)
        "sensitivity": 0.5,
        "spot_model": "tiny.en",  # whisper model used by the namespot engine
        "spot_language": "en",  # the name is matched in Latin letters, so English works for any speaker
        "energy_threshold": None,  # None = auto-calibrate from ambient noise
    },
    "microphone": {
        "device": None,  # None = system default; index or name substring otherwise
    },
    "stt": {
        "model": "base",  # any faster-whisper model id; *.en models hear English only
        "language": "auto",  # auto = detect per command | en | fr | ...
        "languages": [],  # limit detection to these, e.g. ["en", "fr"]
        "min_language_probability": 0.0,  # below this, use fallback_language
        "fallback_language": None,  # None = first of `languages`
        "download_root": None,  # None = faster-whisper's cache; a folder for bundled models
        "device": "cpu",
        "compute_type": "int8",
        "max_seconds": 10,
        "silence_seconds": 1.2,
    },
    "language": {
        "default": "en",  # replies before Kai has heard any language
        "reply": "auto",  # auto = answer in the language you spoke | en | fr | ...
        "packs": "auto",  # auto = every bundled pack | a list, e.g. ["fr", "es"]
        "phrases": {},  # your own phrases: {fr: {media.play_pause: ["coupe la zik"]}}
        "semantic": {
            "enabled": False,  # meaning-based matching; needs `pip install kai[multilingual]`
            "model": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
            "cache_dir": None,  # None = <data dir>/kai/models
            "auto_threshold": 0.9,  # at or above: just do it
            "suggest_threshold": 0.75,  # between the two: ask "did you mean ...?"
        },
    },
    "tts": {
        "enabled": True,
        "engine": "pyttsx3",  # pyttsx3 (offline) | piper (offline, many languages) | yarngpt (cloud)
        "rate": 180,
        "volume": 1.0,
        "voice": None,  # substring of a voice name, e.g. "Zira"
        "piper": {
            "voices": {},  # language -> voice, e.g. {en: en_US-lessac-medium, fr: fr_FR-siwis-medium}
            "voices_dir": None,  # None = <data dir>/kai/piper-voices
            "default_language": None,  # None = first voice listed
        },
        "yarngpt": {
            "api_key": "",  # or env YARNGPT_API_KEY (get one at yarngpt.ai)
            "voice": None,  # None = persona's voice (Tayo/Regina/Wura); else e.g. Idera
            "timeout": 30,
        },
    },
    "push_to_talk": {
        "enabled": True,
        "hotkey": "ctrl+shift+space",
    },
    "apps": {},  # alias -> executable/path, e.g. {"browser": "firefox"}
    "search_url": "https://www.google.com/search?q={query}",
    "commands": [],  # custom commands, see actions/custom.py
    "matching": {
        "strip_filler": True,  # "could you pause it please" -> "pause it"
        "fuzzy": True,  # close-enough matches for misheard or reworded commands
        "auto_threshold": 0.9,  # at or above: just do it
        "suggest_threshold": 0.72,  # between the two: ask "did you mean ...?"
        "filler": [],  # extra phrases to ignore at the start of a command
    },
    "plugins": {
        "enabled": True,
        "dir": None,  # None = <config dir>/plugins
    },
}


def config_dir() -> Path:
    return Path(user_config_dir(APP_NAME, appauthor=False))


def config_path() -> Path:
    return config_dir() / "config.yaml"


def _deep_merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def load_config(path: Path | None = None) -> dict[str, Any]:
    """Load config from *path* (default: user config file), merged over defaults."""
    path = path or config_path()
    if path.exists():
        user = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if not isinstance(user, dict):
            raise ValueError(f"Config root must be a mapping: {path}")
        return _deep_merge(DEFAULTS, user)
    return copy.deepcopy(DEFAULTS)


DEFAULT_CONFIG_TEMPLATE = """\
# Kai configuration — every key is optional; unset keys use built-in defaults.

# Your assistant's identity — sets the wake name, voice, and response style.
# Only "kai" for now (casual and quick, wake with "hey kai").
persona: kai

wake_word:
  enabled: true
  engine: auto              # auto | namespot (any name) | openwakeword | porcupine
  keyword: null             # null = your persona's name
  sensitivity: 0.5          # higher = triggers more easily
  spot_model: tiny.en       # whisper model for name spotting (tiny.en = fastest)
  energy_threshold: null    # null = auto-calibrate; run `kai hear` to tune

microphone:
  device: null              # null = system default

stt:
  model: base               # multilingual: tiny | base | small | medium | large-v3
                            # English only (a bit faster): tiny.en | base.en | small.en
  language: auto            # auto = detect each command's language | en | fr | ...
  languages: []             # the languages you speak, e.g. [en, fr]: detection
                            # only picks from these, which helps a lot on short commands
  device: cpu
  compute_type: int8

# Kai understands the built-in commands in English, Spanish, French,
# Portuguese, German and Chinese, and answers in the language you spoke.
language:
  default: en               # answers before Kai has heard you
  reply: auto               # auto | en | fr | ... (always answer in one language)
  packs: auto               # auto = all bundled packs, or e.g. [fr, es]
  phrases: {}               # extra phrases for any command, in any language:
  #  fr:
  #    media.play_pause: ["coupe la zik"]
  #  it:                     # a language with no bundled pack
  #    system.time: ["che ore sono"]
  semantic:                 # meaning-based matching (pip install kai[multilingual])
    enabled: false          # downloads a ~220 MB model once, then works offline

tts:
  enabled: true
  engine: pyttsx3           # pyttsx3 (offline OS voices) | piper (offline, many
                            # languages) | yarngpt (Nigerian voices, cloud API)
  rate: 180
  voice: null               # substring of an installed voice name (pyttsx3 only)
  piper:                    # only used when engine: piper; `kai languages` shows
    voices: {}              # where to put voices, e.g.
                            # {en: en_US-lessac-medium, fr: fr_FR-siwis-medium}
  yarngpt:                  # only used when engine: yarngpt
    api_key: ""             # or set env YARNGPT_API_KEY — get a key at yarngpt.ai
    voice: null             # null = Kai's voice (Tayo); others: Idera, Emma, Zainab,
                            # Osagie, Wura, Jude, Chinenye, Regina, Femi, Adaora,
                            # Umar, Mary, Nonso, Remi, Adam

push_to_talk:
  enabled: true
  hotkey: ctrl+shift+space

# App aliases for "open <name>"
apps:
  # notes: notepad.exe
  # browser: firefox

search_url: "https://www.google.com/search?q={query}"

# How loosely Kai listens. Polite filler ("could you", "please") is ignored,
# and near misses ("pause the music" for "pause music") are matched by
# similarity: high scores just run, middling ones get "did you mean ...?".
# Custom `run` commands always ask before running on a near miss.
matching:
  strip_filler: true
  fuzzy: true
  auto_threshold: 0.9       # 0..1, at or above: run it
  suggest_threshold: 0.72   # 0..1, between this and auto: ask first

# Custom voice commands. Each needs a phrase (or a list under `phrases`,
# in any language) and exactly one action:
#   run:  shell command        open: file/app/url
#   keys: hotkey combo         say:  spoken response
commands:
  # - phrase: deploy status
  #   run: kubectl get pods
  # - phrase: open standup notes
  #   open: "C:/notes/standup.md"
  # - phrase: save everything
  #   keys: ctrl+s
  # - phrases: [lock up, verrouille tout]
  #   keys: win+l
"""


def init_config(force: bool = False) -> Path:
    """Write the starter config file. Returns its path."""
    path = config_path()
    if path.exists() and not force:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(DEFAULT_CONFIG_TEMPLATE, encoding="utf-8")
    return path
