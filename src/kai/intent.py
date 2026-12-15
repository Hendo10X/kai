"""Intent engine: matches transcribed text against registered command patterns.

Patterns are plain phrases with optional ``{slot}`` placeholders:

    "open {app}"        -> matches "open firefox", slots {"app": "firefox"}
    "next track"        -> exact phrase (after normalization)

No cloud, no LLM. Matching runs in three passes, cheapest first:

1. Exact: the normalized text matches a pattern as written.
2. Filler-stripped: polite wrappers like "could you", "please" or
   "for me" are removed and the exact match is tried again, so
   "could you open firefox please" resolves like "open firefox".
3. Fuzzy (``IntentEngine.suggest``): a similarity score against every
   pattern, using only the standard library. Callers decide what to do
   with the score: run it when it is high, ask "did you mean ...?" when
   it is in between, and give up below that.

Longer/more specific patterns win over shorter ones.

Patterns can be in any language. Matching ignores accents on Latin letters
("arrete" matches "arrête") while slots keep what was said, and a pattern
written without a space before a slot ("打开{app}") matches text with no
space there, for scripts that don't separate words.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Any, Callable, Iterable

Handler = Callable[[dict[str, str], "Context"], str | None]

_SLOT_RE = re.compile(r"\{(\w+)\}")
_APOSTROPHE_RE = re.compile(r"['’]")
# Punctuation runs that are NOT sandwiched between word characters — strips
# "song." and "open, firefox" but keeps "example.com" and "5:30".
_EDGE_PUNCT_RE = re.compile(r"(?<!\w)[^\w\s]+|[^\w\s]+(?!\w)")


def normalize(text: str) -> str:
    """Lowercase, drop apostrophes and edge punctuation, collapse whitespace.

    Word-internal punctuation survives so slot values like "example.com"
    stay intact.
    """
    text = _APOSTROPHE_RE.sub("", unicodedata.normalize("NFC", text).lower())
    text = _EDGE_PUNCT_RE.sub(" ", text)
    return " ".join(text.split())


def fold(text: str) -> str:
    """Drop accents from Latin letters, one character for one character.

    "écran" -> "ecran". Every other character (other scripts, ß, œ) is kept
    as is, and the length never changes, so a position in the folded text
    is the same position in the original and slots can keep their accents.
    Expects NFC text, which ``normalize`` produces.
    """
    if text.isascii():
        return text
    out = []
    for ch in text:
        if ch.isascii():
            out.append(ch)
            continue
        decomposed = unicodedata.normalize("NFD", ch)
        base = decomposed[0]
        if (
            len(decomposed) > 1
            and base.isascii()
            and base.isalpha()
            and all(unicodedata.combining(c) for c in decomposed[1:])
        ):
            out.append(base)
        else:
            out.append(ch)
    return "".join(out)


# Polite wrappers people add when talking to an assistant, matched as whole
# words at the start/end of an utterance. Suffixes stay conservative (no
# "now") because a trailing slot like "search for {query}" would lose it.
FILLER_PREFIXES: tuple[str, ...] = (
    "could you please", "can you please", "would you please", "will you please",
    "could you", "can you", "would you", "will you",
    "i want you to", "i need you to", "id like you to", "i would like you to",
    "go ahead and", "please", "kindly", "just", "okay", "ok", "hey", "now",
)
FILLER_SUFFIXES: tuple[str, ...] = (
    "for me please", "for me", "please", "thank you", "thanks",
)


def strip_filler(
    text: str,
    extra_prefixes: Iterable[str] = (),
    extra_suffixes: Iterable[str] = (),
) -> str:
    """Remove leading/trailing filler from already-normalized *text*.

    Never strips the utterance down to nothing: if only filler is left,
    the last non-empty form is returned. Accents don't matter, so
    "sil vous plait" is stripped like "sil vous plaît".
    """
    prefixes = sorted(
        {fold(normalize(p)) for p in (*FILLER_PREFIXES, *extra_prefixes) if p},
        key=len, reverse=True,
    )
    suffixes = sorted(
        {fold(normalize(s)) for s in (*FILLER_SUFFIXES, *extra_suffixes) if s},
        key=len, reverse=True,
    )
    folded = fold(text)  # same length as text, so slicing lines up
    changed = True
    while changed:
        changed = False
        for prefix in prefixes:
            cut = 0
            if folded.startswith(prefix + " "):
                cut = len(prefix) + 1
            elif _unspaced(prefix[-1]) and folded.startswith(prefix) and len(folded) > len(prefix):
                cut = len(prefix)  # "请打开微信"
            if cut:
                text, folded = text[cut:], folded[cut:]
                changed = True
                break
        for suffix in suffixes:
            cut = 0
            if folded.endswith(" " + suffix):
                cut = len(suffix) + 1
            elif _unspaced(suffix[0]) and folded.endswith(suffix) and len(folded) > len(suffix):
                cut = len(suffix)
            if cut:
                text, folded = text[:-cut], folded[:-cut]
                changed = True
                break
    return text


def _unspaced(ch: str) -> bool:
    """True for characters of scripts written without spaces between words
    (Chinese, Japanese kana, Thai, Lao, Khmer, Burmese)."""
    code = ord(ch)
    return (
        0x3040 <= code <= 0x30FF  # hiragana, katakana
        or 0x3400 <= code <= 0x9FFF  # CJK ideographs
        or 0xF900 <= code <= 0xFAFF
        or 0x0E00 <= code <= 0x0EFF  # Thai, Lao
        or 0x1000 <= code <= 0x109F  # Myanmar
        or 0x1780 <= code <= 0x17FF  # Khmer
    )


def compile_pattern(pattern: str) -> re.Pattern[str]:
    """Compile a ``{slot}`` phrase into an anchored regex over folded text.

    Match it against ``fold(normalize(text))``; slot spans line up with
    the unfolded text.
    """
    # (regex, start, end) of each literal or slot, by position in *pattern*.
    pieces: list[tuple[str, int, int]] = []

    def add_literal(start: int, end: int) -> None:
        raw = pattern[start:end]
        literal = fold(normalize(raw))
        if not literal:
            return
        lead = len(raw) - len(raw.lstrip())
        trail = len(raw) - len(raw.rstrip())
        regex = re.escape(literal).replace(r"\ ", r"\s+")
        pieces.append((regex, start + lead, end - trail))

    pos = 0
    for match in _SLOT_RE.finditer(pattern):
        add_literal(pos, match.start())
        pieces.append((f"(?P<{match.group(1)}>.+?)", match.start(), match.end()))
        pos = match.end()
    add_literal(pos, len(pattern))

    # \s+ between parts so "open {app}" doesn't match "opens the door" with
    # app="s the door"; \s* only where the pattern itself has no gap, as in
    # "打开{app}" for scripts written without spaces.
    out = r"^\s*"
    for i, (regex, start, _end) in enumerate(pieces):
        if i:
            out += r"\s*" if pieces[i - 1][2] == start else r"\s+"
        out += regex
    return re.compile(out + r"\s*$")


def _match_slots(regex: re.Pattern[str], text: str) -> dict[str, str] | None:
    """Match *regex* on the folded *text*; slot values come from *text*."""
    m = regex.match(fold(text))
    if not m:
        return None
    return {k: text[m.start(k) : m.end(k)].strip() for k in m.groupdict()}


@dataclass
class Intent:
    name: str
    patterns: list[str]
    handler: Handler
    description: str = ""
    source: str = "builtin"  # builtin | custom | plugin name
    # Ask before running on a fuzzy match, however confident (e.g. shell commands).
    confirm_fuzzy: bool = False
    # Language of ``patterns`` (e.g. "en"); None when it isn't known.
    language: str | None = None
    # Language of each pattern added later with ``add_patterns``.
    pattern_languages: dict[str, str | None] = field(default_factory=dict, repr=False)
    _compiled: list[tuple[str, re.Pattern[str]]] = field(default_factory=list, repr=False)

    def __post_init__(self) -> None:
        self.patterns = list(self.patterns)
        self._compiled = [(p, compile_pattern(p)) for p in self.patterns]

    def add_patterns(self, patterns: Iterable[str], language: str | None) -> int:
        """Add phrases in *language* (e.g. a French pack). Returns how many
        were new."""
        added = 0
        for pattern in patterns:
            if not pattern or pattern in self.pattern_languages or pattern in self.patterns:
                continue
            self.patterns.append(pattern)
            self._compiled.append((pattern, compile_pattern(pattern)))
            self.pattern_languages[pattern] = language
            added += 1
        return added

    def language_of(self, pattern: str) -> str | None:
        return self.pattern_languages.get(pattern, self.language)

    def match(self, text: str) -> dict[str, str] | None:
        text = normalize(text)
        for _, regex in self._compiled:
            slots = _match_slots(regex, text)
            if slots is not None:
                return slots
        return None


@dataclass
class Match:
    intent: Intent
    slots: dict[str, str]
    confidence: float = 1.0  # 1.0 = exact (or filler-stripped exact) match
    pattern: str = ""  # the pattern that matched

    @property
    def language(self) -> str | None:
        """Language of the matched phrase, when known."""
        return self.intent.language_of(self.pattern) if self.pattern else self.intent.language

    @property
    def exact(self) -> bool:
        return self.confidence >= 1.0

    def phrase(self) -> str:
        """The pattern with its slots filled in: what Kai thinks you said."""
        if not self.pattern:
            return self.intent.name
        return normalize(_SLOT_RE.sub(lambda m: self.slots.get(m.group(1), m.group(0)), self.pattern))


class Context:
    """Shared runtime state handed to every action handler."""

    def __init__(self, config: dict[str, Any], speaker: Any = None, language: str = "en") -> None:
        self.config = config
        self.speaker = speaker  # tts Speaker or None
        self.state: dict[str, Any] = {}  # scratch space (e.g. dictation flag)
        # Language Kai answers in for the command being handled (e.g. "fr").
        self.language = language

    def t(self, key: str, **values: Any) -> str:
        """A built-in reply in the current language (English if missing)."""
        from kai.lang import translate

        return translate(key, self.language, **values)

    def say(self, text: str) -> None:
        """Speak if TTS is available; the CLI also prints handler responses."""
        if self.speaker is not None:
            self.speaker.say(text, language=self.language)


def _specificity(intent: Intent, pattern_text: str) -> int:
    """Literal (non-slot) length — longer literals beat generic catch-alls."""
    return len(_SLOT_RE.sub("", pattern_text))


def _ratio(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


# Small words people drop or add without changing the command:
# "pause the show" / "pause my show", "lock the screen" / "lock screen".
_STOPWORDS = frozenset({"the", "a", "an", "my", "this", "that", "it", "some", "to"})
# A stopword-only match is strong but not exact, so it stays below 1.0.
_CONTENT_MATCH_CAP = 0.97


def _content(text: str, stopwords: frozenset[str] = _STOPWORDS) -> str:
    return " ".join(w for w in text.split() if w not in stopwords)


def _segments(pattern: str) -> list[tuple[str, str]]:
    """Split a pattern into ("lit", "words") and ("slot", "name") segments."""
    out: list[tuple[str, str]] = []
    pos = 0
    for m in _SLOT_RE.finditer(pattern):
        lit = normalize(pattern[pos : m.start()])
        if lit:
            out.append(("lit", lit))
        out.append(("slot", m.group(1)))
        pos = m.end()
    lit = normalize(pattern[pos:])
    if lit:
        out.append(("lit", lit))
    return [(kind, fold(value) if kind == "lit" else value) for kind, value in out]


def fuzzy_score(
    pattern: str, text: str, stopwords: frozenset[str] = _STOPWORDS
) -> tuple[float, dict[str, str]] | None:
    """Score how closely normalized *text* fits *pattern* (0..1), with slots.

    Literal words are compared character by character, so mishearings like
    "next truck" or "take screenshot" still land near "next track" and
    "take a screenshot". Slots soak up whatever words are left between the
    literals. Returns None when the text can't be laid over the pattern.
    """
    segs = _segments(pattern)
    if not segs:
        return None
    folded = fold(text)
    if all(kind == "lit" for kind, _ in segs):
        literal = " ".join(v for _, v in segs)
        score = _ratio(literal, folded)
        # *stopwords* are expected folded already (IntentEngine folds them).
        content_p, content_t = _content(literal, stopwords), _content(folded, stopwords)
        if content_p and content_t:
            score = max(score, _ratio(content_p, content_t) * _CONTENT_MATCH_CAP)
        return score, {}

    words = text.split()  # slot values keep their accents
    fwords = folded.split()  # literals are compared without them
    best: tuple[float, dict[str, str]] | None = None

    def walk(i: int, w: int, matched: float, total: int, slots: dict[str, str]) -> None:
        nonlocal best
        if i == len(segs):
            if w != len(words):
                return
            score = matched / total if total else 0.0
            if best is None or score > best[0]:
                best = (score, dict(slots))
            return
        kind, value = segs[i]
        if kind == "lit":
            n = len(value.split())
            # Allow one word more or less: Whisper splits and merges words.
            for span in range(max(1, n - 1), n + 2):
                if w + span > len(words):
                    break
                chunk = " ".join(fwords[w : w + span])
                walk(i + 1, w + span, matched + _ratio(value, chunk) * len(value), total + len(value), slots)
        else:
            last = i == len(segs) - 1
            spans = [len(words) - w] if last else range(1, len(words) - w + 1)
            for span in spans:
                if span < 1:
                    continue
                slots[value] = " ".join(words[w : w + span])
                walk(i + 1, w + span, matched, total, slots)
                slots.pop(value, None)

    walk(0, 0, 0.0, 0, {})
    return best


class IntentEngine:
    """Resolves free text to the best-matching registered intent."""

    def __init__(
        self,
        strip_filler: bool = True,
        extra_filler: Iterable[str] = (),
        extra_filler_suffixes: Iterable[str] = (),
        stopwords: Iterable[str] = (),
    ) -> None:
        self._intents: dict[str, Intent] = {}
        self.strip_filler = strip_filler
        self.extra_filler: tuple[str, ...] = tuple(extra_filler)
        self.extra_filler_suffixes: tuple[str, ...] = tuple(extra_filler_suffixes)
        # Small words ignored when scoring near misses, in every language loaded.
        self.stopwords: frozenset[str] = _STOPWORDS | frozenset(fold(normalize(w)) for w in stopwords)

    def register(self, intent: Intent) -> None:
        if intent.name in self._intents:
            raise ValueError(f"Intent already registered: {intent.name}")
        self._intents[intent.name] = intent

    def unregister(self, name: str) -> None:
        self._intents.pop(name, None)

    def get(self, name: str) -> Intent | None:
        return self._intents.get(name)

    @property
    def intents(self) -> list[Intent]:
        return list(self._intents.values())

    def _candidates(self, text: str) -> list[str]:
        """The filler-stripped text first (so "open firefox please" doesn't
        launch an app called "firefox please"), then the raw normalized text
        for phrases that are only filler-shaped, like "type thank you"."""
        text = normalize(text)
        if not text:
            return []
        out = [text]
        if self.strip_filler:
            stripped = strip_filler(text, self.extra_filler, self.extra_filler_suffixes)
            if stripped and stripped != text:
                out.insert(0, stripped)
        return out

    def _resolve_exact(self, text: str) -> Match | None:
        best: tuple[int, Intent, dict[str, str], str] | None = None
        for intent in self._intents.values():
            for pattern_text, regex in intent._compiled:
                slots = _match_slots(regex, text)
                if slots is None:
                    continue
                score = _specificity(intent, pattern_text)
                if best is None or score > best[0]:
                    best = (score, intent, slots, pattern_text)
        if best is None:
            return None
        return Match(intent=best[1], slots=best[2], pattern=best[3])

    def resolve(self, text: str) -> Match | None:
        """Exact match on the filler-stripped text, else on the raw text."""
        for candidate in self._candidates(text):
            match = self._resolve_exact(candidate)
            if match is not None:
                return match
        return None

    def suggest(self, text: str, min_score: float = 0.0) -> Match | None:
        """Best fuzzy match at or above *min_score*, or None.

        The returned Match carries ``confidence`` (0..1) so the caller can
        run it, ask about it, or ignore it.
        """
        best: tuple[float, int, Intent, dict[str, str], str] | None = None
        for candidate in self._candidates(text):
            for intent in self._intents.values():
                for pattern_text, _ in intent._compiled:
                    scored = fuzzy_score(pattern_text, candidate, self.stopwords)
                    if scored is None:
                        continue
                    score, slots = scored
                    key = (score, _specificity(intent, pattern_text))
                    if best is None or key > best[:2]:
                        best = (score, key[1], intent, slots, pattern_text)
        if best is None or best[0] < min_score:
            return None
        return Match(intent=best[2], slots=best[3], confidence=round(best[0], 3), pattern=best[4])
