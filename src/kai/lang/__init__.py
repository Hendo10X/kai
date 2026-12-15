"""Language packs: the phrases Kai understands and the words it answers
with, per language.

A pack adds phrases to the built-in commands (so "mets en pause" runs the
same thing as "pause"), filler and small words to ignore when matching,
yes/no words for "did you mean ...?", and translations of Kai's replies.
Everything here is plain data and works offline.

Adding a language: copy ``es.py``, translate it, and list it in
``BUILTIN_PACKS`` below. Users can also add their own phrases without a
pack, under ``language.phrases`` in config.yaml.

Speech recognition can hear many more languages than there are packs. A
language without a pack still works for your own commands (their phrases
can be in any language) and, with ``language.semantic`` on, for built-ins
too; Kai then answers in English.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Iterable, Mapping

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class LanguagePack:
    code: str  # ISO 639-1, as Whisper reports it: "fr", "es", "zh"
    name: str  # English name; also used to find an OS voice ("French")
    intents: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    filler_prefixes: tuple[str, ...] = ()
    filler_suffixes: tuple[str, ...] = ()
    stopwords: tuple[str, ...] = ()
    yes: tuple[str, ...] = ()
    no: tuple[str, ...] = ()
    messages: Mapping[str, str] = field(default_factory=dict)
    # persona name -> {"unknown": ..., "acks": (...), ...}
    persona: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    weekdays: tuple[str, ...] = ()  # Monday first
    months: tuple[str, ...] = ()  # January first
    time_format: str = "%H:%M"


from kai.lang import de, en, es, fr, pt, zh  # noqa: E402  (static so builds bundle them)

BUILTIN_PACKS: dict[str, LanguagePack] = {
    p.code: p for p in (en.PACK, es.PACK, fr.PACK, pt.PACK, de.PACK, zh.PACK)
}
ENGLISH = en.PACK


def base_code(language: str | None) -> str | None:
    """"pt-BR" / "pt_br" -> "pt"; None stays None."""
    if not language:
        return None
    return str(language).strip().lower().replace("_", "-").split("-")[0] or None


def get_pack(language: str | None) -> LanguagePack | None:
    return BUILTIN_PACKS.get(base_code(language) or "")


def select_packs(selection: Any = "auto") -> list[LanguagePack]:
    """Packs to load: "auto"/"all"/None = every bundled pack, or a list of
    codes. English is always included, first."""
    if selection in (None, "auto", "all"):
        chosen = list(BUILTIN_PACKS.values())
    else:
        codes = [selection] if isinstance(selection, str) else list(selection)
        chosen = []
        for code in codes:
            pack = get_pack(code)
            if pack is None:
                log.warning("No language pack for %r (bundled: %s)", code, ", ".join(BUILTIN_PACKS))
            elif pack not in chosen:
                chosen.append(pack)
    if ENGLISH not in chosen:
        chosen.insert(0, ENGLISH)
    else:
        chosen.remove(ENGLISH)
        chosen.insert(0, ENGLISH)
    return chosen


def has_replies(language: str | None) -> bool:
    """True when Kai can answer in *language* (a pack with messages)."""
    pack = get_pack(language)
    return pack is not None and bool(pack.messages)


def translate(key: str, language: str | None, **values: Any) -> str:
    """Built-in reply *key* in *language*, falling back to English."""
    pack = get_pack(language)
    template = (pack.messages.get(key) if pack else None) or ENGLISH.messages[key]
    return template.format(**values)


def persona_text(persona: Any, key: str, language: str | None, **values: Any) -> str:
    """A persona line ("unknown", "suggest", ...) in *language*.

    Uses the pack's wording for this persona when there is one, else the
    persona's own (English) line.
    """
    pack = get_pack(language)
    override = (pack.persona.get(getattr(persona, "name", ""), {}) if pack else {}).get(key)
    template = override if override is not None else getattr(persona, key)
    return template.format(**values) if values else template


def persona_acks(persona: Any, language: str | None) -> tuple[str, ...]:
    pack = get_pack(language)
    acks = (pack.persona.get(getattr(persona, "name", ""), {}) if pack else {}).get("acks")
    return tuple(acks) if acks else tuple(persona.acks)


def format_time(moment: datetime, language: str | None) -> str:
    pack = get_pack(language) or ENGLISH
    text = moment.strftime(pack.time_format)
    if len(text) > 1 and text[0] == "0" and text[1].isdigit():
        text = text[1:]  # "03:27" -> "3:27", "00:15" stays
    return text


def format_date(moment: datetime, language: str | None) -> str:
    pack = get_pack(language) or ENGLISH
    if not (pack.weekdays and pack.months):
        pack = ENGLISH
    return translate(
        "system.date",
        pack.code,
        weekday=pack.weekdays[moment.weekday()],
        month=pack.months[moment.month - 1],
        day=moment.day,
    )


def answer_words(packs: Iterable[LanguagePack]) -> tuple[frozenset[str], frozenset[str]]:
    """Every pack's yes and no words, normalized and without accents."""
    from kai.intent import fold, normalize

    yes: set[str] = set()
    no: set[str] = set()
    for pack in packs:
        yes.update(fold(normalize(w)) for w in pack.yes)
        no.update(fold(normalize(w)) for w in pack.no)
    return frozenset(yes - no), frozenset(no)
